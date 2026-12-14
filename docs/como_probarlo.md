# Cómo probarlo

- **Demo:** https://cobro.calzadoteran.com.mx
- **Usuario:** `jurado@cobrodirecto.demo` (la contraseña viene en las instrucciones de la entrega).
- **Video (2:36):** https://youtu.be/peHCri9ReOg
- **Menús de «Pide y paga»** (se abren en el celular, sin iniciar sesión):
  - Cine Luna: https://cobro.calzadoteran.com.mx/pos-self/4?access_token=2fdbbdf6285b4b7a
  - Panadería La Vecina: https://cobro.calzadoteran.com.mx/pos-self/2?access_token=388792c0b2cd4cec
  - Barra Umi · Sushi: https://cobro.calzadoteran.com.mx/pos-self/5?access_token=f41bacb9d02b4254

**Antes de empezar.** La demo está en producción y cobra dinero real, con un tope de **$0.01 por cobro**: usa siempre los productos de $0.01. Lo que se pague va a la cuenta de prueba de pey y no se devuelve. Para pagar hace falta la app de un banco con CoDi; sin ella se puede recorrer todo hasta el QR, y el video muestra el pago.

## Guía dentro de la demo

Al entrar, la demo abre la **Guía de la demo** (las primeras 2 veces en cada navegador; después, con el botón **Guía** de la barra de arriba). Eliges qué quieres probar y te señala en pantalla dónde tocar, paso a paso. Solo señala: no toca ni paga nada.

![Guía de la demo: cuatro recorridos](img/guia/1-guia.jpg)

_Las capturas de esta guía son de una copia de prueba de la demo: por eso dicen «modo de prueba» y el QR sale borroso._

## 1. Pide y paga desde el celular (sin iniciar sesión)

1. Abre en tu celular el menú del Cine Luna (o de la Panadería, o de la Barra Umi).
2. Toca «Ordenar ahora» y agrega **«Palomitas de prueba ($0.01)»** o **«Boleto de prueba · Sala 1 · Función 19:30 ($0.01)»** (en la panadería, «Pan de prueba ($0.01)»; en el sushi, «Pieza de prueba ($0.01)»). Toca «Pagar» dos veces.
3. En la pantalla de pago elige **CoDi** y toca «Pagar». Se abre la página de Cobro Directo con el QR y tu número para recoger.
4. Si estás en el mismo celular, escribe tu número en «¿Estás pagando desde este mismo celular?»: te llega la solicitud de cobro a la app de tu banco. Si tienes otro dispositivo, escanea el QR con tu banco.
5. Al pagar, la página se pone verde sola y te lleva a «Estamos preparando su orden» con tu número. En Odoo, el pedido aparece pagado en la caja; si la caja está abierta en un aparato con impresora, manda a imprimir el ticket (o el boleto).
6. Si marcaste «Recordar mi número», el siguiente pedido te manda el cobro solo.
7. Si pides algo de más de $0.01, la página avisa que el negocio está en pruebas y no cobra nada.

## 2. Caja del punto de venta

1. Entra a la demo con el usuario del jurado. Ve a Punto de venta → «Panadería La Vecina» → abrir la caja (o «Seguir vendiendo», si alguien ya la abrió).
2. Si la orden ya trae productos (de otra persona), toca ⊕ para empezar una nueva. Agrega una sola vez «Pan de prueba ($0.01)» → Pago → **CoDi**. Aparece el QR con monto y contador.

![Paso 1: abrir la caja de la Panadería](img/guia/2-caja-abrir.jpg)

![Paso 2: Pan de prueba de $0.01](img/guia/3-caja-producto.jpg)

![Paso 3: elegir CoDi](img/guia/4-caja-codi.jpg)

![Paso 4: el cobro con su QR](img/guia/5-caja-cobro.jpg)

3. Para verlo como cliente: menú ☰ → «Pantalla del cliente» y abre esa liga en otra ventana o tableta; el QR aparece ahí.
4. Sin pantalla para el cliente: «Enviar» manda el cobro a un celular (y «Reenviar» lo manda otra vez), o «Imprimir QR» saca un ticket con el QR.
5. Al pagar: aviso verde, campanita y la venta se valida sola.

## 3. Factura

1. Facturación → Clientes → Facturas → Nuevo. Agrega el producto «Prueba de cobro ($0.01)» y publica.
2. Botón **«Cobrar con CoDi»**: QR en pantalla. También están «Enviar al celular» y «Enviar por WhatsApp» (liga de pago pública).

![Cobrar con CoDi en la factura](img/guia/6-factura-boton.jpg)

![El QR de la factura](img/guia/7-factura-qr.jpg)

3. «Imprimir» muestra el PDF con el recuadro «Paga con CoDi».
4. Al pagar, la factura queda pagada y conciliada sola, sin capturar nada.

## 4. Tablero

Facturación → Clientes → Cobros CoDi (o Ventas → Órdenes → Cobros CoDi): cobros pagados, pendientes y vencidos, con totales.

![Tablero de cobros CoDi](img/guia/8-tablero.jpg)

## Seguridad que se puede comprobar

- Un aviso sin firma a `https://cobro.calzadoteran.com.mx/cobro-directo/webhook` responde 401.
- El usuario del jurado no ve la llave de pey ni puede cambiar el tope.
