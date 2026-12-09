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

## Cómo está armado

```
addons/
├── cobro_directo/            Módulo de Odoo (adaptador)
│   ├── cobro_motor/          ← MOTOR en Python puro: no importa Odoo, se puede reusar en otro sistema
│   ├── models/               Proveedor de pago "CoDi", cobros, facturas...
│   └── cifrado.py            Llave y secreto cifrados (Fernet) con clave maestra del .env
└── calzado_teran_demo/       Datos de demostración de una reparadora de calzado
```

El **motor** (`cobro_motor`) sabe hablar con pey: crea QR y cobros al celular, consulta transacciones, verifica la firma de los webhooks (Standard Webhooks) y evita procesar dos veces el mismo aviso. Detalle en [su README](addons/cobro_directo/cobro_motor/README.md). El **módulo de Odoo** solo traduce eso a facturas, pagos y punto de venta.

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

## Configuración del proveedor CoDi

En Odoo: **Contabilidad → Configuración → Proveedores de pago → CoDi**.

| Campo | Qué poner |
|---|---|
| Estado | **Modo de prueba** = simulación: no se llama a pey ni se mueve dinero. **Habilitado** = cobros reales. |
| Llave de la API de pey | La que creas en el portal de pey (Desarrolladores → Crear API Key). |
| Secreto del webhook | El `whsec_…` que pey muestra una sola vez al crear el webhook. |
| URL del webhook | Cópiala al portal de pey. Debe ser `https://…/cobro-directo/webhook`. |
| Tope por cobro real | Seguro para pruebas reales: en producción no deja cobrar más de esto. Por defecto, $0.01. |

La llave y el secreto **se guardan cifrados** (Fernet) con la clave maestra `COBRO_DIRECTO_CLAVE_MAESTRA` del `.env`, que está fuera de la base de datos y de git. En pantalla nunca se vuelven a mostrar; solo los últimos 4 caracteres.

También puedes ponerlas en el `.env` (`PEY_API_KEY`, `PEY_WEBHOOK_SECRET`) y cargarlas con:

```bash
docker compose run --rm odoo bash -c "odoo shell -d cobro --no-http < /opt/cobro/configurar_proveedor.py"
```

## Pruebas automáticas

```bash
# Motor (Python puro, sin Odoo)
pip install pytest standardwebhooks
pytest

# Módulos de Odoo (en una base aparte, cobro_pruebas, que se recrea cada vez)
docker compose run --rm odoo bash /opt/cobro/probar.sh
```

Las dos corren solas en GitHub Actions en cada PR. Prueba real mínima contra pey (crea un QR de $0.01 que vence en 6 minutos, no corre en GitHub): `docker compose run --rm odoo python3 /opt/cobro/humo_pey.py`.

## Qué existía antes del hackatón

Todo el código de este repositorio se escribió durante el hackatón. Lo que ya existía:

- **Odoo 19 Community** y sus módulos oficiales (`l10n_mx`, `sale_management`, `point_of_sale`, `payment`, `account_payment`), más las librerías de Python que trae la imagen oficial `odoo:19`. Se usaron `payment_stripe` y `pos_mercado_pago` como referencia de patrones; no se copió su código.
- **PostgreSQL** y **Docker**.
- El skill [`pey-codi-integration`](https://github.com/danterobles/pey-skill-codi) (licencia MIT, de Dante Robles), guardado en `.claude/skills/`. Es documentación para el asistente de código, no código del módulo.
- El **logo de Calzado Terán**, propiedad del negocio, usado en los datos de demostración.

## Aviso

Este proyecto es independiente: **no es un producto oficial de pey ni de Banxico** ni está afiliado a ellos. CoDi® es una marca registrada de Banco de México.
