import json

from odoo import Command
from odoo.tests import HttpCase

from odoo.addons.cobro_directo.cobro_motor import (
    TIPO_PAGO_QR,
    a_centavos,
    firmar_webhook,
    payload_pago,
    ulid_simulado,
)

RUTA = "/cobro-directo/webhook"


class CobroDirectoCase(HttpCase):
    """Base de las pruebas: proveedor en modo de prueba, un cliente, un servicio y facturas de $430."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.proveedor = cls.env.ref("cobro_directo.payment_provider_cobro_directo")
        cls.proveedor.write({"state": "test"})
        cls.secreto = cls.proveedor._cd_secreto()
        cls.cliente = cls.env["res.partner"].create({"name": "Cliente de prueba CoDi"})
        cls.servicio = cls.env["product.product"].create({
            "name": "Media suela (prueba)", "type": "service", "list_price": 430, "taxes_id": [Command.clear()],
        })

    def _factura(self, monto=430.0):
        factura = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.cliente.id,
            "invoice_line_ids": [Command.create({
                "product_id": self.servicio.id, "quantity": 1, "price_unit": monto, "tax_ids": [Command.clear()],
            })],
        })
        factura.action_post()
        return factura

    def _cobrar(self, documento):
        accion = documento.action_cd_cobrar_qr()
        return self.env["cobro_directo.cobro"].browse(accion["res_id"])

    def _aviso(self, cobro, monto=None, transaction_id=None):
        """El cuerpo que mandaría pey (igual al ejemplo de su documentación)."""
        return payload_pago(
            TIPO_PAGO_QR, a_centavos(cobro.monto if monto is None else monto),
            transaction_id or ulid_simulado(), idc=cobro.idc, concepto=cobro.concepto,
            num_ref=cobro.num_ref, metadata_externa={"cobro": cobro.name},
        )

    def _enviar(self, payload=None, secreto=None, cuerpo=None, encabezados=None):
        cuerpo = cuerpo if cuerpo is not None else json.dumps(payload).encode()
        encabezados = encabezados or firmar_webhook(secreto or self.secreto, cuerpo)
        respuesta = self.url_open(RUTA, data=cuerpo, headers={**encabezados, "Content-Type": "application/json"},
                                  timeout=60)
        self.env.invalidate_all()
        return respuesta

    def assertPagada(self, factura):
        self.assertIn(factura.payment_state, ("paid", "in_payment"))
        self.assertEqual(factura.amount_residual, 0)
