"""Errores del motor. Los mensajes están en español para mostrarlos al usuario tal cual."""

# Mensajes para los tipos de error que documenta pey (error.type).
# Ojo: pey usa INVALID_PARAMETER en los POST e INVALID_PARAMETERS (plural) en las consultas.
MENSAJES_PEY = {
    "INVALID_AMOUNT": "El monto no es válido para CoDi.",
    "INVALID_STATE": "La cuenta bancaria todavía no está activa para cobrar con CoDi.",
    "INVALID_PARAMETER": "pey rechazó uno de los datos del cobro.",
    "INVALID_PARAMETERS": "pey rechazó uno de los datos de la consulta.",
    "INVALID_REQUEST": "pey rechazó la solicitud.",
    "INCOMPLETE_PARAMETERS": "Faltan datos en la solicitud a pey.",
    "BAD_REQUEST": "pey rechazó la solicitud.",
    "PEY_CONSISTENCY_ERROR": "pey reportó un error de consistencia. Intenta de nuevo.",
    "NOT_FOUND": "No se encontró en pey.",
    "BANK_ACCOUNT_NOT_FOUND": "No se encontró la cuenta bancaria en pey.",
    "CALL_LIMIT_REACHED": "Se alcanzó el límite de llamadas a pey. Espera un momento.",
    "SERVICE_UNAVAILABLE": "El servicio de pey no está disponible por ahora.",
    "FLAGS_UNAVAILABLE": "El servicio de pey no está disponible por ahora.",
    "INTERNAL_SERVER_ERROR": "pey tuvo un error interno.",
    "AUTH_ERROR": "La llave de la API de pey no es válida.",
    "FORBIDDEN": "La llave de la API de pey no tiene permiso para esto.",
}

ESTADOS_REINTENTABLES = {429, 500, 502, 503, 504}


class ErrorCobro(Exception):
    """Error base del motor."""


class ErrorValidacion(ErrorCobro, ValueError):
    """Un dato no cumple las reglas de pey. No se llegó a llamar a la API."""


class ErrorConexion(ErrorCobro):
    """No se pudo conectar con pey: la solicitud NO llegó, así que es seguro reintentar."""


class ResultadoIncierto(ErrorCobro):
    """La solicitud se envió pero no llegó respuesta (tiempo agotado).

    El cobro pudo haberse creado. No se debe reintentar a ciegas: hay que conciliar consultando a pey.
    """


class FirmaInvalida(ErrorCobro):
    """El webhook no trae una firma válida: no se debe procesar."""


class ErrorPey(ErrorCobro):
    """pey respondió con error. Guarda el requestId, que es lo que pide soporte de pey."""

    def __init__(self, mensaje=None, tipo=None, request_id=None, estado_http=None):
        self.tipo = tipo
        self.request_id = request_id
        self.estado_http = estado_http
        self.mensaje_pey = mensaje
        texto = MENSAJES_PEY.get(tipo) or mensaje or "pey respondió con un error."
        if estado_http == 401 and not tipo:
            texto = MENSAJES_PEY["AUTH_ERROR"]
        if request_id:
            texto = f"{texto} (folio de pey: {request_id})"
        super().__init__(texto)

    @property
    def reintentable(self):
        return self.estado_http in ESTADOS_REINTENTABLES
