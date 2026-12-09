"""Datos que regresa pey, ya convertidos (montos en centavos, fechas con zona horaria UTC)."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .montos import a_centavos

TIPO_PAGO_QR = "codi.qr.payment_received"
TIPO_PAGO_PUSH = "codi.pn.payment_received"
TIPOS_PAGO = {TIPO_PAGO_QR, TIPO_PAGO_PUSH}


def _fecha(segundos):
    if segundos in (None, "", 0):
        return None
    return datetime.fromtimestamp(int(segundos), tz=timezone.utc)


def _centavos_o_cero(valor):
    return a_centavos(valor) if valor not in (None, "") else 0


def _metadata_externa(metadata):
    """pey regresa lo que mandaste en metadata dentro de metadata.externalMetadata, todo como texto."""
    externa = (metadata or {}).get("externalMetadata") or {}
    return {str(k): ("" if v is None else str(v)) for k, v in externa.items()}


@dataclass(frozen=True)
class QrCreado:
    idc: str                 # identificador del QR asignado por Banxico
    qr_string: str           # texto que se codifica tal cual en el QR (no se reformatea)
    qr_imagen_base64: str | None = None


@dataclass(frozen=True)
class PushCreado:
    transaction_id: str      # ULID de la transacción en pey
    codi_id: str             # folio de Banxico (20 dígitos)


@dataclass(frozen=True)
class Transaccion:
    id: str
    estado: str                      # PENDING o PAID
    monto_centavos: int
    base_centavos: int = 0
    propina_centavos: int = 0
    comision_centavos: int = 0
    moneda: str = "MXN"
    metodo: str = ""                 # CODI o CARD
    tipo_pagable: str = ""           # API_CODI_QR, API_CODI_PN o PAYMENT_LINK
    pagable_id: str = ""
    descripcion: str = ""
    creada_en: datetime | None = None
    pagada_en: datetime | None = None
    metadata: dict = field(default_factory=dict)

    @property
    def pagada(self):
        return self.estado == "PAID"

    @property
    def clave_rastreo(self):
        return str(self.metadata.get("trackingKey") or "")

    @property
    def metadata_externa(self):
        return _metadata_externa(self.metadata)

    @classmethod
    def desde_api(cls, datos):
        desglose = datos.get("amountBreakdown") or {}
        return cls(
            id=str(datos.get("id") or ""),
            estado=str(datos.get("status") or ""),
            monto_centavos=_centavos_o_cero(datos.get("amount")),
            base_centavos=_centavos_o_cero(desglose.get("base")),
            propina_centavos=_centavos_o_cero(desglose.get("tip")),
            comision_centavos=_centavos_o_cero(desglose.get("fee")),
            moneda=str(datos.get("currency") or "MXN").upper(),
            metodo=str(datos.get("paymentMethod") or ""),
            tipo_pagable=str(datos.get("payableType") or ""),
            pagable_id=str(datos.get("payableId") or ""),
            descripcion=str(datos.get("description") or ""),
            creada_en=_fecha(datos.get("dateCreated")),
            pagada_en=_fecha(datos.get("datePaid")),
            metadata=dict(datos.get("metadata") or {}),
        )


@dataclass(frozen=True)
class EventoPago:
    """Un pago recibido, tal como lo avisa el webhook de pey (QR o push)."""
    webhook_id: str
    tipo: str
    transaction_id: str
    monto_centavos: int
    idc: str = ""                    # solo en pagos de QR (codiQrId)
    concepto: str = ""
    num_ref: str = ""
    pagado_en: datetime | None = None
    api_key_id: str = ""
    cuenta_bancaria_id: str = ""
    metadata_externa: dict = field(default_factory=dict)
    clave_rastreo: str = ""
    crudo: dict = field(default_factory=dict)

    @property
    def es_qr(self):
        return self.tipo == TIPO_PAGO_QR

    @property
    def es_push(self):
        return self.tipo == TIPO_PAGO_PUSH

    @classmethod
    def desde_payload(cls, webhook_id, payload):
        metadata = payload.get("metadata") or {}
        return cls(
            webhook_id=str(webhook_id or ""),
            tipo=str(payload.get("type") or ""),
            transaction_id=str(payload.get("transactionId") or ""),
            monto_centavos=a_centavos(payload.get("amount")),
            idc=str(payload.get("codiQrId") or ""),
            concepto=str(payload.get("concept") or ""),
            num_ref=str(payload.get("numRef") or ""),
            pagado_en=_fecha(payload.get("datePaid")),
            api_key_id=str(payload.get("apiKeyId") or ""),
            cuenta_bancaria_id=str(payload.get("bankAccountId") or ""),
            metadata_externa=_metadata_externa(metadata),
            clave_rastreo=str(metadata.get("trackingKey") or ""),
            crudo=dict(payload),
        )


@dataclass(frozen=True)
class EventoOtro:
    """Evento que el motor no procesa (por ejemplo bank.account.updated o payment_link.*)."""
    webhook_id: str
    tipo: str
    crudo: dict = field(default_factory=dict)
