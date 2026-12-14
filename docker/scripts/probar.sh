#!/bin/bash
# Corre las pruebas automáticas de los módulos en una base de datos aparte ("cobro_pruebas"),
# que se borra y se vuelve a crear cada vez. No toca la base "cobro".
# Uso:  docker compose run --rm odoo bash /opt/cobro/probar.sh
#       MODULOS="cobro_directo" docker compose run --rm -e MODULOS odoo bash /opt/cobro/probar.sh
set -uo pipefail

BD="cobro_pruebas"
MODULOS_BASE="${MODULOS_BASE:-l10n_mx sale_management point_of_sale}"
MODULOS="${MODULOS:-calzado_teran_demo cobro_directo cobro_directo_pos pos_puente_impresion cobro_directo_pedidos cobro_directo_descuento cobro_directo_guia}"
# Etiquetas de prueba: "/modulo1,/modulo2"
ETIQUETAS="${ETIQUETAS:-$(echo "$MODULOS" | tr ' ' '\n' | sed '/^$/d; s#^#/#' | paste -sd, -)}"
BITACORA="/tmp/pruebas.log"

echo ">> Base de datos limpia para pruebas..."
odoo db init "$BD" --force --language es_MX --country MX --password pruebas || exit 1
odoo module install -d "$BD" $MODULOS_BASE || exit 1

echo ">> Instalando y probando: $MODULOS (etiquetas $ETIQUETAS)"
# --db-filter: las pruebas HTTP (webhooks) deben encontrar esta base y no la de "cobro"
odoo -d "$BD" --db-filter="^${BD}\$" -i "$(echo "$MODULOS" | tr ' ' ',')" --test-tags "$ETIQUETAS" \
    --stop-after-init --http-port 8070 --log-level=test 2>&1 | tee "$BITACORA"
codigo=${PIPESTATUS[0]}

# Doble revisión: además del código de salida, busca errores en la bitácora
errores=$(grep -cE "^[0-9-]+ [0-9:,]+ [0-9]+ (ERROR|CRITICAL) " "$BITACORA" || true)
resumen=$(grep -E "tests? .*(failed|error)|Ran [0-9]+ tests|[0-9]+ failed, [0-9]+ error" "$BITACORA" | tail -3)

echo "----------------------------------------"
echo "$resumen"
echo "Código de salida de Odoo: $codigo · líneas ERROR/CRITICAL: $errores"
if [ "$codigo" -ne 0 ] || [ "$errores" -ne 0 ]; then
    echo "RESULTADO: FALLARON LAS PRUEBAS"
    exit 1
fi
echo "RESULTADO: PRUEBAS OK"
