# Prompt para el chat del video

Copia todo lo que está dentro del bloque y pégalo en el otro chat.

```text
Vamos a rehacer el video del proyecto "Cobro Directo para Odoo" para el Hackatón México 2026 (pey + AI Builders México). Cambió bastante el proyecto; el video anterior queda solo como primera versión de la entrega y lo vamos a reemplazar por este.

REGLAS QUE NO SE PUEDEN ROMPER
- Máximo 3:00 minutos (meta: 2:50). Es regla del hackatón.
- Tiene que verse un cobro CoDi completo: se genera el cobro → el cliente paga desde su banco → el sistema reacciona solo.
- Todos los pagos reales son de $0.01 (la demo está en producción con tope de $0.01). Solo se usan los productos de prueba de $0.01.
- No mostrar: la llave de pey, el archivo .env, CLABEs, ni teléfonos de otras personas. Mi número, tapado o borroso.
- Español. No hace falta calidad profesional; hace falta que se entienda y que funcione.
- Se sube a YouTube como "no listado" y la liga va en la entrega del Portal pey.build (se puede editar hasta el 15 de diciembre, 23:59).

LA IDEA CENTRAL
"Cobra con CoDi en tu punto de venta, sin comisión, y olvídate de conciliar."
Los negocios cobran con su punto de venta: con terminal pagan comisión y con transferencia alguien revisa el banco y captura el pago a mano. Cobro Directo mete CoDi (vía la API de pey) en el punto de venta: el cliente paga desde la app de su banco, el dinero llega directo al negocio y el sistema confirma el pago solo (webhook firmado de pey). Lo hice sobre Odoo porque es de código abierto, pero el motor que habla con pey está separado y se puede llevar a cualquier punto de venta.

LO NUEVO QUE TIENE QUE SALIR
1. Pide y paga desde el celular (lo más original): un QR pegado en el mostrador abre el menú en el celular del cliente; pide, paga con CoDi y el pedido llega pagado a la caja con su número para recoger. La caja abierta manda a imprimir el ticket del pedido.
2. Tres giros de ejemplo, cada uno con fotos y portada:
   - Panadería La Vecina: "se acaba la fila; el cliente pide mientras escoge y solo pasa a recoger".
   - Barra Umi · Sushi: "los pedidos entran solos y pagados; una sola persona puede cocinar y entregar sin manejar dinero".
   - Cine Luna: "pides desde tu butaca, sin kioscos ni pantallas; solo se imprime el boleto". Tiene un "Boleto de prueba · Sala 1 · Función 19:30 ($0.01)" que sale impreso.
3. Recordar el número: si el cliente lo pide, la siguiente vez el cobro le llega solo a la app de su banco.
4. Cobro al celular con botón "Reenviar" si no le llegó.
5. QR grande y nítido en el ticket impreso (para cuando no hay pantalla para el cliente).
6. Descuento por pagar con CoDi (opcional): el negocio no paga comisión y puede compartir el ahorro; al elegir CoDi en la caja se aplica solo (3% en "Mostrador Terán"). Con $0.01 no se nota, así que solo se menciona o se enseña la línea del descuento con un producto normal y se corta antes de cobrar.

GUION (8 escenas, ~2:55)
1. 0:00–0:20 · Reparadora (sucursal real). Yo en el mostrador.
   Voz: "Tengo una reparadora de calzado. Cobro con mi punto de venta: con tarjeta pago comisión, y si me pagan por transferencia tengo que revisar el banco y capturarlo a mano. Así cobran casi todos los negocios."
2. 0:20–0:35 · Título "Cobro Directo para Odoo".
   Voz: "Hice Cobro Directo: CoDi dentro del punto de venta, con la API de pey. Sin comisión, y el sistema confirma el pago solo. Lo hice sobre Odoo porque es de código abierto, pero se puede llevar a cualquier punto de venta."
3. 0:35–1:05 · Compu. Caja de la Panadería → "Pan de prueba ($0.01)" → Pago → CoDi → el QR aparece en la pantalla del cliente (tableta o segundo monitor) → pago con el celular → verde, campanita, venta validada sola.
   Voz: "El cliente ve el QR en su pantalla, paga desde su banco… y en segundos la venta se valida sola. Nadie revisó el banco."
4. 1:05–1:20 · Compu + celular. Otra venta: "Enviar" al celular → llega la notificación del banco → la acepto. Si da tiempo: "Imprimir QR" y escaneo el ticket.
   Voz: "¿No hay pantalla para el cliente? Se lo mando a su celular, o le imprimo el QR en el ticket."
5. 1:20–2:05 · Celular (grabación de pantalla). Escaneo el QR de mostrador del Cine Luna → portada "Pide desde tu butaca" → menú con fotos → "Boleto de prueba · Sala 1" → Pagar → CoDi → "¿Estás pagando desde este mismo celular?" → acepto en el banco → la página se pone verde con mi número → "Estamos preparando su orden". Corte al mostrador: sale el boleto impreso y la caja muestra el pedido pagado. Un segundo cada uno: portadas de la Panadería y del Sushi.
   Voz: "Y lo nuevo: Pide y paga. Un QR en el mostrador; el cliente pide desde su butaca, paga con CoDi y el pedido llega pagado: sale el boleto impreso, sin kioscos ni filas. En una panadería se acaba la fila; en una barra de sushi, una sola persona cocina y entrega, sin cobrar."
6. 2:05–2:30 · Compu. Factura → PDF con el QR → "Enviar por WhatsApp" → la factura pagada y conciliada sola → tablero de cobros (pagados, pendientes, vencidos).
   Voz: "Para facturas, el QR va en el PDF y en el WhatsApp. Al pagarse, la factura se concilia sola. Y todo queda en un tablero."
7. 2:30–2:45 · README o pruebas en verde en GitHub.
   Voz: "Cada aviso de pey llega firmado y se confirma con la API antes de aplicar el pago. Tiene más de 150 pruebas, y el motor está separado de Odoo."
8. 2:45–2:55 · Yo o título final "Cobro Directo: cobra con CoDi y olvídate de conciliar."
   Voz: "Hoy en Odoo; mañana en cualquier punto de venta. Cobro Directo: cobra con CoDi y olvídate de conciliar."

SI SE PASA DE 3 MINUTOS
- Primero recorta la escena 6 (factura) a 15 s.
- La escena 5 (Pide y paga) es la que más vale: no la cortes.
- Mientras el banco procesa un pago, acelera ×2.
- Exporta en 1080p; si pesa mucho, 720p está bien.

QUÉ TENGO PARA GRABAR
- Demo: https://cobro.calzadoteran.com.mx (las cuatro cajas abiertas: Mostrador Terán, Panadería La Vecina, Cine Luna y Barra Umi · Sushi).
- QR de mostrador listos para imprimir: respaldos/qr_mostrador_panaderia.png, qr_mostrador_cine.png y qr_mostrador_sushi.png (carpeta del proyecto, fuera de git).
- Impresora de tickets en la compu: se llama "Tickets" (USB). En la sucursal: la tableta con la app Puente y la impresora de red.
- Para que el boleto se imprima: la caja del Cine Luna tiene que estar abierta y en pantalla en la compu que tiene la impresora. En un navegador normal sale la ventana de imprimir (le doy «Imprimir»). Para que salga sin ventana: abrir la caja en Edge con --kiosk-printing en un perfil aparte ("Tickets" ya es la impresora predeterminada) y probar antes reimprimiendo un ticket viejo.
- Celular con Banco Azteca (CoDi) y grabación de pantalla.
- Guion completo en el repo: docs/guion_video.md. Textos de la entrega: docs/entrega.md.

LO QUE NECESITO DE TI
1. Un plan de grabación por escenas (qué grabo en la sucursal y qué en la compu, en qué orden, con qué programa).
2. Ayuda para editar y comprimir el video a máximo 3:00, con subtítulos si da tiempo.
3. Una revisión final: que se vea el cobro completo, que no salga nada privado y que dure menos de 3:00.
```
