# Cobro Directo para Odoo

Módulo para **Odoo 19 Community** que cobra con **CoDi®** (el sistema de cobros digitales de Banxico) usando la API de [pey](https://pey.mx/api-codi), con **confirmación automática** por webhook.

Proyecto para el **Hackatón México 2026**.

> En construcción. El avance día a día está en [PROGRESO.md](PROGRESO.md).

## Qué problema resuelve

Hoy en Odoo no hay una integración de CoDi que confirme el pago sola. Lo más cercano es copiar una CLABE y revisar el pago a mano. Cobro Directo hace esto:

- Muestra un **QR de CoDi** en la factura, el pedido y el punto de venta.
- Manda el **cobro directo al celular** del cliente (notificación push de CoDi).
- **Marca la factura como pagada y la concilia sola** cuando llega el webhook firmado de pey.
- En el **punto de venta**, valida la venta sola con aviso verde y sonido.

## Instalación rápida (Docker)

Necesitas Docker y Node.js.

```powershell
git clone https://github.com/Pep1n0-pro/cobro-directo-odoo.git
cd cobro-directo-odoo
powershell -ExecutionPolicy Bypass -File scripts\inicializar.ps1
```

El script hace esto:

1. Crea el archivo `.env` con contraseñas aleatorias (nunca se sube a git).
2. Levanta PostgreSQL 16 y Odoo 19 Community.
3. Crea la base `cobro` en español de México, con la localización mexicana (`l10n_mx`), Ventas y Punto de venta.
4. Carga los datos de demostración de la reparadora **Calzado Terán**.

Después abre http://localhost:8069. El usuario es `admin` y la contraseña está en `.env` (`ODOO_ADMIN_PASSWORD`).

En Linux o Mac, los mismos pasos a mano:

```bash
node scripts/crear_env.mjs
docker compose build odoo
docker compose up -d db
docker compose run --rm odoo bash /opt/cobro/inicializar.sh
docker compose up -d odoo
```

### Datos de demostración (Calzado Terán)

| Qué | Detalle |
|---|---|
| Empresa | Calzado Terán, en pesos (MXN), con precios con IVA incluido |
| Servicios | Media suela, tapas, cambio de tacón, costura, limpieza, teñido, cierre, hormado |
| Productos | Plantillas de gel, grasa, agujetas y "Prueba de cobro ($0.01)" sin impuestos |
| Facturas | Una pendiente, una vencida, una de $0.01 para pruebas reales, una pagada y una en borrador |
| Pedidos | Un pedido confirmado y una cotización |
| Punto de venta | "Mostrador Terán" con efectivo y banco |

Los clientes de ejemplo **no tienen teléfono**. Así nunca se manda por error un cobro a un celular real.

## Pruebas automáticas

```bash
docker compose run --rm odoo bash /opt/cobro/probar.sh
```

Las pruebas corren en una base aparte (`cobro_pruebas`), que se borra y se crea cada vez. También corren solas en GitHub Actions en cada PR.

## Qué existía antes del hackatón

Todo el código de este repositorio se escribió durante el hackatón. Lo que ya existía:

- **Odoo 19 Community** y sus módulos oficiales (`l10n_mx`, `sale_management`, `point_of_sale`, `payment`, `account_payment`), más las librerías de Python que trae la imagen oficial `odoo:19`. Se usaron `payment_stripe` y `pos_mercado_pago` como referencia de patrones; no se copió su código.
- **PostgreSQL** y **Docker**.
- El skill [`pey-codi-integration`](https://github.com/danterobles/pey-skill-codi) (licencia MIT, de Dante Robles), guardado en `.claude/skills/`. Es documentación para el asistente de código, no código del módulo.
- El **logo de Calzado Terán**, propiedad del negocio, usado en los datos de demostración.

## Aviso

Este proyecto es independiente: **no es un producto oficial de pey ni de Banxico** ni está afiliado a ellos. CoDi® es una marca registrada de Banco de México.
