from odoo import api, fields, models


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["sale.order", "cobro_directo.documento"]

    _cd_origen = "pedido"
    _cd_ruta = "pedido"

    cd_cobro_ids = fields.One2many("cobro_directo.cobro", "sale_order_id", string="Cobros CoDi")
    cd_cobros_count = fields.Integer("Cobros CoDi", compute="_compute_cd_cobros")
    cd_puede_cobrar = fields.Boolean(compute="_compute_cd_cobros")
    cd_saldo = fields.Monetary("Saldo por cobrar", compute="_compute_cd_cobros")

    @api.depends("cd_cobro_ids", "state", "amount_total", "amount_paid", "currency_id")
    def _compute_cd_cobros(self):
        hay_proveedor = bool(self.env["payment.provider"].sudo()._cd_proveedor_activo())
        for pedido in self:
            pedido.cd_cobros_count = len(pedido.cd_cobro_ids)
            pedido.cd_saldo = max(pedido.amount_total - pedido.amount_paid, 0)
            pedido.cd_puede_cobrar = hay_proveedor and pedido._cd_puede_cobrarse() and pedido.cd_saldo > 0

    def _cd_puede_cobrarse(self):
        self.ensure_one()
        return self.state in ("draft", "sent", "sale") and self.currency_id == self.env.ref("base.MXN")

    def _cd_saldo_por_cobrar(self):
        self.ensure_one()
        return max(self.amount_total - self.amount_paid, 0)
