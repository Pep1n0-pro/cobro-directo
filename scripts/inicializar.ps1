# Levanta Odoo 19 + Postgres y crea la base "cobro" con los datos de Calzado Teran.
# Uso (desde la carpeta del proyecto):  powershell -ExecutionPolicy Bypass -File scripts\inicializar.ps1
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path .env)) {
    node scripts/crear_env.mjs
}

docker compose build odoo
docker compose up -d db
docker compose run --rm odoo bash /opt/cobro/inicializar.sh
if ($LASTEXITCODE -ne 0) { throw "La inicializacion fallo" }
docker compose up -d odoo

Write-Host ""
Write-Host "Listo: abre http://localhost:8069  (usuario admin; la clave esta en .env, ODOO_ADMIN_PASSWORD)"
