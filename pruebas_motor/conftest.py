import json

import pytest

from cobro_motor import generar_secreto


class TransporteFalso:
    """Sustituye la red: guarda cada solicitud y regresa respuestas preparadas."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def agregar(self, estado, cuerpo):
        self.respuestas.append((estado, cuerpo))

    def __call__(self, metodo, url, encabezados, cuerpo, tiempo_limite):
        self.llamadas.append({
            "metodo": metodo, "url": url, "encabezados": encabezados,
            "cuerpo": json.loads(cuerpo) if cuerpo else None,
        })
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        estado, cuerpo_respuesta = respuesta
        if isinstance(cuerpo_respuesta, (dict, list)):
            cuerpo_respuesta = json.dumps(cuerpo_respuesta).encode()
        return estado, cuerpo_respuesta


@pytest.fixture
def secreto():
    return generar_secreto()


@pytest.fixture
def transporte():
    return TransporteFalso()


@pytest.fixture
def sin_espera():
    esperas = []
    return esperas.append
