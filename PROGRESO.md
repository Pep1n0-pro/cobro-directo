# Progreso

Cierre del hackatón: **15 de diciembre de 2026, 23:59 (hora CDMX)**.

## Qué funciona
- **Paso 1 (8-dic, PR #1):** Odoo 19 Community + PostgreSQL 16 en Docker, en http://localhost:8069 (solo desde esta PC).
  - Base `cobro` en español de México, plan contable mexicano y pesos.
  - Datos de Calzado Terán: 8 servicios, 4 productos (uno de $0.01 para pruebas reales), 6 clientes sin teléfono, 5 facturas (pendiente, vencida, $0.01, pagada y borrador), 1 pedido, 1 cotización y el punto de venta "Mostrador Terán".
  - Comprobé que una prueba que falla sí hace fallar todo (en la PC y en GitHub).
- **Paso 2 (8-dic):** motor en Python puro + proveedor de pago "CoDi".
  - Motor `cobro_motor` sin Odoo: cliente de pey (QR, push, consultas), firma Standard Webhooks, control de duplicados, procesador de webhooks y simulador. 85 pruebas; las firmas se comprueban contra la librería oficial.
  - Proveedor "CoDi" en Odoo: llave y secreto cifrados con la clave maestra del `.env` (en pantalla solo se ven los últimos 4 caracteres), URL del webhook, modo de prueba = simulación y tope de $0.01 por cobro real. 11 pruebas.

- **Paso 3 (8-dic):** botón "Cobrar con CoDi" en factura y pedido.
  - Ventana con el QR, contador de vencimiento y estado en vivo. Al llegar el pago se pone verde y suena una campanita.
  - Webhook en `/cobro-directo/webhook`: firma Standard Webhooks, duplicados por `webhook-id` y por `transactionId`, y en producción confirmación con la API.
  - Factura pagada y conciliada sola, con el flujo estándar de Odoo (transacción → pago → conciliación). El pedido se confirma solo al pagarse.
  - Casos especiales: monto menor o mayor, QR pagado dos veces, vencido y pago que llega tarde. Si no llega el webhook, la tarea de cada 2 minutos le pregunta a pey.
  - Botón "Simular pago" (modo de prueba) que manda un webhook firmado de verdad, con opciones para monto distinto, aviso repetido y firma inválida.
  - 37 pruebas de Odoo (21 nuevas del webhook, por HTTP de punta a punta).
  - Probado en el navegador:
    - Factura de $2,400 de la zapatería → QR → simular pago → verde → factura PAGADA.
    - Pedido con la ventana abierta y el pago llegando desde otro proceso (como pey) → se puso verde solo, sonó la campanita y el pedido se confirmó.
- **Paso 4 (8-dic):** punto de venta (módulo `cobro_directo_pos`).
  - Terminal de pago "CoDi" en la caja: QR en pantalla con monto y contador.
  - Aviso instantáneo por websocket y, de respaldo, revisión cada 4 s.
  - Al pagarse: verde, campanita y la venta se valida sola.
  - No crea pagos contables aparte (la venta ya registra el suyo al cerrar la caja), así que el dinero no se cuenta dos veces.
  - Monto distinto o pago después de cancelar → actividad para revisar.
  - 6 pruebas nuevas (43 de Odoo en total). Probado en la caja "Mostrador Terán": media suela $280 → CoDi → pago desde otro proceso → verde → recibo con "CoDi $280.00".
- **Paso 5 (8-dic):** cobro al celular, WhatsApp y liga de pago.
  - "Enviar cobro al celular": push de CoDi. Con dinero real, el número lo teclea quien cobra.
  - "Enviar por WhatsApp": link wa.me con el mensaje y la liga de pago.
  - Página pública de pago para celular: QR, contador, pasos y "¿pagas desde este mismo celular?" (máximo 3 envíos por hora). Se pone verde sola al pagarse.
  - 7 pruebas nuevas (50 de Odoo en total). Probado: liga abierta en tamaño iPhone → pago desde otro proceso → verde; cobro al celular desde el pedido S00001.
- **Paso 6 (8-dic):** QR en el PDF y el correo, y tablero de cobros.
  - Al publicar y al enviar la factura se prepara un QR de CoDi por el saldo que dura 7 días.
  - El PDF lleva el recuadro «Paga con CoDi» (QR, monto, vencimiento y liga). El correo lleva el QR y un botón «Pagar con CoDi».
  - Tablero de cobros por estado (Pendiente, Pagado, Vencido…) con totales, más lista, tabla dinámica y gráfica.
  - 7 pruebas nuevas (57 de Odoo en total). Revisado en pantalla: factura INV/2026/00005 impresa con su QR y tablero con 3 columnas.

- **Paso 7 (8-dic):** Odoo publicado en **https://cobro.calzadoteran.com.mx**.
  - Túnel de Cloudflare nuevo (`cobro-directo`), aparte del túnel del ERP (`erp-teran`), que no se tocó. Corre como un contenedor más del proyecto y se reinicia solo.
  - Certificado válido. El login de Odoo responde 200 y el webhook sin firma responde 401.
  - Probado desde internet: un aviso firmado entró por el túnel y pagó la factura INV/2026/00005.

- **Pago real (9-dic):** Fernando pagó $0.01 con CoDi desde la app de Banco Azteca a la cuenta de prueba de pey (factura INV/2026/00003).
  - pey mandó el webhook firmado a los pocos segundos. Odoo verificó la firma, confirmó el monto con la API de pey (coincidió) y la factura quedó **pagada y conciliada sola**.
  - Clave de rastreo de Banxico guardada: 2612090116500301484H.
  - El proveedor quedó en **producción** con tope de $0.01 por cobro.
- **Mejoras a la caja (9-dic, idea de Fernando):**
  - El QR aparece en la **pantalla del cliente** (segundo monitor).
  - Botón **Enviar al celular** dentro del cobro, para cuando no hay segunda pantalla.
  - Botón **Imprimir QR** (ticket).
  - El QR de la caja dura 8 minutos: un QR acepta pagos hasta que vence.
  - Probado en pantalla con la caja y la pantalla del cliente abiertas a la vez.
- **Preparación del video en la sucursal (9-dic):**
  - Caja nueva **"Panadería La Vecina"** con panes de ejemplo y un "Pan de prueba ($0.01)", con CoDi. En bases que ya existían se agrega sola al actualizar el módulo.
  - **Pantalla del cliente en otro aparato:** probada por internet (`https://cobro.calzadoteran.com.mx`) desde un navegador aparte. Aparece el QR real de pey de $0.01 y se quita al cancelar.
  - Módulo **`pos_puente_impresion`**: el recibo y el ticket del QR se imprimen por la app «Puente de impresión» de la tableta, sin diálogo. Probado en la compu con un Puente falso que convierte lo recibido de vuelta a imagen: ambos tickets salen a 576 puntos, con corte. Sin la app, se imprime con el navegador como antes.
  - Odoo ya no deja que cualquiera se cree una cuenta desde internet (solo por invitación).
  - 62 pruebas de Odoo pasan.
- **La tableta del mostrador (9-dic):**
  - Tiene Chrome 101 y la caja de Odoo 19 necesita Chrome 122 o más nuevo (se queda en blanco). Con el OK de Fernando se instaló **Firefox 161** solo para Odoo; Chrome y el ERP no se tocaron. Sin envío de datos a Mozilla y sin ponerlo como navegador predeterminado.
  - **Caso 1 probado en la tableta:** caja en la compu y la tableta como pantalla del cliente, con el QR real de $0.01.
  - **Caso 2 probado en la tableta:** caja de la Panadería en Firefox → Imprimir QR → app Puente → impresora. Desde casa la impresora (192.168.1.50) no está al alcance, así que el Puente respondió con el error de conexión; la impresión en papel queda para la sucursal.
  - Acceso directo **"Caja CoDi"** en la pantalla de inicio, junto a "Terán ERP".
  - Arreglos que salieron al probar:
    - La pantalla ya no se apaga mientras la caja o la pantalla del cliente están abiertas (Screen Wake Lock).
    - Un error de impresión **cancelaba el cobro**: Odoo cierra todas las ventanas para avisar y eso se tomaba como "la cajera cerró el QR". Ahora solo la X o "Cancelar cobro" lo cancelan, y el QR se queda.
    - Al recargar la caja a media venta, vuelve el QR del cobro pendiente (o se valida si ya se pagó).
    - La primera respuesta del Puente en Firefox tardó ~5 s: la caja la espera en segundo plano.
  - 63 pruebas de Odoo pasan.
- **Revisión contra las reglas del hackatón y arreglos (12-dic):**
  - La carpeta compartida de Docker Desktop se cayó (error de entrada/salida): Odoo seguía en línea, pero sin sonido, sin ícono y sin poder reiniciarse. Ahora la demo corre con los módulos **dentro de la imagen** (`docker-compose.jurado.yml`), sin depender de esa carpeta.
  - **Aviso de privacidad** en `/cobro-directo/privacidad`, ligado desde la página pública de pago (las reglas lo piden porque la página pide el celular).
  - Caja: botón **Reenviar** cuando el cobro al celular no llega (al mismo número o a otro, con pausa de 15 s entre envíos).
  - **QR del ticket impreso más grande y nítido:** se dibuja a su tamaño exacto (5 puntos por cuadrito, ~58 mm en papel de 80 mm). Antes medía 220 px y salía borroso.
  - Usuario `demo` probado: carga las dos cajas, crea cobros reales de $0.01 en la caja y en una factura, y no puede ver ni cambiar el proveedor.
  - Revisado: ninguna llave del `.env` aparece en el historial de git.
  - 65 pruebas de Odoo pasan.
- **Pide y paga desde el celular (12-dic, idea de Fernando):** módulo `cobro_directo_pedidos`.
  - QR pegado en el mostrador → menú en el celular → **Pagar** → página de CoDi (QR o cobro al mismo celular) → webhook firmado → pedido **pagado** en la caja → «Estamos preparando su orden» con su número.
  - La página de pago muestra grande el **número para recoger** (el que anuncia la caja, p. ej. «S2»).
  - Botón **Avisar al negocio por WhatsApp** (si el proveedor tiene el número), con liga a un comprobante en Odoo para que el negocio confirme que el pago es real.
  - CoDi entra al pago en línea estándar de Odoo; «Pagar ahora» del portal debería funcionar igual, pero no está probado.
  - Con dinero real, un pedido mayor al tope muestra un aviso claro al cliente; y hay un límite general de 20 cobros al celular por hora desde la página.
  - Probado en una copia de la base (modo de prueba) en el navegador: pedido de $0.01 → QR → pago → verde → la caja lo muestra pagado. Instalado en la demo para la Panadería (producción, tope $0.01). No se pide el nombre del cliente: el ajuste de Odoo que lo pide obligaría a capturarlo en cada venta de la caja.
  - 70 pruebas de Odoo (5 nuevas).
  - **Recordar el número:** si el cliente lo pide, su celular se guarda en su propio teléfono; la siguiente vez el cobro le llega solo a la app del banco (una sola vez por pedido). Se puede olvidar desde la misma página.
  - **Tres negocios de ejemplo con fotos de licencia libre** (créditos en `addons/calzado_teran_demo/static/img/fotos/CREDITOS.md`): Panadería La Vecina, **Cine Luna** (dulcería, «pide desde tu butaca») y **Barra Umi · Sushi**. Cada uno con su portada del menú, CoDi en la caja, pedido desde el celular y un producto de $0.01. En la demo las tres cajas quedaron abiertas para recibir pedidos.
  - QR de mostrador para imprimir en `respaldos/` (fuera de git).
  - 71 pruebas de Odoo pasan (todos los módulos juntos).
- **Entrega y descuento (12-dic):**
  - Usuario del jurado `jurado@cobrodirecto.demo` (sin permisos de administrador; contraseña puesta por Fernando). Textos para el Portal en `docs/entrega.md`; guion de máximo 3:00 en `docs/guion_video.md`; README al estilo de una entrega. Enfoque: CoDi en el punto de venta; Odoo porque es de código abierto, y el motor se puede llevar a cualquier otro.
  - **Descuento por pagar con CoDi** (módulo opcional `cobro_directo_descuento`, idea de Fernando): al elegir CoDi en la caja se agrega solo el descuento; si se quita el pago CoDi, se quita el descuento. Probado en una copia: Media suela $280 → $271.60 con 3%, QR por $271.60, y de vuelta a $280 al quitar el pago. Activo en la demo solo en «Mostrador Terán» (en las otras cajas se paga con productos de $0.01 y el 3% redondea a cero).
  - La demo ya no depende de la carpeta compartida de Windows: el túnel lee su configuración de un volumen de Docker.
  - 73 pruebas de Odoo pasan.
  - Impresora de tickets de la compu arreglada (apuntaba a un puerto USB viejo) y renombrada «Tickets»; es la predeterminada.
  - README revisado contra la demo: el botón de WhatsApp del pedido es opcional y está apagado en la demo (no hay número del negocio); en la compu la caja imprime con la ventana del navegador (sin ventana con `--kiosk-printing`); menús con sus nombres reales de Community; «Siguientes pasos» y «Qué existía antes» en palabras sencillas. El usuario del jurado ve facturación, ventas, punto de venta y Cobros CoDi, y no puede abrir el proveedor.
  - **Pide y paga con dinero real:** Fernando pagó un pedido de $0.01 desde su celular y quedó pagado; también dos cobros de $0.01 en la caja.
  - Licencia **MIT** (© Fernando Terán). Repositorio público desde el 12-dic.
  - **Video** de 2:41 en YouTube: https://youtu.be/goMNHMuEPTs.
  - Sin probar todavía: que el ticket del pedido del celular salga en papel, y «Pagar ahora» del portal.

## En qué voy
- Todo el alcance está hecho y probado, incluido un pago real de $0.01.

## Qué falta (en orden)
1. [x] Docker con Odoo 19 Community y Postgres en localhost:8069, con datos de Calzado Terán.
2. [x] Motor en Python puro + proveedor de pago "CoDi" (llave y secreto cifrados).
3. [x] Factura y pedido: botón "Cobrar con CoDi", webhook firmado, pago y conciliación automáticos; vencidos, duplicados y montos distintos.
4. [x] Punto de venta: método CoDi con QR en pantalla, validación automática, aviso verde y sonido.
5. [x] "Enviar cobro al celular" (push) y "Enviar por WhatsApp" (link wa.me).
6. [x] QR en el PDF y en el correo de la factura; vista de todos los cobros CoDi.
7. [x] Túnel de Cloudflare con HTTPS en el subdominio.

## Decisiones que conviene que sepas
- **Monto distinto:** en el plan dije que "no se concilia". Al construirlo me pareció mejor registrar el dinero que sí llegó:
  - Si pagan de menos, la factura queda pagada en parte.
  - Si pagan de más, queda pagada y lo extra queda como saldo a favor del cliente.
  - En los dos casos se crea una actividad para que lo revises. Así lo que dice Odoo cuadra con lo que llegó al banco. Si prefieres que no se concilie nada, se cambia fácil.
- **Lo único que no puedo probar sin ti:** un pago real de $0.01 desde una app bancaria con CoDi. Todo lo demás está probado con webhooks simulados y firmados igual que los de pey. En ese primer pago real hay que revisar en los "Webhook Logs" del portal de pey que el monto del aviso coincide con el de la transacción.

## Qué necesito de Fernando
1. [x] **Crear el webhook en el portal de pey** (portal.pey.mx → Desarrolladores → engrane de tu llave → Webhook):
   - URL: `https://cobro.calzadoteran.com.mx/cobro-directo/webhook`
   - Al crearlo, pey muestra el secreto (empieza con `whsec_`) **una sola vez**: cópialo.
2. [x] **Pegar en el `.env`** (`C:\Users\ferti\Mis_Archivos\01_Proyectos\cobro-directo-odoo\.env`):
   - `PEY_API_KEY=` → tu llave de la API.
   - `PEY_WEBHOOK_SECRET=` → el secreto `whsec_…` del paso 1.
   - Avísame y yo cargo las dos al proveedor (cifradas), pruebo la conexión creando un QR de $0.01 que vence en 6 minutos y lo paso a producción con tope de $0.01.
3. [x] **Pago real de $0.01** desde una app bancaria con CoDi, cuando la tengas: la factura «Prueba de cobro ($0.01)» o la caja del punto de venta.
4. [x] Usuario para los jueces: `jurado@cobrodirecto.demo`.
   - Desde el 9-dic existe el usuario **`demo`** (lo pidió Fernando para enseñarlo desde otro aparato). Puede usar las cajas, las facturas y los pedidos, y cobrar con CoDi. No puede cambiar ajustes ni ver la llave de pey. La contraseña es corta y la sabe Fernando.
   - Archivado el 12-dic (la página está en internet); se puede reactivar en Ajustes → Usuarios.

Para entrar a Odoo: https://cobro.calzadoteran.com.mx (o http://localhost:8069 en esta PC), usuario `admin`. La contraseña está en el `.env`, renglón `ODOO_ADMIN_PASSWORD`.

## Diferencias entre el skill de pey y la documentación oficial (manda la oficial)
- Las listas de transacciones vienen en `items` (no `transactions`).
- El concepto del QR admite máximo 40 caracteres.
- pey sí puede responder 429 (`CALL_LIMIT_REACHED`); las consultas se reintentan con espera.
- El portal ahora es portal.pey.mx.
