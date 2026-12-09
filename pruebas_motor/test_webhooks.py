"""Firma de webhooks (Standard Webhooks). Se comprueba también contra la librería oficial."""
import base64
import json
import time
from datetime import datetime, timezone

import pytest

from cobro_motor import (
    ErrorValidacion,
    EventoOtro,
    EventoPago,
    FirmaInvalida,
    firmar_webhook,
    interpretar_evento,
    verificar_webhook,
)
from cobro_motor.webhooks import calcular_firma

# Ejemplo de la documentación de pey (codi.qr.payment_received), tal cual
PAYLOAD_PEY = (
    '{"amount": 150,"apiKeyId": "01M3QMMR6X9CBVDY1SF3G8QWNW","bankAccountId": '
    '"01JBAVWE4NS5TGXHWGMX3KH23Q","codiQrId": "35a13c183a","concept": "(dev) Order 345",'
    '"datePaid": 1790724818,"metadata": {"clabe": "000000000000000000","bankCode": 40012,'
    '"accountType": 40,"description": "(dev) Order 345","trackingKey": "0192191042",'
    '"externalMetadata": {"orderId": "12345","customerEmail": "customer@example.com"}},'
    '"numRef": "34567","transactionId": "01M3QR8H0RH0XBCKYYD242YXNV","type": "codi.qr.payment_received"}'
).encode()


