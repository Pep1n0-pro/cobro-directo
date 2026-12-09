# Progreso

Cierre del hackatón: **15 de diciembre de 2026, 23:59 (hora CDMX)**.

## Qué funciona
- **Paso 1 (8-dic):** Odoo 19 Community + PostgreSQL 16 en Docker, en http://localhost:8069 (solo desde esta PC).
  - Base `cobro` en español de México, plan contable mexicano y pesos.
  - Datos de Calzado Terán: 8 servicios, 4 productos (uno de $0.01 para pruebas reales), 6 clientes sin teléfono, 5 facturas (pendiente, vencida, $0.01, pagada y borrador), 1 pedido, 1 cotización y el punto de venta "Mostrador Terán".
  - 5 pruebas automáticas que pasan. Comprobé que una prueba que falla sí hace fallar todo.

## En qué voy
- Paso 2: motor en Python puro y proveedor de pago "CoDi".

## Qué falta (en orden)
1. [x] Docker con Odoo 19 Community y Postgres en localhost:8069, con datos de Calzado Terán.
2. [ ] Motor en Python puro + proveedor de pago "CoDi" (llave y secreto cifrados).
3. [ ] Factura y pedido: botón "Cobrar con CoDi", webhook firmado, pago y conciliación automáticos; vencidos, duplicados y montos distintos.
4. [ ] Punto de venta: método CoDi con QR en pantalla, validación automática, aviso verde y sonido.
5. [ ] "Enviar cobro al celular" (push) y "Enviar por WhatsApp" (link wa.me).
6. [ ] QR en el PDF y en el correo de la factura; vista de todos los cobros CoDi.
7. [ ] Túnel de Cloudflare con HTTPS en el subdominio.

## Qué necesito de Fernando
- Nada por ahora.
- Más adelante: pegar la llave de pey en `.env`, crear el webhook en el portal de pey y pegar su secreto, hacer un pago de prueba de $0.01 desde el celular.
