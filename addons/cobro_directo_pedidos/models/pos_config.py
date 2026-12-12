from odoo import Command, models
from odoo.exceptions import UserError

NOMBRE_METODO = "CoDi en línea (pedido desde el celular)"


class PosConfig(models.Model):
    _inherit = "pos.config"

    def cd_activar_pide_y_paga(self):
        """Deja la caja lista para «Pide y paga»: menú en el celular con QR y pago en línea con CoDi.

        - Pedido desde el celular (QR menu + Ordering), para recoger en el mostrador.
        - Pago antes de preparar el pedido, solo en línea y con el proveedor CoDi.
        """
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id[:1], obligatorio=False)
        if not proveedor:
            raise UserError("Primero activa el proveedor de pago CoDi.")
        # El formulario de pago en línea de Odoo solo muestra proveedores publicados
        proveedor.is_published = True
        for config in self:
            metodo = self.env["pos.payment.method"].sudo().search([
                ("is_online_payment", "=", True), ("company_id", "=", config.company_id.id),
                ("name", "=", NOMBRE_METODO),
            ], limit=1) or self.env["pos.payment.method"].sudo().create({
                "name": NOMBRE_METODO,
                "is_online_payment": True,
                "company_id": config.company_id.id,
            })
            metodo.online_payment_provider_ids = [Command.set(proveedor.ids)]
            valores = {
                "self_ordering_mode": "mobile",
                "self_ordering_service_mode": "counter",
                "self_ordering_pay_after": "each",
                "self_order_online_payment_method_id": metodo.id,
            }
            # Odoo no deja cambiar los métodos de pago con la caja abierta; el pedido del celular
            # usa el de arriba de todos modos
            if not config.current_session_id:
                valores["payment_method_ids"] = [Command.link(metodo.id)]
            config.write(valores)
        return True