def test_firma_valida(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    payload = verificar_webhook(secreto, encabezados, PAYLOAD_PEY)
    assert payload["transactionId"] == "01M3QR8H0RH0XBCKYYD242YXNV"


def test_firma_valida_sin_prefijo_whsec(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    assert verificar_webhook(secreto.removeprefix("whsec_"), encabezados, PAYLOAD_PEY)


def test_firma_invalida_otro_secreto(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    otro = "whsec_" + base64.b64encode(b"otro-secreto-de-24-bytes!").decode()
    with pytest.raises(FirmaInvalida):
        verificar_webhook(otro, encabezados, PAYLOAD_PEY)


def test_firma_invalida_cuerpo_alterado(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    alterado = PAYLOAD_PEY.replace(b'"amount": 150', b'"amount": 1')
    with pytest.raises(FirmaInvalida):
        verificar_webhook(secreto, encabezados, alterado)


def test_firma_invalida_json_reformateado(secreto):
    """Se verifica sobre los bytes crudos: el mismo JSON con otros espacios ya no vale."""
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    reformateado = json.dumps(json.loads(PAYLOAD_PEY)).encode()
    with pytest.raises(FirmaInvalida):
        verificar_webhook(secreto, encabezados, reformateado)


def test_firma_invalida_id_cambiado(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    encabezados["webhook-id"] = "msg_otro"
    with pytest.raises(FirmaInvalida):
        verificar_webhook(secreto, encabezados, PAYLOAD_PEY)


@pytest.mark.parametrize("desfase", [-301, 301, -3600])
def test_marca_de_tiempo_fuera_de_tolerancia(secreto, desfase):
    ahora = int(time.time())
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY, timestamp=ahora + desfase)
    with pytest.raises(FirmaInvalida, match="tolerancia"):
        verificar_webhook(secreto, encabezados, PAYLOAD_PEY, ahora=ahora)


def test_marca_de_tiempo_dentro_de_tolerancia(secreto):
    ahora = int(time.time())
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY, timestamp=ahora - 299)
    assert verificar_webhook(secreto, encabezados, PAYLOAD_PEY, ahora=ahora)


@pytest.mark.parametrize("falta", ["webhook-id", "webhook-timestamp", "webhook-signature"])
def test_faltan_encabezados(secreto, falta):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    del encabezados[falta]
    with pytest.raises(FirmaInvalida, match="Faltan"):
        verificar_webhook(secreto, encabezados, PAYLOAD_PEY)


def test_varias_firmas_en_el_encabezado(secreto):
    """Al rotar el secreto, pey puede mandar varias firmas separadas por espacio."""
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    buena = encabezados["webhook-signature"]
    encabezados["webhook-signature"] = f"v1,firmaVieja/invalida= v2,otraVersion= {buena}"
    assert verificar_webhook(secreto, encabezados, PAYLOAD_PEY)


def test_solo_se_acepta_la_version_v1(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    encabezados["webhook-signature"] = encabezados["webhook-signature"].replace("v1,", "v2,")
    with pytest.raises(FirmaInvalida):
        verificar_webhook(secreto, encabezados, PAYLOAD_PEY)


def test_encabezados_sin_importar_mayusculas(secreto):
    encabezados = {k.title(): v for k, v in firmar_webhook(secreto, PAYLOAD_PEY).items()}
    assert verificar_webhook(secreto, encabezados, PAYLOAD_PEY)


def test_secreto_mal_formado():
    with pytest.raises(ErrorValidacion):
        verificar_webhook("whsec_esto no es base64!!", {"webhook-id": "a", "webhook-timestamp": str(int(time.time())),
                                                         "webhook-signature": "v1,x"}, PAYLOAD_PEY)


def test_cuerpo_que_no_es_json(secreto):
    cuerpo = b"esto no es json"
    with pytest.raises(ErrorValidacion):
        verificar_webhook(secreto, firmar_webhook(secreto, cuerpo), cuerpo)


def test_interpretar_pago_qr_del_ejemplo_de_pey():
    evento = interpretar_evento("msg_1", json.loads(PAYLOAD_PEY))
    assert isinstance(evento, EventoPago)
    assert evento.es_qr and not evento.es_push
    assert evento.monto_centavos == 15000
    assert evento.idc == "35a13c183a"
    assert evento.num_ref == "34567"
    assert evento.clave_rastreo == "0192191042"
    assert evento.metadata_externa == {"orderId": "12345", "customerEmail": "customer@example.com"}
    assert evento.pagado_en == datetime.fromtimestamp(1790724818, tz=timezone.utc)


def test_interpretar_pago_push_y_otros_eventos():
    push = interpretar_evento("msg_2", {"type": "codi.pn.payment_received", "amount": 0.01,
                                        "transactionId": "01ABC", "metadata": {}})
    assert push.es_push and push.monto_centavos == 1 and push.idc == ""
    otro = interpretar_evento("msg_3", {"type": "bank.account.updated", "bankAccountId": "x"})
    assert isinstance(otro, EventoOtro)


def test_pago_sin_transaccion_es_invalido():
    with pytest.raises(ErrorValidacion):
        interpretar_evento("msg_4", {"type": "codi.qr.payment_received", "amount": 10})


# ------------------------------------------------ Contra la librería oficial
standardwebhooks = pytest.importorskip("standardwebhooks.webhooks")


def test_lo_firmado_por_la_libreria_oficial_lo_acepta_el_motor(secreto):
    oficial = standardwebhooks.Webhook(secreto)
    ahora = datetime.now(tz=timezone.utc)
    firma = oficial.sign("msg_oficial", ahora, PAYLOAD_PEY.decode())
    encabezados = {"webhook-id": "msg_oficial", "webhook-timestamp": str(int(ahora.timestamp())),
                   "webhook-signature": firma}
    assert verificar_webhook(secreto, encabezados, PAYLOAD_PEY)["type"] == "codi.qr.payment_received"


def test_lo_firmado_por_el_motor_lo_acepta_la_libreria_oficial(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    oficial = standardwebhooks.Webhook(secreto)
    assert oficial.verify(PAYLOAD_PEY.decode(), encabezados)["transactionId"]


def test_la_libreria_oficial_rechaza_lo_que_el_motor_rechaza(secreto):
    encabezados = firmar_webhook(secreto, PAYLOAD_PEY)
    alterado = PAYLOAD_PEY.replace(b"150", b"151")
    with pytest.raises(standardwebhooks.WebhookVerificationError):
        standardwebhooks.Webhook(secreto).verify(alterado.decode(), encabezados)
    with pytest.raises(FirmaInvalida):
        verificar_webhook(secreto, encabezados, alterado)


def test_misma_firma_que_la_libreria_oficial(secreto):
    ahora = datetime.now(tz=timezone.utc)
    oficial = standardwebhooks.Webhook(secreto).sign("msg_x", ahora, PAYLOAD_PEY.decode())
    assert calcular_firma(secreto, "msg_x", int(ahora.timestamp()), PAYLOAD_PEY) == oficial
