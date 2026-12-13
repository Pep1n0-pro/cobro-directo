from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PosConfig(models.Model):
    _inherit = "pos.config"

    cd_descuento_codi = fields.Float(
        "Descuento por pagar con CoDi (%)", default=0.0,
        help="Al elegir CoDi como forma de pago en la caja, se agrega solo este descuento al ticket "
             "(el negocio no paga comisión y comparte el ahorro). 0 = sin descuento.",
    )

    @api.constrains("cd_descuento_codi")
    def _check_cd_descuento_codi(self):
        for config in self:
            if not 0 <= config.cd_descuento_codi <= 50:
                raise ValidationError("El descuento por pagar con CoDi va de 0 a 50%.")

    @api.model
    def _load_pos_data_fields(self, config):
        campos = super()._load_pos_data_fields(config)
        return campos + ["cd_descuento_codi"] if campos else campos

    def cd_activar_descuento_codi(self, porcentaje=3.0):
        """Descuento automático al pagar con CoDi, con el producto «Descuento por pagar con CoDi»."""
        producto = self.env.ref("cobro_directo_descuento.producto_descuento_codi")
        self.write({
            "cd_descuento_codi": porcentaje,
            "module_pos_discount": True,
            "discount_product_id": producto.id,
        })
        return True
