"""Cliente de pey con la red simulada (pey no tiene sandbox)."""
import pytest

from cobro_motor import ClientePey, ErrorConexion, ErrorPey, ErrorValidacion, ResultadoIncierto

LLAVE = "llave-de-prueba-que-no-es-real"


def _cliente(transporte, sin_espera):
    return ClientePey(LLAVE, transporte=transporte, espera=sin_espera)


def test_crear_qr_envia_lo_que_pide_la_spec(transporte, sin_espera):
    transporte.agregar(201, {"id": "35a13c183a", "qrString": '{"TYP":1}', "qrImage": None})
    qr = _cliente(transporte, sin_espera).crear_qr(
        1, concepto="Factura INV/2026/00003", expiracion=900, num_ref="3", metadata={"factura": "3"})
    assert qr.idc == "35a13c183a" and qr.qr_string == '{"TYP":1}'
    llamada = transporte.llamadas[0]
    assert llamada["metodo"] == "POST"
    assert llamada["url"] == "https://api.pey.mx/codi/qr"
    assert llamada["encabezados"]["Authorization"] == f"Bearer {LLAVE}"
    assert llamada["cuerpo"] == {
        "amount": 0.01, "concept": "Factura INV/2026/00003", "expiration": 900,
        "numRef": "3", "generateImage": False, "metadata": {"factura": "3"},
    }


def test_crear_qr_con_cuenta_bancaria(transporte, sin_espera):
    transporte.agregar(201, {"id": "x", "qrString": "y"})
    _cliente(transporte, sin_espera).crear_qr(28050, cuenta_bancaria_id="01JBAVWE4NS5TGXHWGMX3KH23Q")
    assert transporte.llamadas[0]["cuerpo"]["bankAccountId"] == "01JBAVWE4NS5TGXHWGMX3KH23Q"
    assert transporte.llamadas[0]["cuerpo"]["amount"] == 280.5


@pytest.mark.parametrize("expiracion", [0, 1, 359])
def test_qr_no_acepta_expiracion_menor_a_6_minutos_ni_sin_vencimiento(transporte, sin_espera, expiracion):
    with pytest.raises(ErrorValidacion):
        _cliente(transporte, sin_espera).crear_qr(100, expiracion=expiracion)
    assert transporte.llamadas == []


@pytest.mark.parametrize("monto", [0, -5])
def test_qr_no_acepta_monto_cero_ni_negativo(transporte, sin_espera, monto):
    with pytest.raises(ErrorValidacion):
        _cliente(transporte, sin_espera).crear_qr(monto)


def test_concepto_largo_se_recorta_a_40(transporte, sin_espera):
    transporte.agregar(201, {"id": "x", "qrString": "y"})
    _cliente(transporte, sin_espera).crear_qr(100, concepto="Reparación de " + "calzado " * 10)
    assert len(transporte.llamadas[0]["cuerpo"]["concept"]) == 40


@pytest.mark.parametrize("num_ref", ["abc", "12345678", "", "1.5"])
def test_referencia_numerica_invalida(transporte, sin_espera, num_ref):
    with pytest.raises(ErrorValidacion):
        _cliente(transporte, sin_espera).crear_qr(100, num_ref=num_ref)


def test_crear_push(transporte, sin_espera):
    transporte.agregar(200, {"transactionId": "01M3QR5E7XHXMNZDEPFH3JAWS0", "codiId": "1" * 20})
    push = _cliente(transporte, sin_espera).crear_push(1, "+52 55 1234-5678", concepto="Factura 3")
    assert push.transaction_id == "01M3QR5E7XHXMNZDEPFH3JAWS0"
    cuerpo = transporte.llamadas[0]["cuerpo"]
    assert transporte.llamadas[0]["url"].endswith("/codi/pn")
    assert cuerpo["phoneNumber"] == "5512345678" and cuerpo["expiration"] == 360 and cuerpo["amount"] == 0.01


@pytest.mark.parametrize("telefono", ["55 1234 567", "abc", "", "+1 555 123 4567"])
def test_push_con_celular_invalido_no_llama_a_pey(transporte, sin_espera, telefono):
    with pytest.raises(ErrorValidacion):
        _cliente(transporte, sin_espera).crear_push(100, telefono)
    assert transporte.llamadas == []


