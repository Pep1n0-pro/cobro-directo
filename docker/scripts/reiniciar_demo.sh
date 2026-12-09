#!/bin/bash
# BORRA la base "cobro" y la vuelve a crear con los datos de demostración limpios.
# Útil antes de una demo. Las llaves de pey del .env se vuelven a cargar solas.
# Uso (con Odoo detenido):
#   docker compose stop odoo
#   docker compose run --rm odoo bash /opt/cobro/reiniciar_demo.sh
#   docker compose up -d odoo
set -euo pipefail
BD="${BD:-cobro}"
echo ">> Borrando la base $BD..."
odoo db drop "$BD" || true
bash /opt/cobro/inicializar.sh
