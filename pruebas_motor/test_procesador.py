"""El procesador de webhooks: firma, duplicados, confirmación con la API y errores."""
import json

import pytest

from cobro_motor import (
    AlmacenEnMemoria,
    ClienteSimulado,
    ErrorConexion,
    ProcesadorWebhook,
    firmar_webhook,
    payload_pago,
)
from cobro_motor.modelos import TIPO_PAGO_QR


class Registro:
    """Manejador de prueba: anota cada pago que se le pide aplicar."""

    def __init__(self, falla=False):
        self.pagos = []
        self.falla = falla

    def __call__(self, evento, transaccion):
        if self.falla:
            raise RuntimeError("la base de datos está ocupada")
        self.pagos.append((evento, transaccion))


@pytest.fixture
def simulador():
    return ClienteSimulado()


def _qr_pagado(simulador, monto=1, **extra):
    qr = simulador.crear_qr(monto, concepto="Factura INV/2026/00003", metadata={"factura": "3"})
    return json.dumps(simulador.simular_pago_qr(qr.idc, **extra)).encode()


def _procesador(secreto, manejador, cliente=None, confirmar=True):
    return ProcesadorWebhook(secreto, AlmacenEnMemoria(), manejador, cliente=cliente,
                             confirmar_con_api=confirmar)


def test_pago_valido_se_aplica_una_vez(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = _qr_pagado(simulador)
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.codigo_http == 200 and resultado.estado == "procesado"
    assert len(manejador.pagos) == 1
    evento, transaccion = manejador.pagos[0]
    assert evento.monto_centavos == 1 and transaccion.pagada
    assert evento.metadata_externa == {"factura": "3"}


def test_firma_invalida_no_se_procesa(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = _qr_pagado(simulador)
    encabezados = firmar_webhook("whsec_" + "QUJD" * 8, cuerpo)  # firmado con otro secreto
    resultado = procesador.procesar(encabezados, cuerpo)
    assert resultado.codigo_http == 401 and resultado.estado == "firma_invalida"
    assert manejador.pagos == []
    assert procesador.almacen.eventos == {}, "un aviso con firma inválida ni siquiera se registra"


def test_mismo_webhook_dos_veces_se_aplica_una_sola(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = _qr_pagado(simulador)
    encabezados = firmar_webhook(secreto, cuerpo)
    assert procesador.procesar(encabezados, cuerpo).estado == "procesado"
    segundo = procesador.procesar(encabezados, cuerpo)
    assert segundo.codigo_http == 200 and segundo.estado == "duplicado"
    assert len(manejador.pagos) == 1


def test_mismo_pago_con_otro_webhook_id_no_se_repite(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = _qr_pagado(simulador)
    procesador.procesar(firmar_webhook(secreto, cuerpo, webhook_id="msg_a"), cuerpo)
    segundo = procesador.procesar(firmar_webhook(secreto, cuerpo, webhook_id="msg_b"), cuerpo)
    assert segundo.estado == "duplicado"
    assert len(manejador.pagos) == 1


def test_si_falla_al_aplicar_pey_reintenta_y_despues_si_se_aplica(secreto, simulador):
    manejador = Registro(falla=True)
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = _qr_pagado(simulador)
    encabezados = firmar_webhook(secreto, cuerpo)
    primero = procesador.procesar(encabezados, cuerpo)
    assert primero.codigo_http == 500 and primero.estado == "error"
    # El evento quedó pendiente (no procesado): el reintento de pey sí debe aplicarse
    manejador.falla = False
    segundo = procesador.procesar(encabezados, cuerpo)
    assert segundo.estado == "procesado"
    assert len(manejador.pagos) == 1


def test_monto_distinto_al_que_reporta_pey_no_se_aplica(secreto, simulador):
    """El aviso dice $100 pero pey dice que la transacción fue de $0.01: no se aplica."""
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    payload = json.loads(_qr_pagado(simulador))
    payload["amount"] = 100
    cuerpo = json.dumps(payload).encode()
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.codigo_http == 422 and resultado.estado == "invalido"
    assert manejador.pagos == []


def test_se_acepta_el_monto_base_si_pey_suma_comision(secreto):
    """Si algún día el total de pey incluye comisión, el aviso con el monto base también vale."""
    from cobro_motor import Transaccion

    class ClienteConComision:
        def consultar_transaccion(self, transaction_id):
            return Transaccion(id=transaction_id, estado="PAID", monto_centavos=105, base_centavos=100)

    manejador = Registro()
    procesador = _procesador(secreto, manejador, ClienteConComision())
    cuerpo = json.dumps(payload_pago(TIPO_PAGO_QR, 100, "01TXBASE", idc="abc")).encode()
    assert procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo).estado == "procesado"


def test_pago_que_pey_aun_no_confirma(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    push = simulador.crear_push(1, "5512345678")  # existe en pey pero sigue PENDING
    cuerpo = json.dumps(payload_pago("codi.pn.payment_received", 1, push.transaction_id)).encode()
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.codigo_http == 503 and resultado.estado == "no_confirmado"
    assert manejador.pagos == []


def test_sin_conexion_con_pey_se_pide_reintento(secreto):
    class ClienteCaido:
        def consultar_transaccion(self, transaction_id):
            raise ErrorConexion("sin internet")

    manejador = Registro()
    procesador = _procesador(secreto, manejador, ClienteCaido())
    cuerpo = json.dumps(payload_pago(TIPO_PAGO_QR, 1, "01TX", idc="abc")).encode()
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.codigo_http == 503
    assert manejador.pagos == []


def test_en_simulacion_no_se_consulta_la_api(secreto):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, cliente=None, confirmar=False)
    cuerpo = json.dumps(payload_pago(TIPO_PAGO_QR, 25000, "01TXSIM", idc="sim123")).encode()
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.estado == "procesado"
    evento, transaccion = manejador.pagos[0]
    assert evento.monto_centavos == 25000 and transaccion is None


def test_eventos_que_no_son_pagos_se_ignoran(secreto, simulador):
    manejador = Registro()
    procesador = _procesador(secreto, manejador, simulador)
    cuerpo = b'{"type": "bank.account.updated", "bankAccountId": "01X", "codiStatus": "ACTIVE"}'
    resultado = procesador.procesar(firmar_webhook(secreto, cuerpo), cuerpo)
    assert resultado.codigo_http == 200 and resultado.estado == "ignorado"
    assert manejador.pagos == []


def test_confirmar_sin_cliente_es_un_error_de_configuracion(secreto):
    with pytest.raises(ValueError):
        ProcesadorWebhook(secreto, AlmacenEnMemoria(), Registro(), cliente=None, confirmar_con_api=True)
