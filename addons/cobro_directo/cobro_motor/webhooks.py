"""Webhooks de pey firmados con Standard Webhooks (https://www.standardwebhooks.com).

- Encabezados: webhook-id (clave de idempotencia), webhook-timestamp (segundos Unix) y
  webhook-signature (lista separada por espacios de "v1,<base64>").
- Firma: base64(HMAC-SHA256(secreto, "{id}.{timestamp}.{cuerpo crudo}")), donde el secreto es
  el base64 que viene después del prefijo "whsec_".
- Se verifica sobre el cuerpo crudo (los bytes exactos), nunca sobre JSON re-serializado.
"""
import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time

from .errores import ErrorValidacion, FirmaInvalida
from .modelos import TIPOS_PAGO, EventoOtro, EventoPago

TOLERANCIA_SEGUNDOS = 5 * 60
PREFIJO_SECRETO = "whsec_"


def decodificar_secreto(secreto):
    """Bytes de la llave HMAC a partir del secreto 'whsec_...' (o sin prefijo)."""
    texto = (secreto or "").strip()
    if texto.startswith(PREFIJO_SECRETO):
        texto = texto[len(PREFIJO_SECRETO):]
    if not texto:
        raise ErrorValidacion("Falta el secreto del webhook.")
    try:
        return base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ErrorValidacion("El secreto del webhook no tiene el formato esperado (whsec_…).") from error


def generar_secreto():
    """Secreto nuevo con el formato de Standard Webhooks (para pruebas y modo simulación)."""
    return PREFIJO_SECRETO + base64.b64encode(secrets.token_bytes(24)).decode()


def _a_bytes(cuerpo):
    return cuerpo if isinstance(cuerpo, (bytes, bytearray)) else str(cuerpo).encode("utf-8")


def calcular_firma(secreto, webhook_id, timestamp, cuerpo):
    contenido = f"{webhook_id}.{int(timestamp)}.".encode("utf-8") + _a_bytes(cuerpo)
    digest = hmac.new(decodificar_secreto(secreto), contenido, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def firmar_webhook(secreto, cuerpo, webhook_id=None, timestamp=None):
    """Encabezados firmados para un cuerpo (lo usan las pruebas y el botón «Simular pago»)."""
    webhook_id = webhook_id or "msg_" + secrets.token_hex(12)
    timestamp = int(time.time() if timestamp is None else timestamp)
    return {
        "webhook-id": webhook_id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": calcular_firma(secreto, webhook_id, timestamp, cuerpo),
    }


def obtener_encabezado(encabezados, nombre):
    """Busca un encabezado sin importar mayúsculas (sirve con dict o con objetos tipo Headers)."""
    valor = encabezados.get(nombre) if hasattr(encabezados, "get") else None
    if valor is None:
        for llave, contenido in dict(encabezados).items():
            if llave.lower() == nombre:
                return contenido
    return valor


def verificar_webhook(secreto, encabezados, cuerpo, ahora=None, tolerancia=TOLERANCIA_SEGUNDOS):
    """Verifica la firma y regresa el payload (dict). Lanza FirmaInvalida si algo no cuadra."""
    webhook_id = obtener_encabezado(encabezados, "webhook-id")
    timestamp = obtener_encabezado(encabezados, "webhook-timestamp")
    firma = obtener_encabezado(encabezados, "webhook-signature")
    if not webhook_id or not timestamp or not firma:
        raise FirmaInvalida("Faltan los encabezados de firma (webhook-id, webhook-timestamp o webhook-signature).")
    try:
        timestamp = int(timestamp)
    except (TypeError, ValueError) as error:
        raise FirmaInvalida("La marca de tiempo del webhook no es válida.") from error
    ahora = int(time.time() if ahora is None else ahora)
    if abs(ahora - timestamp) > tolerancia:
        raise FirmaInvalida("La marca de tiempo del webhook está fuera de tolerancia (5 minutos).")

    esperada = calcular_firma(secreto, webhook_id, timestamp, cuerpo).split(",", 1)[1]
    for parte in str(firma).split():
        version, _, valor = parte.partition(",")
        if version == "v1" and hmac.compare_digest(valor.encode(), esperada.encode()):
            break
    else:
        raise FirmaInvalida("La firma del webhook no es válida.")

    try:
        payload = json.loads(_a_bytes(cuerpo).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ErrorValidacion("El cuerpo del webhook no es JSON válido.") from error
    if not isinstance(payload, dict):
        raise ErrorValidacion("El cuerpo del webhook no es un objeto JSON.")
    return payload


def interpretar_evento(webhook_id, payload):
    """EventoPago para pagos CoDi (QR o push); EventoOtro para lo demás."""
    tipo = str(payload.get("type") or "")
    if tipo in TIPOS_PAGO:
        if not payload.get("transactionId"):
            raise ErrorValidacion("El pago no trae transactionId.")
        if payload.get("amount") in (None, ""):
            raise ErrorValidacion("El pago no trae monto.")
        return EventoPago.desde_payload(webhook_id, payload)
    return EventoOtro(webhook_id=str(webhook_id or ""), tipo=tipo, crudo=dict(payload))
