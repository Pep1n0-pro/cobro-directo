# Progreso

Cierre del hackatón: **15 de diciembre de 2026, 23:59 (hora CDMX)**.

## Qué funciona
- (nada todavía)

## En qué voy
- Paso 1: Docker con Odoo 19 + Postgres y datos de demostración de Calzado Terán.

## Qué falta (en orden)
1. [ ] Docker con Odoo 19 Community y Postgres en localhost:8069, con datos de Calzado Terán.
2. [ ] Motor en Python puro + proveedor de pago "CoDi" (llave y secreto cifrados).
3. [ ] Factura y pedido: botón "Cobrar con CoDi", webhook firmado, pago y conciliación automáticos; vencidos, duplicados y montos distintos.
4. [ ] Punto de venta: método CoDi con QR en pantalla, validación automática, aviso verde y sonido.
5. [ ] "Enviar cobro al celular" (push) y "Enviar por WhatsApp" (link wa.me).
6. [ ] QR en el PDF y en el correo de la factura; vista de todos los cobros CoDi.
7. [ ] Túnel de Cloudflare con HTTPS en el subdominio.

## Qué necesito de Fernando
- Nada por ahora.
- Más adelante: pegar la llave de pey en `.env`, crear el webhook en el portal de pey y pegar su secreto, hacer un pago de prueba de $0.01 desde el celular.
