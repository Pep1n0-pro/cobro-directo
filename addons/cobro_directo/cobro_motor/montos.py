"""Montos: por dentro siempre en centavos enteros, para no tener errores de redondeo."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum

from .errores import ErrorValidacion

UN_CENTAVO = Decimal("0.01")


class ComparacionMonto(str, Enum):
    EXACTO = "exacto"
    MENOR = "menor"   # pagaron menos de lo esperado
    MAYOR = "mayor"   # pagaron de más


def a_centavos(monto):
    """Convierte pesos (int, float, str o Decimal) a centavos enteros, redondeando a 2 decimales."""
    if isinstance(monto, bool):
        raise ErrorValidacion("El monto no es un número.")
    try:
        pesos = Decimal(str(monto)).quantize(UN_CENTAVO, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as error:
        raise ErrorValidacion(f"El monto no es un número: {monto!r}") from error
    if not pesos.is_finite():
        raise ErrorValidacion("El monto no es un número válido.")
    return int(pesos * 100)


def a_pesos(centavos):
    """Centavos enteros a Decimal en pesos con 2 decimales."""
    return (Decimal(int(centavos)) / 100).quantize(UN_CENTAVO)


def para_api(centavos):
    """Monto como lo pide pey: número en pesos (no centavos). 1 → 0.01, 28050 → 280.5."""
    return float(a_pesos(centavos))


def comparar_montos(esperado_centavos, recibido_centavos):
    if recibido_centavos == esperado_centavos:
        return ComparacionMonto.EXACTO
    if recibido_centavos < esperado_centavos:
        return ComparacionMonto.MENOR
    return ComparacionMonto.MAYOR


def formato_pesos(centavos):
    """'$1,234.50' para mostrar en mensajes."""
    return f"${a_pesos(centavos):,.2f}"
