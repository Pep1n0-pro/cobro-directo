from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    cd_minutos_vigencia_pos = fields.Integer(
        string="Vigencia del QR en la caja (minutos)", default=8,
        help="En el punto de venta el cliente está enfrente: conviene que el QR dure poco, porque un QR de "
             "CoDi acepta pagos hasta que vence. Mínimo 6 minutos.",
    )

    @api.constrains("cd_minutos_vigencia_pos")
    def _check_cd_vigencia_pos(self):
        for proveedor in self:
            if proveedor.code == "cobro_directo" and proveedor.cd_minutos_vigencia_pos < 6:
                raise ValidationError("La vigencia mínima de un QR de CoDi es de 6 minutos.")
