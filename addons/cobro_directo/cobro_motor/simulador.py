"""Simulador de pey: misma interfaz que ClientePey, pero sin internet y sin dinero.

Sirve para probar todo el flujo mientras no hay app bancaria con CoDi. Los QR que genera llevan
la marca SIMULACION y ningún banco los acepta.
"""
import json
import secrets
import time

from . import validaciones
from .errores import ErrorPey, ErrorValidacion
from .modelos import TIPO_PAGO_PUSH, TIPO_PAGO_QR, PushCreado, QrCreado, Transaccion
from .montos import a_pesos, para_api

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def ulid_simulado(ahora=None):
    """Identificador con forma de ULID (26 caracteres): 10 de tiempo + 16 al azar."""
    milisegundos = int((time.time() if ahora is None else ahora) * 1000)
    tiempo = ""
    for _ in range(10):
        tiempo = _CROCKFORD[milisegundos % 32] + tiempo
        milisegundos //= 32
    return tiempo + "".join(secrets.choice(_CROCKFORD) for _ in range(16))


def payload_pago(tipo, monto_centavos, transaction_id, idc="", concepto="", num_ref="0",
                 metadata_externa=None, api_key_id="SIMULADO", cuenta_bancaria_id="", pagado_en=None,
                 clave_rastreo=None):
    """Cuerpo del webhook igual al que documenta pey para codi.qr/pn.payment_received."""
    payload = {
        "amount": para_api(monto_centavos),
        "apiKeyId": api_key_id,
        "concept": concepto,
        "datePaid": int(time.time() if pagado_en is None else pagado_en),
        "metadata": {
            "clabe": "000000000000000000",
            "bankCode": 40012,
            "accountType": 40,
            "description": concepto,
            "trackingKey": clave_rastreo or "SIM" + secrets.token_hex(4).upper(),
            "externalMetadata": {k: str(v) for k, v in (metadata_externa or {}).items()},
        },
        "numRef": str(num_ref),
        "transactionId": transaction_id,
        "type": tipo,
    }
    if cuenta_bancaria_id:
        payload["bankAccountId"] = cuenta_bancaria_id
    if tipo == TIPO_PAGO_QR:
        payload["codiQrId"] = idc
    return payload


class ClienteSimulado:
    """Imita a pey en memoria. No hace llamadas de red."""

    def __init__(self):
        self.qrs = {}            # idc -> datos del QR
        self.transacciones = {}  # transaction_id -> dict estilo API

    def __repr__(self):
        return "<ClienteSimulado>"

    def crear_qr(self, monto_centavos, concepto="", expiracion=900, num_ref="0", metadata=None,
                 cuenta_bancaria_id=None, generar_imagen=False):
        monto_centavos = int(monto_centavos)
        if monto_centavos <= 0:
            raise ErrorValidacion("El monto del cobro debe ser mayor a cero.")
        concepto = validaciones.limpiar_concepto(concepto)
        validaciones.validar_expiracion(expiracion)
        num_ref = validaciones.validar_num_ref(num_ref)
        validaciones.validar_metadata(metadata)
        idc = "sim" + secrets.token_hex(4)
        # Misma forma general que el qrString de CoDi, marcado como simulación
        qr_string = json.dumps({
            "TYP": 19, "v": {"DEV": "SIMULACION-NO-PAGAR"},
            "ic": {"IDC": idc, "MTO": str(a_pesos(monto_centavos)), "REF": num_ref, "CNC": concepto},
            "CRY": "SIMULACION",
        }, ensure_ascii=False, separators=(",", ":"))
        self.qrs[idc] = {"monto_centavos": monto_centavos, "concepto": concepto, "num_ref": num_ref,
                         "metadata": dict(metadata or {})}
        return QrCreado(idc=idc, qr_string=qr_string, qr_imagen_base64=None)

    def crear_push(self, monto_centavos, telefono, concepto="", expiracion=360, num_ref="0",
                   metadata=None, cuenta_bancaria_id=None):
        monto_centavos = int(monto_centavos)
        if monto_centavos <= 0:
            raise ErrorValidacion("El monto del cobro debe ser mayor a cero.")
        validaciones.normalizar_telefono(telefono)
        validaciones.validar_expiracion(expiracion)
        transaction_id = ulid_simulado()
        self.transacciones[transaction_id] = self._transaccion(
            transaction_id, monto_centavos, "API_CODI_PN", transaction_id,
            validaciones.limpiar_concepto(concepto), metadata,
        )
        codi_id = "".join(secrets.choice("0123456789") for _ in range(20))
        return PushCreado(transaction_id=transaction_id, codi_id=codi_id)

    @staticmethod
    def _transaccion(transaction_id, monto_centavos, tipo, pagable_id, concepto, metadata):
        return {
            "id": transaction_id, "status": "PENDING", "amount": para_api(monto_centavos),
            "amountBreakdown": {"base": para_api(monto_centavos)}, "currency": "MXN",
            "paymentMethod": "CODI", "payableType": tipo, "payableId": pagable_id,
            "description": concepto, "dateCreated": int(time.time()),
            "metadata": {"externalMetadata": {k: str(v) for k, v in (metadata or {}).items()}},
        }

    def consultar_transaccion(self, transaction_id):
        if transaction_id not in self.transacciones:
            raise ErrorPey("No se encontró en pey.", tipo="NOT_FOUND", estado_http=404)
        return Transaccion.desde_api(self.transacciones[transaction_id])

    def transacciones_de_qr(self, idc, max_paginas=10):
        return [Transaccion.desde_api(t) for t in self.transacciones.values()
                if t["payableType"] == "API_CODI_QR" and t["payableId"] == idc]

    def transacciones_recientes(self, max_paginas=1):
        return [Transaccion.desde_api(t) for t in self.transacciones.values()]

    def simular_pago_qr(self, idc, monto_centavos=None, **extra):
        """Registra un pago al QR y regresa el payload del webhook que mandaría pey."""
        qr = self.qrs.get(idc)
        if qr is None:
            raise ErrorValidacion(f"No existe el QR simulado {idc}.")
        monto = qr["monto_centavos"] if monto_centavos is None else int(monto_centavos)
        transaction_id = ulid_simulado()
        transaccion = self._transaccion(transaction_id, monto, "API_CODI_QR", idc, qr["concepto"], qr["metadata"])
        transaccion.update(status="PAID", datePaid=int(time.time()))
        self.transacciones[transaction_id] = transaccion
        return payload_pago(TIPO_PAGO_QR, monto, transaction_id, idc=idc, concepto=qr["concepto"],
                            num_ref=qr["num_ref"], metadata_externa=qr["metadata"], **extra)

    def simular_pago_push(self, transaction_id, **extra):
        transaccion = self.transacciones.get(transaction_id)
        if transaccion is None:
            raise ErrorValidacion(f"No existe el cobro simulado {transaction_id}.")
        transaccion.update(status="PAID", datePaid=int(time.time()))
        externa = transaccion["metadata"]["externalMetadata"]
        from .montos import a_centavos
        return payload_pago(TIPO_PAGO_PUSH, a_centavos(transaccion["amount"]), transaction_id,
                            concepto=transaccion["description"], metadata_externa=externa, **extra)
