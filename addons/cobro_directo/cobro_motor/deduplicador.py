"""Control de eventos repetidos.

pey puede mandar el mismo webhook más de una vez. La pregunta correcta no es "¿ya existía?",
sino "¿ya se procesó?": si un intento anterior falló a medias, el reintento debe procesarse.
Además, un mismo pago (transactionId) nunca se aplica dos veces aunque llegue con otro webhook-id.
"""
from enum import Enum
from typing import Protocol


class EstadoEvento(str, Enum):
    NUEVO = "nuevo"            # se acaba de registrar
    PENDIENTE = "pendiente"    # ya existía, pero no se terminó de procesar: hay que procesarlo
    PROCESADO = "procesado"    # ya se procesó: no repetir


class AlmacenEventos(Protocol):
    """Lo que el motor necesita de la base de datos del programa que lo usa (Odoo, PROG+, ...)."""

    def registrar_evento(self, webhook_id: str, tipo: str, payload: dict) -> EstadoEvento:
        """Guarda el evento si es nuevo y regresa el estado que tenía ANTES de esta llamada."""

    def marcar_procesado(self, webhook_id: str) -> None: ...

    def marcar_error(self, webhook_id: str, error: str) -> None: ...

    def transaccion_aplicada(self, transaction_id: str) -> bool: ...

    def marcar_transaccion_aplicada(self, transaction_id: str, webhook_id: str) -> None: ...


class AlmacenEnMemoria:
    """Implementación en memoria (para pruebas o programas sin base de datos)."""

    def __init__(self):
        self.eventos = {}          # webhook_id -> {"tipo", "payload", "procesado", "error"}
        self.transacciones = {}    # transaction_id -> webhook_id

    def registrar_evento(self, webhook_id, tipo, payload):
        evento = self.eventos.get(webhook_id)
        if evento is None:
            self.eventos[webhook_id] = {"tipo": tipo, "payload": payload, "procesado": False, "error": ""}
            return EstadoEvento.NUEVO
        return EstadoEvento.PROCESADO if evento["procesado"] else EstadoEvento.PENDIENTE

    def marcar_procesado(self, webhook_id):
        self.eventos[webhook_id]["procesado"] = True
        self.eventos[webhook_id]["error"] = ""

    def marcar_error(self, webhook_id, error):
        self.eventos[webhook_id]["error"] = str(error)

    def transaccion_aplicada(self, transaction_id):
        return transaction_id in self.transacciones

    def marcar_transaccion_aplicada(self, transaction_id, webhook_id):
        self.transacciones[transaction_id] = webhook_id
