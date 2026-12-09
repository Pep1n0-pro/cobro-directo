"""Motor de cobros CoDi® con la API de pey.

Python puro: solo usa la biblioteca estándar (la imagen del QR usa `qrcode`, opcional).
No depende de Odoo, así que se puede reusar en otro sistema. Ver README.md de esta carpeta.
"""
from .cliente import URL_BASE, ClientePey
from .deduplicador import AlmacenEnMemoria, AlmacenEventos, EstadoEvento
from .errores import (
    ErrorCobro,
    ErrorConexion,
    ErrorPey,
    ErrorValidacion,
    FirmaInvalida,
    ResultadoIncierto,
)
from .modelos import (
    TIPO_PAGO_PUSH,
    TIPO_PAGO_QR,
    EventoOtro,
    EventoPago,
    PushCreado,
    QrCreado,
    Transaccion,
)
from .montos import ComparacionMonto, a_centavos, a_pesos, comparar_montos, formato_pesos
from .procesador import ProcesadorWebhook, ResultadoWebhook
from .simulador import ClienteSimulado, payload_pago, ulid_simulado
from .webhooks import (
    calcular_firma,
    firmar_webhook,
    generar_secreto,
    interpretar_evento,
    verificar_webhook,
)

__version__ = "0.1.0"
