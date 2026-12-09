"""Cifrado de la llave de pey y del secreto del webhook dentro de la base de datos.

La clave maestra viene de la variable de entorno COBRO_DIRECTO_CLAVE_MAESTRA (en el .env, fuera
de la base de datos y de git). Así, un respaldo o una copia de la base de datos no expone la llave.
Si la variable no existe, se usa una clave derivada del secreto propio de la base de datos y el
formulario del proveedor avisa que el cifrado es más débil.
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken

from odoo.exceptions import UserError

VARIABLE = "COBRO_DIRECTO_CLAVE_MAESTRA"
PREFIJO = "fernet:"


def origen_clave():
    return "variable" if os.environ.get(VARIABLE, "").strip() else "base_de_datos"


def _fernet(env):
    clave = os.environ.get(VARIABLE, "").strip()
    if clave:
        try:
            return Fernet(clave.encode())
        except (ValueError, TypeError) as error:
            raise UserError(
                f"La variable {VARIABLE} no es una clave válida. Genera una nueva con "
                "scripts/crear_env.mjs (o déjala vacía) y vuelve a capturar la llave de pey."
            ) from error
    secreto_bd = env["ir.config_parameter"].sudo().get_param("database.secret") or ""
    derivada = hashlib.sha256(f"cobro_directo:{secreto_bd}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(derivada))


def cifrar(env, texto):
    if not texto:
        return False
    return PREFIJO + _fernet(env).encrypt(texto.encode()).decode()


def descifrar(env, cifrado):
    if not cifrado:
        return ""
    if not cifrado.startswith(PREFIJO):
        raise UserError("El dato guardado no está cifrado como se esperaba. Vuelve a capturarlo.")
    try:
        return _fernet(env).decrypt(cifrado[len(PREFIJO):].encode()).decode()
    except InvalidToken as error:
        raise UserError(
            "No se pudo descifrar la llave guardada: la clave maestra cambió. "
            "Vuelve a capturar la llave de pey y el secreto del webhook."
        ) from error
