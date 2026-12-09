"""Cliente de la API de pey (CoDi), solo con la biblioteca estándar de Python.

Reglas que sigue (de la documentación de pey y del skill pey-codi-integration):
- pey no tiene idempotency key: los POST NUNCA se reintentan solos. Si se agota el tiempo después
  de enviar, se lanza ResultadoIncierto para conciliar después en lugar de cobrar dos veces.
- Los GET sí se reintentan (hasta 3 veces, con espera creciente) ante 429/5xx o fallas de red.
- La llave nunca se escribe en la bitácora; sí el requestId de pey.
"""
import json
import logging
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode

from . import validaciones
from .errores import ErrorConexion, ErrorPey, ErrorValidacion, ResultadoIncierto
from .modelos import PushCreado, QrCreado, Transaccion
from .montos import para_api

_logger = logging.getLogger(__name__)

URL_BASE = "https://api.pey.mx"
EXPIRACION_QR_PREDETERMINADA = 900   # 15 minutos
EXPIRACION_PUSH_PREDETERMINADA = 360  # 6 minutos (el mínimo de pey)
AGENTE = "CobroDirecto/0.1 (+python)"


def transporte_urllib(metodo, url, encabezados, cuerpo, tiempo_limite):
    """Hace la solicitud HTTP. Regresa (estado_http, bytes).

    Lanza ErrorConexion si no se pudo conectar (seguro reintentar)
    o ResultadoIncierto si se agotó el tiempo (la solicitud pudo haber llegado).
    """
    solicitud = urllib.request.Request(url, data=cuerpo, headers=encabezados, method=metodo)
    try:
        with urllib.request.urlopen(solicitud, timeout=tiempo_limite) as respuesta:
            return respuesta.status, respuesta.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except urllib.error.URLError as error:
        if isinstance(error.reason, (TimeoutError, socket.timeout)):
            raise ResultadoIncierto("pey no respondió a tiempo.") from error
        raise ErrorConexion(f"No se pudo conectar con pey: {error.reason}") from error
    except (TimeoutError, socket.timeout) as error:
        raise ResultadoIncierto("pey no respondió a tiempo.") from error
    except (ConnectionError, OSError) as error:
        raise ErrorConexion(f"Falló la conexión con pey: {error}") from error


