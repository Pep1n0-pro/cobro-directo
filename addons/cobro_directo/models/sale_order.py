from odoo import api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    cd_cobro_ids = fields.One2many("cobro_directo.cobro", "sale_order_id", string="Cobros CoDi")
    cd_cobros_count = fields.Integer("Cobros CoDi", compute="_compute_cd_cobros")
    cd_puede_cobrar = fields.Boolean(compute="_compute_cd_cobros")
    cd_saldo = fields.Monetary("Saldo por cobrar", compute="_compute_cd_cobros")

    @api.depends("cd_cobro_ids", "state", "amount_total", "amount_paid", "currency_id")
    def _compute_cd_cobros(self):
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo()
        mxn = self.env.ref("base.MXN")
        for pedido in self:
            pedido.cd_cobros_count = len(pedido.cd_cobro_ids)
            pedido.cd_saldo = max(pedido.amount_total - pedido.amount_paid, 0)
            pedido.cd_puede_cobrar = bool(
                proveedor and pedido.state in ("draft", "sent", "sale") and pedido.cd_saldo > 0
                and pedido.currency_id == mxn
            )

    def action_cd_cobrar_qr(self):
        self.ensure_one()
        if self.state not in ("draft", "sent", "sale"):
            raise UserError("Este pedido no se puede cobrar.")
        if self.cd_saldo <= 0:
            raise UserError("Este pedido ya está pagado.")
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id, obligatorio=True)
        cobro = self.cd_cobro_ids._cd_reusable(self.cd_saldo)
        if not cobro:
            cobro = self.env["cobro_directo.cobro"].sudo()._cd_crear(
                proveedor, monto=self.cd_saldo, origen="pedido", partner=self.partner_id, order=self)
        return cobro._cd_accion_ver()

    def action_cd_ver_cobros(self):
        self.ensure_one()
        accion = self.env["ir.actions.act_window"]._for_xml_id("cobro_directo.cobro_action")
        accion["domain"] = [("sale_order_id", "=", self.id)]
        accion["context"] = {"create": False}
        return accion
