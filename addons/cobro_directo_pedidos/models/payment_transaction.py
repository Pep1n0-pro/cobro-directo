from odoo import models


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _cd_datos_pedido(self):
        """Número para recoger (el que la caja anuncia, p. ej. «S2») y nombre, si el pedido lo trae."""
        datos = super()._cd_datos_pedido()
        orden = self.sudo().pos_order_id
        if orden:
            datos.update({
                "numero": orden.tracking_number or orden.pos_reference,
                # floating_order_name trae «Self-Order 2» en los pedidos del celular: no es un nombre
                "nombre": orden.partner_id.name or "",
            })
        return datos
