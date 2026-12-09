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

## En qué voy
- Paso 3: botón "Cobrar con CoDi" en factura y pedido, webhook y conciliación automática.

## Qué falta (en orden)
1. [x] Docker con Odoo 19 Community y Postgres en localhost:8069, con datos de Calzado Terán.
2. [x] Motor en Python puro + proveedor de pago "CoDi" (llave y secreto cifrados).
3. [ ] Factura y pedido: botón "Cobrar con CoDi", webhook firmado, pago y conciliación automáticos; vencidos, duplicados y montos distintos.
4. [ ] Punto de venta: método CoDi con QR en pantalla, validación automática, aviso verde y sonido.
5. [ ] "Enviar cobro al celular" (push) y "Enviar por WhatsApp" (link wa.me).
6. [ ] QR en el PDF y en el correo de la factura; vista de todos los cobros CoDi.
7. [ ] Túnel de Cloudflare con HTTPS en el subdominio.

## Qué necesito de Fernando
- [ ] Pegar la llave de pey en el `.env`, en el renglón `PEY_API_KEY=`. Con eso pruebo que la conexión real funciona creando un QR de $0.01 que vence en 6 minutos. Crear el QR no cobra nada.
- Más adelante: crear el webhook en el portal de pey y pegar su secreto, y hacer un pago de prueba de $0.01 desde el celular.

## Diferencias entre el skill de pey y la documentación oficial (manda la oficial)
- Las listas de transacciones vienen en `items` (no `transactions`).
- El concepto del QR admite máximo 40 caracteres.
- pey sí puede responder 429 (`CALL_LIMIT_REACHED`); las consultas se reintentan con espera.
- El portal ahora es portal.pey.mx.
