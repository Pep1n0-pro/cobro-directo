from odoo import api, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"

    cd_cobro_ids = fields.One2many("cobro_directo.cobro", "move_id", string="Cobros CoDi")
    cd_cobros_count = fields.Integer("Cobros CoDi", compute="_compute_cd_cobros")
    cd_puede_cobrar = fields.Boolean(compute="_compute_cd_cobros")

    @api.depends("cd_cobro_ids", "state", "move_type", "amount_residual", "currency_id")
    def _compute_cd_cobros(self):
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo()
        mxn = self.env.ref("base.MXN")
        for factura in self:
            factura.cd_cobros_count = len(factura.cd_cobro_ids)
            factura.cd_puede_cobrar = bool(
                proveedor and factura.move_type == "out_invoice" and factura.state == "posted"
                and factura.amount_residual > 0 and factura.currency_id == mxn
            )

    def action_cd_cobrar_qr(self):
        """Muestra un QR de CoDi por el saldo de la factura (reusa el pendiente si sigue vigente)."""
        self.ensure_one()
        if self.move_type != "out_invoice" or self.state != "posted":
            raise UserError("Solo se puede cobrar con CoDi una factura de cliente publicada.")
        if self.amount_residual <= 0:
            raise UserError("Esta factura ya está pagada.")
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id, obligatorio=True)
        cobro = self.cd_cobro_ids._cd_reusable(self.amount_residual)
        if not cobro:
            cobro = self.env["cobro_directo.cobro"].sudo()._cd_crear(
                proveedor, monto=self.amount_residual, origen="factura", partner=self.partner_id, move=self)
        return cobro._cd_accion_ver()

    def action_cd_ver_cobros(self):
        self.ensure_one()
        accion = self.env["ir.actions.act_window"]._for_xml_id("cobro_directo.cobro_action")
        accion["domain"] = [("move_id", "=", self.id)]
        accion["context"] = {"create": False}
        return accion
