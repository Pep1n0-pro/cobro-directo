"""Procesa un webhook de pey de principio a fin, sin depender de ningún framework.

Pasos:
1. Verificar la firma sobre el cuerpo crudo (inválida → 401, no se procesa).
2. Registrar el webhook-id; si ya se procesó → 200 sin repetir.
3. Si el pago (transactionId) ya se aplicó con otro webhook-id → 200 sin repetir.
4. (Producción) Confirmar con la API: el webhook es la señal, la API es la fuente de verdad.
5. Llamar al "manejador" del programa (Odoo, PROG+...) que marca la orden como pagada.
6. Si el manejador falla → 500 para que pey reintente; el evento queda pendiente.
"""
import logging
from dataclasses import dataclass

from .deduplicador import EstadoEvento
from .errores import ErrorCobro, ErrorValidacion, FirmaInvalida
from .modelos import EventoPago
from .webhooks import interpretar_evento, obtener_encabezado, verificar_webhook

_logger = logging.getLogger(__name__)


@dataclass
class ResultadoWebhook:
    codigo_http: int
    estado: str      # procesado | duplicado | ignorado | firma_invalida | invalido | no_confirmado | error
    mensaje: str = ""
    evento: object = None

    @property
    def ok(self):
        return 200 <= self.codigo_http < 300


class ProcesadorWebhook:
    """
    :param secreto: secreto del webhook ("whsec_...").
    :param almacen: implementación de AlmacenEventos.
    :param manejador: función(evento: EventoPago, transaccion: Transaccion | None) que aplica el pago.
    :param cliente: ClientePey para confirmar el pago con la API (obligatorio si confirmar_con_api).
    :param confirmar_con_api: False solo en modo de prueba (simulación), donde no existe en pey.
    """

    def __init__(self, secreto, almacen, manejador, cliente=None, confirmar_con_api=True, reloj=None):
        if confirmar_con_api and cliente is None:
            raise ValueError("Para confirmar con la API se necesita un cliente de pey.")
        self.secreto = secreto
        self.almacen = almacen
        self.manejador = manejador
        self.cliente = cliente
        self.confirmar_con_api = confirmar_con_api
        self.reloj = reloj

    def procesar(self, encabezados, cuerpo):
        # 1. Firma
        try:
            ahora = self.reloj() if self.reloj else None
            payload = verificar_webhook(self.secreto, encabezados, cuerpo, ahora=ahora)
        except FirmaInvalida as error:
            _logger.warning("Webhook rechazado: %s", error)
            return ResultadoWebhook(401, "firma_invalida", str(error))
        except ErrorValidacion as error:
            return ResultadoWebhook(400, "invalido", str(error))

        webhook_id = obtener_encabezado(encabezados, "webhook-id")
        try:
            evento = interpretar_evento(webhook_id, payload)
        except ErrorValidacion as error:
            return ResultadoWebhook(400, "invalido", str(error))

        # 2. ¿Ya se procesó este webhook-id?
        estado = self.almacen.registrar_evento(webhook_id, evento.tipo, payload)
        if estado == EstadoEvento.PROCESADO:
            return ResultadoWebhook(200, "duplicado", "Este aviso ya se había procesado.", evento)
        if not isinstance(evento, EventoPago):
            self.almacen.marcar_procesado(webhook_id)
            return ResultadoWebhook(200, "ignorado", f"Evento {evento.tipo or 'sin tipo'} sin acción.", evento)

        # 3. ¿Ya se aplicó este pago con otro aviso?
        if self.almacen.transaccion_aplicada(evento.transaction_id):
            self.almacen.marcar_procesado(webhook_id)
            return ResultadoWebhook(200, "duplicado", "Este pago ya se había aplicado.", evento)

        # 4. Confirmar con la API
        transaccion = None
        if self.confirmar_con_api:
            try:
                transaccion = self.cliente.consultar_transaccion(evento.transaction_id)
            except ErrorCobro as error:
                self.almacen.marcar_error(webhook_id, f"No se pudo confirmar con pey: {error}")
                return ResultadoWebhook(503, "no_confirmado", f"No se pudo confirmar con pey: {error}", evento)
            if not transaccion.pagada:
                self.almacen.marcar_error(webhook_id, f"pey reporta la transacción como {transaccion.estado}")
                return ResultadoWebhook(503, "no_confirmado", "pey todavía no reporta el pago como pagado.", evento)
            # El aviso debe traer el total o el monto base (por si pey llegara a sumar propina o comisión)
            montos_validos = {transaccion.monto_centavos}
            if transaccion.base_centavos:
                montos_validos.add(transaccion.base_centavos)
            if evento.monto_centavos not in montos_validos:
                mensaje = "El monto del aviso no coincide con el que reporta pey: no se aplica."
                self.almacen.marcar_error(webhook_id, mensaje)
                _logger.error("Webhook %s: %s", webhook_id, mensaje)
                return ResultadoWebhook(422, "invalido", mensaje, evento)

        # 5. Aplicar el pago en el programa
        try:
            self.manejador(evento, transaccion)
        except Exception as error:  # el programa decide; aquí solo se reporta para reintentar
            _logger.exception("Falló al aplicar el pago %s", evento.transaction_id)
            self.almacen.marcar_error(webhook_id, str(error) or error.__class__.__name__)
            return ResultadoWebhook(500, "error", "No se pudo aplicar el pago; pey reintentará.", evento)

        self.almacen.marcar_transaccion_aplicada(evento.transaction_id, webhook_id)
        self.almacen.marcar_procesado(webhook_id)
        return ResultadoWebhook(200, "procesado", "Pago aplicado.", evento)
