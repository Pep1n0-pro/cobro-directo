# Guion del video: Cobro Directo para Odoo

Duración objetivo: **unos 3 minutos** (confirmar con los organizadores si hay límite).
Idea central: **"Cobra con CoDi en Odoo y olvídate de conciliar"**, contado desde un negocio real (Calzado Terán).

## Antes de grabar (preparación)

1. **Datos limpios.** Claude reinicia la base de demostración y deja algunos cobros de ejemplo (pagados, pendientes y uno vencido) para que el tablero se vea lleno.
2. **Proveedor en producción con tope de $0.01.** Todo lo que se pague en cámara es real: usa el producto **«Prueba de cobro ($0.01)»** y la factura **INV/2026/00003 ($0.01)**.
3. **Dos monitores.**
   - Monitor 1: la caja de Odoo (Punto de venta → Mostrador Terán).
   - Monitor 2: la **pantalla del cliente** (en la caja: menú ☰ → Pantalla del cliente → arrastrar al monitor 2 → F11).
4. **Celular.** App de Banco Azteca con CoDi lista. Activa la **grabación de pantalla del iPhone** (Centro de control → botón de grabar) para mostrar el pago desde el celular.
5. **Grabación de la compu.**
   - Programa gratuito **OBS Studio**: graba los dos monitores y tu micrófono.
   - Si no quieres instalar nada: **Win + Alt + R** graba la ventana activa (Xbox Game Bar), pero solo una ventana.
6. **Edición.** **Clipchamp** (viene con Windows 11) o CapCut para pegar la grabación de la compu con la del celular, lado a lado.
7. Volumen de la compu arriba: la **campanita** de "pago recibido" debe oírse.

## Escenas

| # | Tiempo | Qué se ve | Qué haces | Qué dices (puedes decirlo con tus palabras) |
|---|---|---|---|---|
| 1 | 0:00–0:15 | Tú a cámara, o el mostrador de la reparadora | — | «Tengo una reparadora de calzado. Cuando un cliente me paga por transferencia, tengo que revisar el banco, confirmar que llegó y marcarlo a mano en el sistema. Y si no hay transferencia, es efectivo o terminal con comisión.» |
| 2 | 0:15–0:30 | Logo o título: *Cobro Directo para Odoo* | — | «Hice Cobro Directo: un módulo para Odoo que cobra con CoDi de Banxico usando la API de pey. El pago llega en segundos, sin tarjeta, sin comisión, y Odoo lo confirma solo.» |
| 3 | 0:30–1:15 | Caja (monitor 1) + pantalla del cliente (monitor 2) + tu celular | Vendes «Prueba de cobro ($0.01)» → Pago → **CoDi**. El QR aparece **en la pantalla del cliente**. Lo escaneas con Banco Azteca y pagas. | «El cliente ve el QR en su pantalla, lo escanea con la app de su banco… y listo: la caja se pone verde, suena, y la venta se valida sola. Esto es dinero real: un centavo.» |
| 4 | 1:15–1:30 | Ventana del cobro en la caja | En otra venta: CoDi → escribe tu celular en «Envíalo a su celular» → Enviar. Muestra la notificación en tu celular y acéptala. | «¿El cliente no puede escanear? Se lo mando a su celular y lo acepta en su banco. Y si no hay pantalla, hasta se puede imprimir el QR en el ticket.» |
| 5 | 1:30–2:00 | Factura en Odoo → PDF → WhatsApp → página de pago en el celular | Abre una factura, muestra el **PDF con el QR**, luego «Enviar por WhatsApp» y la página de pago en el celular. | «Para facturas, el QR va impreso en el PDF y en el correo. O se lo mando por WhatsApp con una liga: el cliente paga desde su celular y la factura queda pagada y **conciliada sola**, con la clave de rastreo de Banxico.» |
| 6 | 2:00–2:25 | Tablero de cobros CoDi | Muestra el tablero: Pagado / Pendiente / Vencido. | «Todo queda en un tablero: pagados, pendientes y vencidos. Y lo difícil ya está resuelto: si pagan de más o de menos, si el QR se paga dos veces o si el aviso del banco nunca llega, Odoo lo detecta y te avisa.» |
| 7 | 2:25–2:45 | GitHub: README y las pruebas en verde | — | «Cada aviso de pey llega firmado y se verifica. Tiene más de 140 pruebas automáticas, y el motor está separado de Odoo para llevarlo a otros sistemas.» |
| 8 | 2:45–3:00 | Tú a cámara o título final | — | «Hoy Odoo; mañana CONTPAQi, Aspel o cualquier sistema mexicano. **Cobro Directo: cobra con CoDi y olvídate de conciliar.**» |

## Tips

- **Ensaya una vez sin grabar.** El QR de la caja dura 8 minutos y en producción cada pago es real ($0.01).
- **Graba por escenas** y luego las pegas; no tiene que salir todo de un jalón.
- **No muestres la llave ni el `.env` en pantalla.** Cuidado con el formulario del proveedor: solo muestra los últimos 4 caracteres, pero mejor no abrirlo.
- Si una escena falla, se repite solo esa.