def test_push_no_pasa_de_un_millon(transporte, sin_espera):
    with pytest.raises(ErrorValidacion):
        _cliente(transporte, sin_espera).crear_push(100_000_001, "5512345678")


def test_error_de_pey_trae_tipo_y_folio(transporte, sin_espera):
    transporte.agregar(400, {"error": {"message": "account not active", "type": "INVALID_STATE",
                                       "requestId": "req-123"}})
    with pytest.raises(ErrorPey) as error:
        _cliente(transporte, sin_espera).crear_qr(100)
    assert error.value.tipo == "INVALID_STATE"
    assert error.value.request_id == "req-123"
    assert "no está activa" in str(error.value) and "req-123" in str(error.value)


def test_post_nunca_se_reintenta(transporte, sin_espera):
    """Sin idempotency key: reintentar un POST podría cobrar dos veces."""
    transporte.agregar(503, {"error": {"type": "SERVICE_UNAVAILABLE", "requestId": "r1"}})
    with pytest.raises(ErrorPey):
        _cliente(transporte, sin_espera).crear_push(100, "5512345678")
    assert len(transporte.llamadas) == 1


def test_post_sin_respuesta_es_resultado_incierto(transporte, sin_espera):
    transporte.respuestas.append(ResultadoIncierto("tiempo agotado"))
    with pytest.raises(ResultadoIncierto):
        _cliente(transporte, sin_espera).crear_push(100, "5512345678")
    assert len(transporte.llamadas) == 1


def test_get_se_reintenta_ante_429_y_5xx(transporte, sin_espera):
    transporte.agregar(429, {"error": {"type": "CALL_LIMIT_REACHED"}})
    transporte.agregar(503, {"error": {"type": "SERVICE_UNAVAILABLE"}})
    transporte.agregar(200, {"id": "01TX", "status": "PAID", "amount": 0.01, "datePaid": 1790724818})
    transaccion = _cliente(transporte, sin_espera).consultar_transaccion("01TX")
    assert transaccion.pagada and transaccion.monto_centavos == 1
    assert len(transporte.llamadas) == 3
    assert sin_espera.__self__ == [0.5, 1.0]


def test_get_se_rinde_despues_de_3_intentos(transporte, sin_espera):
    for _ in range(3):
        transporte.respuestas.append(ErrorConexion("sin red"))
    with pytest.raises(ErrorConexion):
        _cliente(transporte, sin_espera).consultar_transaccion("01TX")
    assert len(transporte.llamadas) == 3


def test_get_no_se_reintenta_ante_404(transporte, sin_espera):
    transporte.agregar(404, {"error": {"type": "NOT_FOUND", "requestId": "r9"}})
    with pytest.raises(ErrorPey) as error:
        _cliente(transporte, sin_espera).consultar_transaccion("01NOEXISTE")
    assert error.value.estado_http == 404 and len(transporte.llamadas) == 1


def test_respuesta_que_no_es_json(transporte, sin_espera):
    transporte.agregar(502, b"<html>Bad gateway</html>")
    transporte.agregar(502, b"<html>Bad gateway</html>")
    transporte.agregar(502, b"<html>Bad gateway</html>")
    with pytest.raises(ErrorPey, match="HTTP 502"):
        _cliente(transporte, sin_espera).consultar_transaccion("01TX")


def test_transacciones_de_un_qr_con_paginas(transporte, sin_espera):
    transporte.agregar(200, {"items": [{"id": "01A", "status": "PAID", "amount": 0.01}], "nextToken": "pag2"})
    transporte.agregar(200, {"items": [{"id": "01B", "status": "PAID", "amount": 0.01}], "nextToken": None})
    pagos = _cliente(transporte, sin_espera).transacciones_de_qr("35a13c183a")
    assert [p.id for p in pagos] == ["01A", "01B"]
    assert transporte.llamadas[0]["url"].endswith("/transaction/codi/qr/35a13c183a")
    assert transporte.llamadas[1]["url"].endswith("/transaction/codi/qr/35a13c183a?nextToken=pag2")


def test_la_llave_no_aparece_al_imprimir_el_cliente(transporte, sin_espera):
    assert LLAVE not in repr(_cliente(transporte, sin_espera))


def test_sin_llave_no_se_crea_el_cliente():
    with pytest.raises(ErrorValidacion):
        ClientePey("")