class ClientePey:
    """Cliente de pey. Montos en centavos enteros; el cliente los convierte a pesos."""

    def __init__(self, llave_api, url_base=URL_BASE, transporte=None, espera=time.sleep,
                 reintentos_get=3, tiempo_limite=20):
        if not llave_api:
            raise ErrorValidacion("Falta la llave de la API de pey.")
        self._llave = llave_api
        self.url_base = url_base.rstrip("/")
        self._transporte = transporte or transporte_urllib
        self._espera = espera
        self.reintentos_get = max(1, int(reintentos_get))
        self.tiempo_limite = tiempo_limite

    def __repr__(self):  # nunca mostrar la llave
        return f"<ClientePey {self.url_base}>"

    # ------------------------------------------------------------------ HTTP
    def _encabezados(self):
        return {
            "Authorization": f"Bearer {self._llave}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": AGENTE,
        }

    def _una_vez(self, metodo, ruta, cuerpo=None):
        url = self.url_base + ruta
        datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
        estado, contenido = self._transporte(metodo, url, self._encabezados(), datos, self.tiempo_limite)
        try:
            respuesta = json.loads(contenido.decode("utf-8")) if contenido else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            respuesta = None
        if 200 <= estado < 300 and isinstance(respuesta, dict):
            return respuesta
        error = (respuesta or {}).get("error") if isinstance(respuesta, dict) else None
        error = error if isinstance(error, dict) else {}
        excepcion = ErrorPey(
            mensaje=error.get("message") or f"Respuesta inesperada de pey (HTTP {estado}).",
            tipo=error.get("type"),
            request_id=error.get("requestId"),
            estado_http=estado,
        )
        _logger.warning("pey %s %s → HTTP %s %s (requestId=%s)",
                        metodo, ruta.split("?")[0], estado, excepcion.tipo, excepcion.request_id)
        raise excepcion

    def _post(self, ruta, cuerpo):
        """POST sin reintentos: pey no tiene idempotency key."""
        return self._una_vez("POST", ruta, cuerpo)

    def _get(self, ruta):
        """GET con reintentos ante 429, 5xx y fallas de red."""
        for intento in range(1, self.reintentos_get + 1):
            try:
                return self._una_vez("GET", ruta)
            except ErrorPey as error:
                if not error.reintentable or intento == self.reintentos_get:
                    raise
            except (ErrorConexion, ResultadoIncierto):
                if intento == self.reintentos_get:
                    raise
            self._espera(0.5 * 2 ** (intento - 1))
        raise AssertionError("inalcanzable")

    # --------------------------------------------------------------- CoDi
    def crear_qr(self, monto_centavos, concepto="", expiracion=EXPIRACION_QR_PREDETERMINADA,
                 num_ref="0", metadata=None, cuenta_bancaria_id=None, generar_imagen=False):
        """POST /codi/qr. Para cobros ligados a una orden: monto > 0 y expiración ≥ 360 s.

        Un QR con expiración 0 no vence y acepta varios pagos; por eso aquí no se permite.
        """
        monto_centavos = int(monto_centavos)
        if monto_centavos <= 0:
            raise ErrorValidacion("El monto del cobro debe ser mayor a cero.")
        cuerpo = {
            "amount": para_api(monto_centavos),
            "concept": validaciones.limpiar_concepto(concepto),
            "expiration": validaciones.validar_expiracion(expiracion),
            "numRef": validaciones.validar_num_ref(num_ref),
            "generateImage": bool(generar_imagen),
        }
        if metadata:
            cuerpo["metadata"] = validaciones.validar_metadata(metadata)
        if cuenta_bancaria_id:
            cuerpo["bankAccountId"] = str(cuenta_bancaria_id)
        datos = self._post("/codi/qr", cuerpo)
        if not datos.get("id") or not datos.get("qrString"):
            raise ErrorPey("pey no regresó el QR.", estado_http=201)
        _logger.info("pey: QR creado %s por %s", datos["id"], cuerpo["amount"])
        return QrCreado(idc=str(datos["id"]), qr_string=str(datos["qrString"]),
                        qr_imagen_base64=datos.get("qrImage"))

    def crear_push(self, monto_centavos, telefono, concepto="",
                   expiracion=EXPIRACION_PUSH_PREDETERMINADA, num_ref="0", metadata=None,
                   cuenta_bancaria_id=None):
        """POST /codi/pn: manda la solicitud de cobro al celular del cliente (vía Banxico)."""
        monto_centavos = int(monto_centavos)
        if monto_centavos <= 0:
            raise ErrorValidacion("El monto del cobro debe ser mayor a cero.")
        if monto_centavos > validaciones.MONTO_MAXIMO_PUSH:
            raise ErrorValidacion("El monto máximo de un cobro al celular es de $1,000,000.")
        cuerpo = {
            "amount": para_api(monto_centavos),
            "phoneNumber": validaciones.normalizar_telefono(telefono),
            "concept": validaciones.limpiar_concepto(concepto),
            "expiration": validaciones.validar_expiracion(expiracion),
            "numRef": validaciones.validar_num_ref(num_ref),
        }
        if metadata:
            cuerpo["metadata"] = validaciones.validar_metadata(metadata)
        if cuenta_bancaria_id:
            cuerpo["bankAccountId"] = str(cuenta_bancaria_id)
        datos = self._post("/codi/pn", cuerpo)
        if not datos.get("transactionId"):
            raise ErrorPey("pey no regresó el folio del cobro.", estado_http=200)
        _logger.info("pey: cobro al celular creado %s", datos["transactionId"])
        return PushCreado(transaction_id=str(datos["transactionId"]),
                          codi_id=str(datos.get("codiId") or ""))

    # -------------------------------------------------------- Consultas
    def consultar_transaccion(self, transaction_id):
        """GET /transaction/{id}: la fuente de verdad para saber si se pagó."""
        if not transaction_id:
            raise ErrorValidacion("Falta el id de la transacción.")
        return Transaccion.desde_api(self._get(f"/transaction/{quote(str(transaction_id), safe='')}"))

    def _paginar(self, ruta, max_paginas):
        transacciones, token = [], None
        for _ in range(max_paginas):
            sufijo = f"?{urlencode({'nextToken': token})}" if token else ""
            datos = self._get(ruta + sufijo)
            # La spec oficial (2026-10-20) regresa la lista en "items"
            transacciones += [Transaccion.desde_api(t) for t in datos.get("items") or []]
            token = datos.get("nextToken")
            if not token:
                break
        return transacciones

    def transacciones_de_qr(self, idc, max_paginas=10):
        """GET /transaction/codi/qr/{idc}: todos los pagos de un QR (puede tener varios)."""
        if not idc:
            raise ErrorValidacion("Falta el identificador del QR.")
        return self._paginar(f"/transaction/codi/qr/{quote(str(idc), safe='')}", max_paginas)

    def transacciones_recientes(self, max_paginas=1):
        """GET /transaction/api-key: las transacciones más recientes de la llave."""
        return self._paginar("/transaction/api-key", max_paginas)
