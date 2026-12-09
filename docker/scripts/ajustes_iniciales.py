# Ajustes que dependen del .env. Se corre con: odoo shell -d cobro < ajustes_iniciales.py
# (la variable "env" la pone odoo shell)
import os

base_url = (os.environ.get("ODOO_BASE_URL") or "http://localhost:8069").rstrip("/")
parametros = env["ir.config_parameter"].sudo()  # noqa: F821
parametros.set_param("web.base.url", base_url)
parametros.set_param("web.base.url.freeze", "True")
# Odoo queda publicado en internet: nadie puede crearse una cuenta sola (solo por invitación)
parametros.set_param("auth_signup.invitation_scope", "b2b")

admin = env.ref("base.user_admin")  # noqa: F821
admin.write({"tz": "America/Mexico_City", "lang": "es_MX"})
if admin.name == "Administrator":
    admin.name = "Administrador"

env.cr.commit()  # noqa: F821
print(f">> web.base.url = {base_url}")
