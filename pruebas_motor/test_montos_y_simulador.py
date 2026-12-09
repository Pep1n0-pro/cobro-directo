from decimal import Decimal

import pytest

from cobro_motor import (
    ClienteSimulado,
    ComparacionMonto,
    ErrorValidacion,
    a_centavos,
    a_pesos,
    comparar_montos,
    formato_pesos,
)
from cobro_motor.qr import qr_png
from cobro_motor.validaciones import normalizar_telefono, num_ref_desde_id, validar_metadata


@pytest.mark.parametrize("pesos, centavos", [
    (0.01, 1), ("0.01", 1), (280, 28000), (280.5, 28050), (Decimal("1234.565"), 123457),
    (0.1 + 0.2, 30),
])
def test_a_centavos(pesos, centavos):
    assert a_centavos(pesos) == centavos


@pytest.mark.parametrize("valor", ["abc", None, True, float("nan")])
def test_a_centavos_rechaza_lo_que_no_es_monto(valor):
    with pytest.raises(ErrorValidacion):
        a_centavos(valor)


def test_a_pesos_y_formato():
    assert a_pesos(1) == Decimal("0.01")
    assert formato_pesos(240000) == "$2,400.00"


def test_comparar_montos():
    assert comparar_montos(430_00, 430_00) == ComparacionMonto.EXACTO
    assert comparar_montos(430_00, 400_00) == ComparacionMonto.MENOR
    assert comparar_montos(430_00, 860_00) == ComparacionMonto.MAYOR


@pytest.mark.parametrize("texto", ["5512345678", "55 1234 5678", "+52 55 1234 5678", "+521 55 1234 5678",
                                   "(55) 1234-5678"])
def test_normalizar_telefono(texto):
    assert normalizar_telefono(texto) == "5512345678"


def test_num_ref_desde_id():
    assert num_ref_desde_id(3) == "3"
    assert num_ref_desde_id("INV/2026/00012") == "2600012"
    assert len(num_ref_desde_id(123456789012)) <= 7


def test_metadata_con_limites():
    with pytest.raises(ErrorValidacion):
        validar_metadata({f"k{i}": i for i in range(51)})
    with pytest.raises(ErrorValidacion):
        validar_metadata({"x" * 41: 1})
    with pytest.raises(ErrorValidacion):
        validar_metadata({"lista": [1, 2]})
    assert validar_metadata({"factura": 3, "pagado": False}) == {"factura": 3, "pagado": False}


def test_simulador_qr_marcado_como_simulacion():
    simulador = ClienteSimulado()
    qr = simulador.crear_qr(1, concepto="Prueba")
    assert qr.idc.startswith("sim")
    assert "SIMULACION" in qr.qr_string
    payload = simulador.simular_pago_qr(qr.idc)
    assert payload["type"] == "codi.qr.payment_received" and payload["codiQrId"] == qr.idc
    assert payload["amount"] == 0.01
    assert simulador.consultar_transaccion(payload["transactionId"]).pagada
    assert len(simulador.transacciones_de_qr(qr.idc)) == 1


def test_simulador_push():
    simulador = ClienteSimulado()
    push = simulador.crear_push(43000, "5512345678")
    assert len(push.transaction_id) == 26 and len(push.codi_id) == 20
    assert not simulador.consultar_transaccion(push.transaction_id).pagada
    payload = simulador.simular_pago_push(push.transaction_id)
    assert payload["type"] == "codi.pn.payment_received" and "codiQrId" not in payload
    assert simulador.consultar_transaccion(push.transaction_id).pagada


def test_qr_png():
    pytest.importorskip("qrcode")
    png = qr_png('{"TYP":19}')
    assert png.startswith(b"\x89PNG")
