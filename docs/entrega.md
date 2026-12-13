# Entrega del hackatón

Hackatón México 2026 (pey, AI Builders México y SpaceXAI). Se entrega en el Portal [pey.build](https://pey.build).

- Cierre de postulación y entrega: **15 de diciembre de 2026, 23:59** (hora de la Ciudad de México). No hay entregas tardías.
- El Portal deja editar la entrega hasta el cierre: se manda una primera versión completa y se actualiza después (por ejemplo, el video).
- Resultados: 19 de diciembre de 2026. La demo debe seguir en línea por lo menos hasta esa fecha (recomendado: 31 de enero de 2027).
- Después del cierre no se suben cambios grandes a la demo.

## Antes de mandar

- [x] Proyecto creado en el Portal; nombre: «Cobro Directo: cobra con CoDi en tu punto de venta».
- [x] Pago real de $0.01 de punta a punta (9-dic, Banco Azteca → factura pagada y conciliada sola).
- [x] Demo pública en línea: https://cobro.calzadoteran.com.mx (proveedor en producción, tope de $0.01 por cobro).
- [x] Usuario para el jurado `jurado@cobrodirecto.demo`, sin permisos de administrador.
- [x] Contraseña del usuario del jurado (la puso Fernando; está en Bitwarden, no en el repo).
- [x] Usuario `demo` archivado (12-dic).
- [x] Pide y paga probado con dinero real: pedido de $0.01 pagado desde el celular (12-dic).
- [x] Video de 2:41 en YouTube: https://youtu.be/goMNHMuEPTs ([guion](guion_video.md)).
- [x] Integrantes: Fernando Terán (participa solo).
- [x] Repositorio público (12-dic), licencia MIT.
- [ ] Pago de prueba de $0.01 el 14 o 15 de diciembre (ese día entran las nuevas reglas de CoDi en los bancos).
- [x] Compu prendida, sin suspensión ni actualizaciones de Windows, hasta el 19 de diciembre (Fernando).
- [x] Sin llaves, CLABEs ni teléfonos de terceros en el video (revisado por Fernando) ni en el repo (revisado el 12-dic).

## Textos para el Portal

### Nombre

Cobro Directo: cobra con CoDi en tu punto de venta

### Descripción (máximo 500 palabras)

Cobro Directo lleva CoDi al punto de venta con el que el negocio ya cobra, a través del API de pey. El cliente paga desde la app de su banco, el dinero llega directo a la cuenta del negocio sin comisión, y el sistema se entera solo: cuando llega el aviso firmado de pey, la venta se valida sola o la factura queda pagada y conciliada.

**El problema.** Los negocios cobran con su punto de venta. Con terminal pagan entre 3 y 4% de comisión; si aceptan transferencia, alguien tiene que revisar el banco, confirmar el pago y capturarlo a mano.

**Por qué Odoo.** Lo construimos sobre Odoo 19 Community porque es de código abierto y lo usan miles de negocios. No encontramos una integración de CoDi para Odoo que confirme el pago sola. Pero la parte que habla con pey es un motor en Python puro, separado de Odoo: la misma implementación se puede llevar a cualquier punto de venta o sistema administrativo.

**Qué hace.**
- **Facturas y pedidos:** QR de CoDi, cobro directo al celular, liga de pago por WhatsApp y QR en el PDF y el correo. Al pagarse, la factura se concilia sola.
- **Punto de venta:** método de pago CoDi. El QR aparece en la pantalla del cliente, en un ticket impreso o como cobro al celular. Al pagarse: aviso verde, campanita y la venta se valida sola. Opcional: descuento automático al pagar con CoDi, para compartir el ahorro de la comisión.
- **Pide y paga desde el celular:** un QR pegado en el mostrador abre el menú del negocio; el cliente pide, paga con CoDi y el pedido llega pagado a la caja con su número para recoger. Nadie tiene que cobrar: en la panadería se acaba la fila, en una barra de sushi una sola persona cocina y entrega, y en el cine se pide desde la butaca sin kioscos; solo hace falta imprimir el ticket o el boleto.
- **Tablero de cobros:** pagados, pendientes y vencidos.

**Cómo usa el API de pey.**
- Crea Mensajes de Cobro CoDi por QR (`POST /codi/qr`) y por notificación al celular (`POST /codi/pn`).
- Recibe los webhooks firmados (Standard Webhooks): verifica la firma, descarta avisos repetidos por `webhook-id` y por `transactionId`, y antes de aplicar un pago confirma el monto con `GET /transaction/{id}`.
- Si el aviso no llega, una tarea revisa en pey los cobros pendientes.
- Resuelve pagos de más o de menos, QR pagados dos veces y pagos tardíos.
- Llaves cifradas y tope por cobro para las pruebas con dinero real.

**Probado en producción.** El 9 de diciembre se pagó $0.01 desde Banco Azteca: pey mandó el webhook, Odoo verificó la firma y el monto, y la factura quedó pagada y conciliada sola.

**Cómo está hecho.** Odoo 19 Community, Python y PostgreSQL en Docker, con más de 150 pruebas automáticas.

### Demo pública

- Liga: https://cobro.calzadoteran.com.mx
- Usuario: `jurado@cobrodirecto.demo`
- Contraseña: _(la pone Fernando)_
- Pide y paga, sin iniciar sesión (son las ligas de los QR de mostrador):
  - Cine Luna: https://cobro.calzadoteran.com.mx/pos-self/4?access_token=2fdbbdf6285b4b7a
  - Panadería La Vecina: https://cobro.calzadoteran.com.mx/pos-self/2?access_token=388792c0b2cd4cec
  - Barra Umi · Sushi: https://cobro.calzadoteran.com.mx/pos-self/5?access_token=f41bacb9d02b4254

### Video

https://youtu.be/goMNHMuEPTs

### Repositorio

https://github.com/Pep1n0-pro/cobro-directo-odoo (público, licencia MIT).

### Componentes previos y de terceros

Todo el código del repositorio se escribió durante el hackatón (desde el 8 de diciembre de 2026). Lo que ya existía:

- **Odoo 19 Community** y sus módulos oficiales (contabilidad, ventas, punto de venta, pagos en línea, pedido desde el celular), PostgreSQL, Docker y cloudflared. `payment_stripe` y `pos_mercado_pago` se usaron como referencia de patrones; no se copió su código.
- El skill `pey-codi-integration` (licencia MIT, de Dante Robles), documentación para el asistente de código.
- La app Android «Puente de impresión», que Fernando Terán hizo antes para el sistema de su negocio (manda los tickets de la tableta a la impresora térmica), y su forma de convertir tickets en comandos de impresora (ESC/POS). El módulo `pos_puente_impresion` sí es del hackatón: lleva el ticket de la caja de Odoo a esa app. La app no está en el repositorio.
- El logo de Calzado Terán, propiedad del negocio.
- Fotos de los productos de ejemplo: licencia libre (CC BY y CC BY-SA) de Wikimedia Commons y Flickr; autor y licencia de cada una en `addons/calzado_teran_demo/static/img/fotos/CREDITOS.md`.
- «Panadería La Vecina», «Cine Luna» y «Barra Umi · Sushi» son negocios ficticios de la demo.

### Instrucciones para probar (máximo 1000 palabras)

**Antes de empezar.** La demo está en producción y cobra dinero real, con un tope de **$0.01 por cobro**: usa siempre los productos de $0.01. Lo que se pague va a la cuenta de prueba de pey y no se devuelve. Para pagar hace falta la app de un banco con CoDi; sin ella se puede recorrer todo hasta el QR, y el video muestra el pago.

**1. Pide y paga desde el celular (sin iniciar sesión).**
1. Abre en tu celular el menú del Cine Luna: https://cobro.calzadoteran.com.mx/pos-self/4?access_token=2fdbbdf6285b4b7a (las ligas de la Panadería y de la Barra Umi están en «Demo pública»).
2. Toca «Ordenar ahora» y agrega **«Palomitas de prueba ($0.01)»** o **«Boleto de prueba · Sala 1 · Función 19:30 ($0.01)»** (en la panadería, «Pan de prueba ($0.01)»; en el sushi, «Pieza de prueba ($0.01)»). Toca «Pagar» dos veces.
3. En la pantalla de pago elige **CoDi** y toca «Pagar». Se abre la página de Cobro Directo con el QR y tu número para recoger.
4. Si estás en el mismo celular, escribe tu número en «¿Estás pagando desde este mismo celular?»: te llega la solicitud de cobro a la app de tu banco. Si tienes otro dispositivo, escanea el QR con tu banco.
5. Al pagar, la página se pone verde sola y te lleva a «Estamos preparando su orden» con tu número. En Odoo, el pedido aparece pagado en la caja; si la caja está abierta en un aparato con impresora, manda a imprimir el ticket (o el boleto).
6. Si marcaste «Recordar mi número», el siguiente pedido te manda el cobro solo.
7. Si pides algo de más de $0.01, la página avisa que el negocio está en pruebas y no cobra nada.

**2. Caja del punto de venta.**
1. Entra a la demo con el usuario del jurado. Ve a Punto de venta → «Panadería La Vecina» → abrir la caja.
2. Agrega «Pan de prueba ($0.01)» → Pagar → **CoDi**. Aparece el QR con monto y contador.
3. Para verlo como cliente: menú ☰ → «Pantalla del cliente» y abre esa liga en otra ventana o tableta; el QR aparece ahí.
4. Sin pantalla para el cliente: «Enviar» manda el cobro a un celular (y «Reenviar» lo manda otra vez), o «Imprimir QR» saca un ticket con el QR.
5. Al pagar: aviso verde, campanita y la venta se valida sola.

**3. Factura.**
1. Facturación → Clientes → Facturas → Nuevo. Agrega el producto «Prueba de cobro ($0.01)» y publica.
2. Botón **«Cobrar con CoDi»**: QR en pantalla. También están «Enviar al celular» y «Enviar por WhatsApp» (liga de pago pública).
3. «Imprimir» muestra el PDF con el recuadro «Paga con CoDi».
4. Al pagar, la factura queda pagada y conciliada sola, sin capturar nada.

**4. Tablero.** Facturación → Clientes → Cobros CoDi (o Ventas → Órdenes → Cobros CoDi): cobros pagados, pendientes y vencidos, con totales.

**Seguridad que se puede comprobar.**
- Un aviso sin firma a `https://cobro.calzadoteran.com.mx/cobro-directo/webhook` responde 401.
- El usuario del jurado no ve la llave de pey ni puede cambiar el tope.

## Pagos de prueba

Las pruebas con dinero real son de $0.01. Los pagos de prueba no se devuelven. La CLABE y las llaves no se copian aquí.
