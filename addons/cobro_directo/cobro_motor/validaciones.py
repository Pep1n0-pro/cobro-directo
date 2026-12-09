"""Reglas de la spec de pey (versión 2026-10-20), revisadas antes de llamar a la API."""
import re

from .errores import ErrorValidacion

CONCEPTO_MAXIMO = 40          # la spec dice "Maximum 40 characters" en el QR
EXPIRACION_MINIMA = 360       # segundos; de 1 a 359 es inválido
MONTO_MAXIMO_PUSH = 100_000_000  # $1,000,000.00 en centavos
METADATA_MAX_LLAVES = 50
METADATA_MAX_LLAVE = 40
METADATA_MAX_VALOR = 500

_NUM_REF = re.compile(r"^[0-9]{1,7}$")
_TELEFONO = re.compile(r"^[0-9]{10}$")


def validar_expiracion(segundos, permitir_sin_expiracion=False):
    """pey: 0 = no expira (solo QR); si se fija, mínimo 360 segundos."""
    try:
        segundos = int(segundos)
    except (TypeError, ValueError) as error:
        raise ErrorValidacion("La expiración debe ser un número de segundos.") from error
    if segundos == 0 and permitir_sin_expiracion:
        return 0
    if segundos < EXPIRACION_MINIMA:
        raise ErrorValidacion("La expiración mínima de un cobro CoDi es de 6 minutos (360 segundos).")
    return segundos


def validar_num_ref(num_ref):
    """Referencia numérica de 1 a 7 dígitos, siempre como texto."""
    num_ref = str(num_ref if num_ref is not None else "0").strip()
    if not _NUM_REF.match(num_ref):
        raise ErrorValidacion("La referencia numérica debe tener de 1 a 7 dígitos.")
    return num_ref


def num_ref_desde_id(identificador):
    """Referencia numérica de máximo 7 dígitos a partir de un id (los últimos 7 dígitos)."""
    digitos = re.sub(r"\D", "", str(identificador)) or "0"
    return str(int(digitos[-7:]))


def normalizar_telefono(telefono):
    """Deja un celular mexicano en 10 dígitos (sin +52, espacios ni guiones)."""
    digitos = re.sub(r"\D", "", str(telefono or ""))
    if len(digitos) == 12 and digitos.startswith("52"):
        digitos = digitos[2:]
    elif len(digitos) == 13 and digitos.startswith("521"):
        digitos = digitos[3:]
    if not _TELEFONO.match(digitos):
        raise ErrorValidacion("El celular debe tener 10 dígitos.")
    return digitos


def limpiar_concepto(concepto):
    """Concepto en una línea y de máximo 40 caracteres (se recorta si es más largo)."""
    texto = " ".join(str(concepto or "").split())
    if len(texto) > CONCEPTO_MAXIMO:
        texto = texto[: CONCEPTO_MAXIMO - 1].rstrip() + "…"
    return texto


def validar_metadata(metadata):
    """Máximo 50 pares; llaves de hasta 40 caracteres; valores simples de hasta 500."""
    if not metadata:
        return {}
    if not isinstance(metadata, dict):
        raise ErrorValidacion("metadata debe ser un diccionario.")
    if len(metadata) > METADATA_MAX_LLAVES:
        raise ErrorValidacion("metadata admite máximo 50 pares.")
    limpio = {}
    for llave, valor in metadata.items():
        llave = str(llave)
        if len(llave) > METADATA_MAX_LLAVE:
            raise ErrorValidacion(f"La llave de metadata '{llave[:20]}…' pasa de 40 caracteres.")
        if valor is not None and not isinstance(valor, (str, int, float, bool)):
            raise ErrorValidacion("Los valores de metadata deben ser texto, número o booleano.")
        if isinstance(valor, str) and len(valor) > METADATA_MAX_VALOR:
            raise ErrorValidacion(f"El valor de metadata '{llave}' pasa de 500 caracteres.")
        limpio[llave] = valor
    return limpio
