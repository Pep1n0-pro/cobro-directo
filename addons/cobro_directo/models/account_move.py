from odoo import api, fields, models


class AccountMove(models.Model):
    _name = "account.move"
    _inherit = ["account.move", "cobro_directo.documento"]

    _cd_origen = "factura"
    _cd_ruta = "factura"

    cd_cobro_ids = fields.One2many("cobro_directo.cobro", "move_id", string="Cobros CoDi")
    cd_cobros_count = fields.Integer("Cobros CoDi", compute="_compute_cd_cobros")
    cd_puede_cobrar = fields.Boolean(compute="_compute_cd_cobros")

    @api.depends("cd_cobro_ids", "state", "move_type", "amount_residual", "currency_id")
    def _compute_cd_cobros(self):
        hay_proveedor = bool(self.env["payment.provider"].sudo()._cd_proveedor_activo())
        for factura in self:
            factura.cd_cobros_count = len(factura.cd_cobro_ids)
            factura.cd_puede_cobrar = hay_proveedor and factura._cd_puede_cobrarse() \
                and factura.amount_residual > 0

    def _cd_puede_cobrarse(self):
        self.ensure_one()
        return (self.move_type == "out_invoice" and self.state == "posted"
                and self.currency_id == self.env.ref("base.MXN"))

    def _cd_saldo_por_cobrar(self):
        self.ensure_one()
        return self.amount_residual
