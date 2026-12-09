# cobro_motor: motor de cobros CoDi con pey (Python puro)

Es el corazón de Cobro Directo. **No depende de Odoo**: solo usa la biblioteca estándar de Python 3.10+. La imagen del QR usa `qrcode`, que es opcional. Se puede reusar en cualquier sistema (por ejemplo, otro ERP).

| Pieza | Qué hace |
|---|---|
| `ClientePey` | Crea QR (`/codi/qr`) y cobros al celular (`/codi/pn`), y consulta transacciones. |
| `verificar_webhook` / `firmar_webhook` | Firma Standard Webhooks (HMAC-SHA256 sobre el cuerpo crudo, tolerancia de 5 min). |
| `ProcesadorWebhook` | Hace todo el proceso: firma → evento repetido → confirmación con la API → tu función → respuesta HTTP. |
| `AlmacenEventos` | Lo que tu sistema implementa para no procesar dos veces el mismo aviso (`AlmacenEnMemoria` de ejemplo). |
| `ClienteSimulado` | Imita a pey sin internet ni dinero, para pruebas. |
| `qr.qr_png` | Dibuja el QR (corrección M, borde 4, negro sobre blanco), como recomienda pey. |

## Reglas que aplica

- **Montos en centavos enteros** por dentro. Se convierten a pesos solo al llamar a la API.
- **Los POST nunca se reintentan**, porque pey no tiene idempotency key. Si se agota el tiempo después de enviar, lanza `ResultadoIncierto` para que concilies, en vez de cobrar dos veces.
- Los **GET sí se reintentan** (hasta 3 veces) ante 429, 5xx o fallas de red.
- Un QR ligado a una orden **siempre vence** (mínimo 6 minutos). Con expiración 0 aceptaría pagos ilimitados.
- El concepto se recorta a 40 caracteres y la referencia numérica tiene de 1 a 7 dígitos (spec de pey 2026-10-20).
- El **webhook es la señal y la API es la fuente de verdad**: en producción el pago se confirma con `GET /transaction/{id}` antes de aplicarse.
- Un aviso repetido (mismo `webhook-id`) o un pago ya aplicado (mismo `transactionId`) **no se aplica dos veces**.
- La llave nunca aparece en la bitácora ni en `repr()`. El `requestId` de pey sí se guarda, porque es lo que pide soporte.

## Ejemplo

```python
from cobro_motor import ClientePey, ProcesadorWebhook, AlmacenEnMemoria

cliente = ClientePey(llave_api)
qr = cliente.crear_qr(43000, concepto="Nota 1234", expiracion=900,
                      num_ref="1234", metadata={"nota": "1234"})
# Muestra qr.qr_string como código QR

def aplicar_pago(evento, transaccion):
    # evento.monto_centavos, evento.idc, evento.metadata_externa["nota"], ...
    ...

procesador = ProcesadorWebhook(secreto_webhook, AlmacenEnMemoria(), aplicar_pago, cliente=cliente)
resultado = procesador.procesar(encabezados_http, cuerpo_crudo_bytes)
# Responde a pey con resultado.codigo_http
```

## Pruebas

```bash
pip install pytest standardwebhooks
pytest          # desde la raíz del repositorio
```

Las firmas se comprueban en los dos sentidos contra la librería oficial `standardwebhooks`.
