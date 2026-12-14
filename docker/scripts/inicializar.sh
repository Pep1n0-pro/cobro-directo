#!/bin/bash
# Crea la base de datos "cobro" (si no existe) en español de México y con país México,
# instala los módulos y deja la configuración inicial.
# Se corre dentro del contenedor:  docker compose run --rm odoo bash /opt/cobro/inicializar.sh
set -euo pipefail

BD="${BD:-cobro}"
# Primero la base (con la localización mexicana se carga el plan contable al terminar)...
MODULOS_BASE="${MODULOS_BASE:-l10n_mx sale_management point_of_sale}"
# ...y después los nuestros
MODULOS="${MODULOS:-calzado_teran_demo cobro_directo cobro_directo_pos pos_puente_impresion cobro_directo_pedidos cobro_directo_descuento cobro_directo_guia}"

existe=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h db -U odoo -d postgres -tAc \
    "SELECT 1 FROM pg_database WHERE datname = '$BD'")

if [ "$existe" != "1" ]; then
    : "${ODOO_ADMIN_PASSWORD:?Falta ODOO_ADMIN_PASSWORD (revisa el archivo .env)}"
    echo ">> Creando la base de datos $BD (es_MX, México)..."
    odoo db init "$BD" --language es_MX --country MX --username admin --password "$ODOO_ADMIN_PASSWORD"
else
    echo ">> La base de datos $BD ya existe; solo instalo o actualizo módulos."
fi

echo ">> Instalando módulos base: $MODULOS_BASE"
odoo module install -d "$BD" $MODULOS_BASE

echo ">> Instalando o actualizando módulos del proyecto: $MODULOS"
LISTA="$(echo "$MODULOS" | tr ' ' ',')"
odoo -d "$BD" -i "$LISTA" -u "$LISTA" --stop-after-init --no-http --log-level=warn

echo ">> Ajustes iniciales (dirección pública, zona horaria)..."
odoo shell -d "$BD" --no-http < /opt/cobro/ajustes_iniciales.py

echo ">> Proveedor de pago CoDi (llaves del .env, cifradas)..."
odoo shell -d "$BD" --no-http < /opt/cobro/configurar_proveedor.py

echo ">> Listo."
