#!/bin/bash
# Arma la configuración de Odoo con las contraseñas que llegan del .env
# (como variables de entorno) y luego pasa el control al arranque oficial de la imagen.
set -e

: "${POSTGRES_PASSWORD:?Falta POSTGRES_PASSWORD (revisa el archivo .env)}"
: "${ODOO_MASTER_PASSWORD:?Falta ODOO_MASTER_PASSWORD (revisa el archivo .env)}"

umask 077
cp /etc/odoo/odoo.base.conf "$ODOO_RC"
{
    echo "db_password = ${POSTGRES_PASSWORD}"
    echo "admin_passwd = ${ODOO_MASTER_PASSWORD}"
} >> "$ODOO_RC"

exec /entrypoint.sh "$@"
