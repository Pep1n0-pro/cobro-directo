# Cobro Directo

**CoDi para cualquier punto de venta o ERP.** El cliente paga desde la app de su banco, el negocio no paga comisión de tarjeta y el pago se registra y se concilia solo. La primera versión funciona sobre Odoo 19 Community.

[Página del proyecto](https://pep1n0-pro.github.io/cobro-directo/) · [Demo en línea](https://cobro.calzadoteran.com.mx) · [Video (2:36)](https://youtu.be/peHCri9ReOg) · [Cómo probarlo](docs/como_probarlo.md) · [Hacia dónde va](https://pep1n0-pro.github.io/cobro-directo/proyeccion/)

Los negocios cobran con su punto de venta o su ERP: con terminal pagan comisión, y si aceptan transferencia alguien revisa el banco y captura el pago a mano. Cobro Directo lleva **CoDi®** (Banxico) al sistema con el que el negocio ya cobra, a través del API de [pey](https://pey.mx/api-codi): el cliente paga desde la app de su banco, el dinero llega directo a la cuenta del negocio y, cuando pey avisa con un webhook firmado, la venta se valida sola o la factura queda pagada y conciliada. Nadie revisa el banco.

**Sin cambiar de sistema.** Pedirle a un negocio que cambie de punto de venta casi nunca funciona: es un cambio muy brusco. Por eso Cobro Directo se adapta a lo que el negocio ya usa: el cobro con CoDi entra en su misma caja, el pago se registra en su misma contabilidad y el cliente no sale a otra plataforma. La tecnología se adapta al negocio, no al revés.

**Para cualquier punto de venta o ERP.** El corazón es un [motor en Python puro](addons/cobro_directo/cobro_motor/README.md), separado de cualquier sistema: crea los cobros CoDi en pey, verifica la firma de cada aviso, evita aplicar dos veces el mismo pago y confirma el monto con la API. Lo único que cambia de un sistema a otro es el adaptador que conecta ese motor con sus ventas, facturas y caja.

**¿Por qué empezar por Odoo?** La primera versión es un adaptador para **Odoo 19 Community** porque es de código abierto y lo usan miles de negocios, y no encontramos otra integración de CoDi para Odoo que confirme el pago sola. El siguiente paso es llevar el mismo motor a otros puntos de venta y ERP.

Proyecto para el **Hackatón México 2026**.

## Un cobro real

El 9 de diciembre de 2026 se pagó $0.01 desde la app de Banco Azteca: pey mandó el webhook a los pocos segundos, Odoo verificó la firma, confirmó el monto con la API y la factura quedó **pagada y conciliada sola** (clave de rastreo 2612090116500301484H).

El 12 de diciembre se probó «Pide y paga» con dinero real: un pedido de $0.01 del Cine Luna, hecho y pagado desde el celular, llegó pagado a la caja y la caja lo mandó a imprimir sola.

## Qué hace

- **Facturas y pedidos:** QR de CoDi en pantalla, en el PDF y en el correo; cobro directo al celular del cliente y liga de pago por WhatsApp. Al pagarse, la factura se concilia sola.
- **Punto de venta:** método de pago CoDi con el QR en la pantalla del cliente (sirve una tableta vieja), en un ticket impreso o como cobro al celular. Al pagarse: aviso verde, campanita y venta validada.
- **Pide y paga desde el celular:** un QR pegado en el mostrador abre el menú; el cliente pide, paga con CoDi y el pedido llega pagado a la caja con su número para recoger. Sin filas y sin máquinas de autoservicio. Si quiere, su celular se recuerda en su teléfono y el siguiente cobro le llega solo.
- **Descuento por pagar con CoDi (opcional):** el negocio no paga comisión y puede compartir el ahorro; al elegir CoDi en la caja se agrega solo el descuento (3% en la demo, en «Mostrador Terán»).
- **Tablero de cobros:** pagados, pendientes y vencidos.

<table>
<tr>
<td width="33%"><img src="addons/calzado_teran_demo/static/img/fotos/portada_panaderia.jpg" alt="Menú en el celular de una panadería"></td>
<td width="33%"><img src="addons/calzado_teran_demo/static/img/fotos/portada_cine.jpg" alt="Menú en el celular de un cine"></td>
<td width="33%"><img src="addons/calzado_teran_demo/static/img/fotos/portada_sushi.jpg" alt="Menú en el celular de una barra de sushi"></td>
</tr>
<tr>
<td>Panadería: «pide desde tu celular»</td>
<td>Cine: «pide desde tu butaca»</td>
<td>Barra de sushi: «pide desde tu lugar»</td>
</tr>
</table>

Los tres son negocios ficticios de la demo; las fotos son de licencia libre ([créditos](addons/calzado_teran_demo/static/img/fotos/CREDITOS.md)).

## Seguridad

- Cada webhook de pey se verifica con su firma (Standard Webhooks) y se descartan los avisos repetidos por `webhook-id` y por `transactionId`.
- Antes de aplicar un pago, el monto se confirma con `GET /transaction/{id}` de pey.
- La llave de pey y el secreto del webhook se guardan **cifrados** con una clave maestra del `.env`; en pantalla solo se ven los últimos 4 caracteres.
- Tope por cobro para las pruebas con dinero real (en la demo, $0.01).
- La página pública de pago limita los cobros al celular por hora, para que nadie la use para molestar a otros números.
- El usuario del jurado no puede ver la llave ni cambiar el tope.

## Cómo está hecho

```mermaid
flowchart LR
    C["Cliente<br/>(app de su banco)"] -- "escanea el QR<br/>o acepta la notificación" --> B["Banxico<br/>CoDi / SPEI"]
    O["Odoo 19<br/>Cobro Directo"] -- "POST /codi/qr<br/>POST /codi/pn" --> P["API de pey"]
    P -- "Mensaje de cobro" --> B
    B -- "pago confirmado" --> P
    P -- "webhook firmado" --> T["Túnel de Cloudflare"] --> O
    O -- "GET /transaction/{id}<br/>(confirma el monto)" --> P
    O -- "factura pagada y conciliada<br/>venta validada · pedido pagado" --> N["Negocio"]
```

## Cómo está armado

```
addons/
├── cobro_directo/            Módulo de Odoo (adaptador)
│   ├── cobro_motor/          ← MOTOR en Python puro: no importa Odoo, se puede reusar en otro sistema
│   ├── models/               Proveedor de pago "CoDi", cobros, facturas, pedidos
│   ├── controllers/          Webhook /cobro-directo/webhook
│   └── cifrado.py            Llave y secreto cifrados (Fernet) con clave maestra del .env
├── cobro_directo_pos/        Terminal de pago CoDi para el Punto de venta
├── cobro_directo_pedidos/    Pide y paga: pedido desde el celular (QR en el mostrador) pagado con CoDi
├── cobro_directo_descuento/  Descuento automático en la caja al pagar con CoDi (opcional)
├── pos_puente_impresion/     Imprimir los tickets del POS en una tableta Android (app «Puente de impresión»)
└── calzado_teran_demo/       Datos de demostración: la reparadora Calzado Terán y tres negocios ficticios (panadería, cine y sushi)
pruebas_motor/                Pruebas del motor (pytest, sin Odoo)
web/                          Página del proyecto (Astro), publicada en GitHub Pages
```

El **motor** (`cobro_motor`) sabe hablar con pey: crea QR y cobros al celular, consulta transacciones, verifica la firma de los webhooks (Standard Webhooks) y evita procesar dos veces el mismo aviso. Detalle en [su README](addons/cobro_directo/cobro_motor/README.md). El **módulo de Odoo** solo traduce eso a facturas, pagos y punto de venta.

## Instalación rápida (Docker)

Necesitas Docker y Node.js.

```powershell
git clone https://github.com/Pep1n0-pro/cobro-directo.git
cd cobro-directo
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
| Punto de venta | "Mostrador Terán" con efectivo y banco, y tres negocios ficticios con fotos para mostrar que sirve para cualquier giro: "Panadería La Vecina", "Cine Luna" (dulcería) y "Barra Umi · Sushi". Cada uno trae un producto de $0.01 para pruebas con dinero real y, con `cobro_directo_pedidos`, el pedido desde el celular con su portada |

Los clientes de ejemplo **no tienen teléfono**. Así nunca se manda por error un cobro a un celular real.

## Configuración del proveedor CoDi

En Odoo: **Facturación → Configuración → Pagos en línea → Proveedores de pago → CoDi** (con la contabilidad de Enterprise, el menú se llama Contabilidad).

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

## Cobrar una factura o un pedido

1. Abre una factura publicada (o un pedido) y presiona **Cobrar con CoDi**.
2. Aparece el QR con el monto y un contador hasta que vence (15 minutos por defecto).
3. El cliente lo escanea con la app de su banco. Cuando pey manda el webhook firmado, la ventana se pone **verde**, suena una campanita, la factura queda **pagada y conciliada** sola y en su historial queda la clave de rastreo.

En **modo de prueba**, el botón **Simular pago** manda a Odoo el mismo aviso que mandaría pey, firmado con el secreto del webhook. Puedes cambiar el monto, repetir el aviso o firmarlo mal para ver cómo se manejan esos casos.

| Caso | Qué pasa |
|---|---|
| Pago exacto | Transacción confirmada → pago contable → factura conciliada. |
| Firma inválida o cuerpo alterado | HTTP 401. No se registra ni se cambia nada. |
| Mismo aviso dos veces (mismo `webhook-id`) | Se aplica una sola vez; el segundo responde 200 «duplicado». |
| Mismo pago con otro aviso (mismo `transactionId`) | Tampoco se repite: el ID de pago de pey es único en la base. |
| Paga menos | Se registra lo que llegó (conciliación parcial), el cobro queda «Monto distinto» y se crea una actividad para revisarlo. |
| Paga de más | La factura queda pagada, lo extra queda como saldo a favor y se crea una actividad. |
| El QR se paga dos veces | El segundo pago queda como saldo a favor y se crea una actividad para devolverlo o aplicarlo. |
| Venció sin pago | Cada 2 minutos una tarea lo marca «Vencido» y cancela la transacción. Antes le pregunta a pey si llegó un pago sin aviso. |
| Pagan justo al vencer | El dinero sí llegó: se aplica igual y se anota que llegó tarde. |
| Se cayó el túnel o no llegó el webhook | La misma tarea consulta a pey (`/transaction/codi/qr/{idc}`) y aplica los pagos que encuentre. Si después llega el webhook, no se repite. |
| En producción | Antes de aplicar, cada pago se confirma con `GET /transaction/{id}`: el webhook es la señal y la API es la fuente de verdad. |
| Cobro simulado en producción | Nunca se aplica: los cobros simulados y los reales no se mezclan. |

## Cobro al celular, WhatsApp y liga de pago

En la factura y en el pedido hay dos botones más:

- **Enviar cobro al celular**: le llega al cliente una solicitud de cobro de CoDi en la app de su banco (`POST /codi/pn`) y solo tiene que aceptarla. Con dinero real, el número siempre lo teclea quien cobra; no se toma solo del contacto. La ventana espera en vivo igual que con el QR.
- **Enviar por WhatsApp**: abre `https://wa.me/52…?text=…` con un mensaje listo y la **liga de pago**. No usa la API de WhatsApp. Si no hay número, WhatsApp deja elegir el contacto.

La **liga de pago** (`/cobro-directo/pagar/factura/<id>?access_token=…`) es una página pública para el cliente, pensada para celular:

- El QR de CoDi con el monto, el contador y los pasos para pagar.
- Si el cliente paga desde el mismo celular (y no puede escanear su propia pantalla), escribe su número y le llega el cobro a su banco. Hay un máximo de 3 por hora para que nadie use la liga para llenar de solicitudes un celular.
- Se pone verde sola cuando llega el pago.
- Solo funciona con el token del documento. Abrir la liga varias veces (por ejemplo, con la vista previa de WhatsApp) reusa el mismo QR.

## Punto de venta

El módulo `cobro_directo_pos` (se instala solo si tienes Punto de venta y Cobro Directo) agrega la terminal de pago **CoDi**:

1. En **Punto de venta → Configuración → Métodos de pago** crea uno con Integración «Terminal» y Terminal de pago «CoDi (Cobro Directo)». Usa el mismo proveedor y las mismas llaves cifradas que las facturas.
2. En la caja, al elegir **CoDi**, aparece el QR con el monto y el contador.
3. Cuando llega el pago, el servidor avisa al instante a la caja por websocket (y la caja pregunta cada 4 segundos de respaldo). La ventana se pone **verde**, suena una campanita y **la venta se valida sola** (opción «Validar automáticamente» de la caja).

Para el cliente que está del otro lado del mostrador hay tres formas de pagar:

- **Pantalla del cliente** (segundo monitor u otro aparato): el QR aparece solo en la pantalla del cliente de Odoo. Se abre desde la caja: menú ☰ → Pantalla del cliente. En la misma compu, arrastra esa ventana al segundo monitor. En otro aparato (una tableta frente al cliente), escanea el QR que muestra la caja o abre esa dirección; llega por internet y no necesita iniciar sesión.
- **Enviar al celular**: en la misma ventana del cobro, la cajera teclea el celular del cliente y le llega el cobro a la app de su banco. El QR se da de baja y la caja sigue el cobro nuevo.
- **Imprimir QR**: un ticket con el QR para la impresora de tickets (o la impresión del navegador si no hay impresora).

En la caja el QR dura menos (8 minutos por defecto, mínimo 6; se cambia en el proveedor: «Vigencia del QR en la caja»). Un QR de CoDi acepta pagos hasta que vence, así que conviene que dure poco.

### Imprimir en una tableta Android sin diálogo (app «Puente de impresión»)

El módulo `pos_puente_impresion` (opcional) imprime los tickets del punto de venta, el recibo y el ticket del QR, directo en una impresora térmica de red o Bluetooth. Usa la app Android «Puente de impresión», que escucha en la misma tableta en `http://127.0.0.1:8765`.

1. En la configuración de la caja, activa «Imprimir con la app Puente de impresión». Pon el nombre de la impresora como está en la app (`tickets`) y el ancho: 576 puntos para papel de 80 mm, 384 para 58 mm.
2. Al abrir la caja, Odoo pregunta a la app si está y si tiene esa impresora. Si responde, el ticket se dibuja como imagen, se convierte en comandos de impresora térmica (ESC/POS, con corte de papel) y se manda a la app. Si no responde (por ejemplo, en la compu), se imprime como siempre con el navegador.
3. Si la app tiene una lista de «Páginas permitidas», agrega la dirección de tu Odoo.

**En una compu** no hay app: la caja abre la ventana de imprimir del navegador. Para que imprima sin esa ventana, abre la caja en Edge o Chrome con la opción `--kiosk-printing` (en un perfil aparte) y deja la impresora de tickets como predeterminada de Windows.

La caja de Odoo 19 necesita un navegador reciente: Chrome 122 o más nuevo. Con Chrome 101, la caja y la pantalla del cliente se quedan en blanco. En una tableta vieja (Android 8) funciona Firefox.

Mientras la caja o la pantalla del cliente están abiertas, `cobro_directo_pos` le pide al navegador que no apague la pantalla (Screen Wake Lock). Así la tableta del mostrador no se apaga con el QR a medias.

En el punto de venta **no se crea una transacción de pago aparte**: la venta registra su pago al cerrar la caja y crear otro contaría el dinero dos veces. Un pago con monto distinto no valida la venta y deja una actividad. Un pago que llega después de cancelar el cobro también deja una actividad para revisar si hay que devolverlo.

## Pide y paga desde el celular

Módulo `cobro_directo_pedidos`. Une el pedido desde el celular de Odoo (`pos_self_order`) con CoDi:

1. El negocio pega en el mostrador o en la mesa el QR de su caja (Punto de venta → Configuración → Ajustes, sección del menú QR → «Imprimir códigos QR»).
2. El cliente lo escanea, elige del menú y toca **Pagar**: Odoo lo manda a la página de CoDi con el QR (o el cobro directo a su celular, si paga desde el mismo teléfono).
3. Al llegar el webhook firmado de pey, la transacción se confirma por el flujo estándar de Odoo: el pedido queda **pagado**, la caja lo recibe y el cliente ve «Estamos preparando su orden» con su número.
4. Opcional: si el negocio no tiene a nadie en la caja, el cliente puede avisarle por WhatsApp. El botón solo aparece si se llena el campo «WhatsApp del negocio para pedidos» del proveedor CoDi; en la demo pública está vacío, para no publicar un número. El mensaje lleva una liga a `/cobro-directo/comprobante/...` que confirma en Odoo que el pago es real.

**Qué cambia en cada negocio.** El pedido ya llega pagado y confirmado por el banco, así que nadie tiene que estar cobrando:

- **Panadería:** se acaba la fila para pagar. El cliente pide mientras escoge y solo pasa a recoger; el mostrador despacha con un flujo constante en lugar de detenerse en cada cobro.
- **Barra de sushi (o cualquier restaurante pequeño):** los pedidos entran solos y pagados; la caja queda como comanda. Una sola persona puede atender su negocio: cocinar y entregar, sin manejar dinero.
- **Cine:** en lugar de kioscos de autoservicio o pantallas, el cliente pide y paga desde su celular, como en una página web pero directo a su banco, y recoge en dulcería. El comprobante puede quedarse en digital: la pantalla del celular con su número sirve para recoger; si el negocio prefiere papel, la caja lo imprime. La demo trae un **«Boleto de prueba · Sala 1 · Función 19:30 ($0.01)»** para mostrar las dos formas. Es una prueba de concepto, no un sistema de boletos: no aparta butacas ni funciones.

**El ticket de entrega.** Cuando un pedido del celular se paga, Odoo le avisa a la caja abierta y la caja manda a imprimir el ticket del pedido, con su número (si la caja no está en pantalla, lo imprime en cuanto se vuelve a ver). Con una impresora de tickets en el mostrador, el negocio prepara el pedido y se lo entrega a quien muestre ese número, sin confusiones. En la tableta, con la app «Puente de impresión», sale directo; en una compu sale con la ventana de imprimir del navegador, o directo con `--kiosk-printing` (ver arriba). Esto es del pedido desde el celular de Odoo; Cobro Directo lo dispara al confirmar el pago CoDi. Probado el 12 de diciembre con un pedido real del Cine Luna y la caja abierta en la compu.

Para activarlo en una caja: `env["pos.config"].browse(<id>).cd_activar_pide_y_paga()` (publica el proveedor CoDi, crea el método «CoDi en línea» y pone el pedido desde el celular para recoger en el mostrador). La página de CoDi entra por el pago en línea estándar de Odoo, así que también debería servir para «Pagar ahora» del portal (eso no está probado todavía).

## Descuento por pagar con CoDi

Módulo opcional `cobro_directo_descuento`. CoDi no le cobra comisión al negocio; con este módulo puede compartir ese ahorro con el cliente. En la configuración de la caja se pone el porcentaje («Descuento por pagar con CoDi»); al elegir CoDi como forma de pago se agrega una línea «Descuento por pagar con CoDi» al ticket, y si la cajera quita el pago CoDi, el descuento se quita también. Usa el descuento global de Odoo (`pos_discount`), así que respeta los impuestos de cada producto.

Es un descuento por usar un medio de pago, no un cargo extra por usar otro (cobrar más por pagar con tarjeta no está permitido en México). Para activarlo: `env["pos.config"].browse(<id>).cd_activar_descuento_codi(3)`.

## QR en el PDF y en el correo de la factura

Al **publicar** una factura (y otra vez al **enviarla**), se prepara un QR de CoDi por el saldo que dura 7 días (se cambia en el proveedor: «Vigencia del QR impreso»).

- **PDF**: recuadro «Paga con CoDi» con el QR, el monto, la fecha de vencimiento y la liga de pago. Si la factura ya está pagada, no sale.
- **Correo**: el mensaje de la factura incluye el QR y un botón «Pagar con CoDi» que abre la liga de pago.
- Odoo 19 imprime en modo de solo lectura, así que el PDF solo **muestra** el QR vigente; nunca lo crea. Si pey fallara al publicar, la factura sale igual, sin QR.
- La transacción de ese QR se queda en borrador hasta que llega el pago. Así no se esconde el botón «Pagar ahora» del portal de Odoo, por si usas otros proveedores de pago.
- Se puede apagar en el proveedor: «QR en el PDF y el correo de la factura».

## Vista de cobros

Todos los cobros están en **Facturación → Clientes → Cobros CoDi** (también en Ventas → Órdenes). Es un tablero por estado (Pendiente, Pagado, Vencido, Monto distinto…) con el total de cada columna. También hay lista, tabla dinámica y gráfica por día. Los avisos recibidos están en Configuración → Avisos de pey.

## Publicar con HTTPS (túnel de Cloudflare)

pey necesita una dirección https para mandar los webhooks. El proyecto trae un servicio `tunel` (cloudflared) que expone Odoo sin abrir puertos de la casa:

1. Una sola vez, con `cloudflared tunnel login` hecho:
   ```bash
   cloudflared tunnel create --credentials-file cloudflared/credenciales.json cobro-directo
   cloudflared tunnel route dns cobro-directo cobro.tudominio.com
   ```
2. Copia `docker/cloudflared.ejemplo.yml` a `cloudflared/config.yml` y pon el ID del túnel y tu subdominio. La carpeta `cloudflared/` no se sube a git.
3. En `.env` pon `ODOO_BASE_URL=https://cobro.tudominio.com` y aplica:
   ```bash
   docker compose up -d odoo
   docker compose exec -T odoo bash -c "odoo shell -d cobro --no-http < /opt/cobro/ajustes_iniciales.py"
   docker compose --profile tunel up -d tunel
   ```

Para probar el camino completo desde internet en modo de prueba, manda un aviso firmado que entre por el túnel:

```bash
docker compose exec -T -e URL_WEBHOOK=https://cobro.tudominio.com/cobro-directo/webhook odoo \
  bash -c "odoo shell -d cobro --no-http < /opt/cobro/simular_webhook.py"
```

## Pasar a producción con pey

1. En el portal de pey (Desarrolladores → engrane de tu llave → Webhook), crea el webhook con la URL que muestra el proveedor CoDi: `https://cobro.tudominio.com/cobro-directo/webhook`. Copia el secreto (`whsec_…`): solo se muestra una vez.
2. Pega en `.env` los valores de `PEY_API_KEY=` y `PEY_WEBHOOK_SECRET=`. Después:
   ```bash
   docker compose up -d odoo          # recrea el contenedor para que lea el .env
   docker compose exec -T odoo bash -c "odoo shell -d cobro --no-http < /opt/cobro/configurar_proveedor.py"
   docker compose exec -T odoo python3 /opt/cobro/humo_pey.py   # crea UN QR de $0.01 que vence en 6 min
   ```
3. En Odoo, pon el proveedor CoDi en **Habilitado**. El **tope por cobro real** queda en $0.01 hasta que lo cambies.
4. Haz un pago real de $0.01 con la factura de demostración «Prueba de cobro ($0.01)». En los «Webhook Logs» del portal de pey revisa que el aviso llegó con 200.

pey no tiene ambiente de pruebas: todo lo que se pague a la cuenta de prueba de pey **no se devuelve**. Por eso el tope de $0.01.

## Reiniciar los datos de demostración

```bash
docker compose stop odoo
docker compose run --rm odoo bash /opt/cobro/reiniciar_demo.sh   # BORRA la base «cobro» y la recrea
docker compose up -d odoo
```

## Siguientes pasos (fuera del alcance del hackatón)

También en la página del proyecto, con animación y una mini demo: [Hacia dónde va](https://pep1n0-pro.github.io/cobro-directo/proyeccion/).

- **Complemento de pago del SAT**: cuando una factura se paga después de emitida (método PPD), el SAT pide timbrar un «complemento de pago». El pago CoDi ya trae fecha, monto y clave de rastreo; falta timbrarlo, con la facturación electrónica de Odoo Enterprise (`l10n_mx_edi`) o con un PAC.
- **Varias empresas en el mismo Odoo**: hoy cada base de datos usa una sola cuenta de pey (una llave y un webhook), así que todo se cobra a la misma cuenta bancaria; las cuatro cajas de la demo son de la misma empresa. Para que cada empresa cobre a su propia cuenta habría que guardar una llave de pey por empresa y, al llegar el aviso, saber de cuál es (pey manda el `apiKeyId`), o usar una sola llave con una cuenta CLABE por empresa (`bankAccountId`). Las dos formas necesitan varias llaves o cuentas de pey para probarse.
- **Comprobante de Banxico (CEP)**: con la clave de rastreo que ya se guarda en cada pago, bajar de Banxico el comprobante oficial de la transferencia y adjuntarlo al pago como prueba.
- **Toca y paga con NFC**: una calcomanía NFC fija en el mostrador abre en el celular el cobro pendiente de la caja; el monto cambia en cada venta sin regrabarla y el pago sigue siendo con CoDi, sin comisión.
- **Propuesta: turistas que pagan con un QR** (propuesta grande que necesita a pey, a una fintech autorizada y la aprobación de Banco de México; [mini demo](https://pep1n0-pro.github.io/cobro-directo/turistas/), solo una simulación): un turista sin pesos, en un taxi, un mercado o un museo, escanea el QR con la app de pago de su país y paga en su moneda; pey conectaría la app del turista con una fintech autorizada (o pey se volvería una) que cambia la moneda y manda los pesos por SPEI a la cuenta del negocio, sin casa de cambio de por medio. Banco de México tendría que permitir que el QR de CoDi se pague desde fuera, con reglas para el cambio de moneda y para saber quién paga. Si pey avisa igual que hoy, Cobro Directo lo registra sin cambios.
- **Devoluciones**: la API de pey todavía no permite devolver un pago. Hoy, si alguien paga de más o dos veces, queda como saldo a favor con una actividad para devolverlo a mano.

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
- Para la página del proyecto (`web/`): **Astro** y las letras **Geist** y **Geist Mono** (licencia OFL), por npm. El diseño sigue las reglas de [taste-skill](https://github.com/Leonxlnx/taste-skill) (licencia MIT, de Leonxlnx) como guía: una sección por pantalla, mismas orillas, un solo sistema de botones y tarjetas; el código es propio y no se copió nada de su kit. Las páginas que Fernando hizo antes para su negocio sirvieron solo como referencia visual; no se copió su código.
- El skill [`pey-codi-integration`](https://github.com/danterobles/pey-skill-codi) (licencia MIT, de Dante Robles), guardado en `.claude/skills/`. Es documentación para el asistente de código, no código del módulo.
- El **logo de Calzado Terán**, propiedad del negocio, usado en los datos de demostración.
- **Fotos de los productos de ejemplo** (panadería, cine y sushi): de licencia libre (CC BY, CC BY-SA), de Wikimedia Commons y Flickr, encontradas con Openverse. Se recortaron y redujeron; las portadas combinan una foto con texto. Autor, licencia y liga de cada una en [CREDITOS.md](addons/calzado_teran_demo/static/img/fotos/CREDITOS.md).
- La app Android **«Puente de impresión»**, que Fernando Terán hizo antes para el sistema de su negocio: recibe tickets en la misma tableta y los manda a la impresora térmica. También la forma de convertir un ticket en comandos de impresora (ESC/POS) de ese sistema. El módulo `pos_puente_impresion` sí se escribió en el hackatón: toma el ticket de la caja de Odoo, lo convierte de la misma forma y se lo pasa a la app. La app no está en este repositorio.

## Licencia

[MIT](LICENSE), © 2026 Fernando Terán: cualquiera puede usar, cambiar y distribuir este código, siempre que conserve el aviso de licencia con el crédito. No cubre lo que es de otros: el logo de Calzado Terán (propiedad del negocio), las fotos de ejemplo (cada una con su licencia en [CREDITOS.md](addons/calzado_teran_demo/static/img/fotos/CREDITOS.md)) y el skill de pey (MIT, de Dante Robles).

## Equipo

- Fernando Terán. Participa solo.

## Aviso

Este proyecto es independiente: **no es un producto oficial de pey ni de Banxico** ni está afiliado a ellos. CoDi® es una marca registrada de Banco de México.
