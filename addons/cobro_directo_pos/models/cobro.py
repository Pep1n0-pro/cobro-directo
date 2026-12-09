import base64

from odoo import api, fields, models


class CobroDirectoCobro(models.Model):
    _inherit = "cobro_directo.cobro"

    pos_config_id = fields.Many2one("pos.config", "Punto de venta", readonly=True, index=True)
    pos_session_id = fields.Many2one("pos.session", "Sesión", readonly=True)
    pos_payment_method_id = fields.Many2one("pos.payment.method", "Método de pago POS", readonly=True)
    pos_order_uuid = fields.Char(readonly=True, copy=False)
    pos_line_uuid = fields.Char(readonly=True, copy=False, index=True)
    pos_order_id = fields.Many2one("pos.order", "Venta", readonly=True, index=True)

    @api.depends("pos_order_id", "pos_config_id")
    def _compute_documento(self):
        super()._compute_documento()
        for cobro in self.filtered(lambda c: c.origen == "pos"):
            cobro.documento = cobro.pos_order_id.name or cobro.pos_config_id.name or "Punto de venta"

    def _cd_datos_pos(self, con_qr=False):
        """Lo que necesita la pantalla del punto de venta."""
        self.ensure_one()
        aplicado = self.pago_ids.filtered(lambda p: p.resultado in ("aplicado", "tardio"))[:1]
        datos = {
            "id": self.id,
            "name": self.name,
            "estado": self.estado,
            "estado_texto": dict(self._fields["estado"].selection).get(self.estado),
            "monto": self.monto,
            "monto_recibido": self.monto_recibido,
            "simulado": self.simulado,
            "tipo": self.tipo,
            "telefono_final": (self.telefono or "")[-4:],
            "vence_ms": int(self.vence_el.timestamp() * 1000) if self.vence_el else False,
            "pey_transaction_id": aplicado.pey_transaction_id or False,
            "clave_rastreo": aplicado.clave_rastreo or False,
            "error": self.ultimo_error or False,
        }
        if con_qr and self.qr_imagen:
            imagen = self.qr_imagen
            imagen = imagen.decode() if isinstance(imagen, bytes) else imagen
            datos["qr"] = f"data:image/png;base64,{imagen}"
        return datos

    def _cd_al_cambiar_estado(self):
        """Avisa al instante a la caja (websocket del POS) cuando el cobro cambia de estado."""
        super()._cd_al_cambiar_estado()
        for cobro in self.filtered("pos_config_id"):
            cobro.pos_config_id._notify("COBRO_DIRECTO_ESTADO", cobro._cd_datos_pos())
