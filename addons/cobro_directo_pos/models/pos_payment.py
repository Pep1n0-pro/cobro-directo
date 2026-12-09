from odoo import api, models

from .pos_payment_method import TERMINAL


class PosPayment(models.Model):
    _inherit = "pos.payment"

    @api.model_create_multi
    def create(self, vals_list):
        pagos = super().create(vals_list)
        # Liga cada cobro CoDi con la venta del punto de venta, cuando la caja la sincroniza
        for pago in pagos.filtered(lambda p: p.payment_method_id.use_payment_terminal == TERMINAL and p.uuid):
            cobro = self.env["cobro_directo.cobro"].sudo().search([("pos_line_uuid", "=", pago.uuid)], limit=1)
            if cobro:
                cobro.pos_order_id = pago.pos_order_id
        return pagos
