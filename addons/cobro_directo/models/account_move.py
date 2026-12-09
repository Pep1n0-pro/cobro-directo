import logging

from markupsafe import Markup, escape

from odoo import api, fields, models

from ..cobro_motor import ErrorCobro, a_centavos, formato_pesos

_logger = logging.getLogger(__name__)
UN_DIA = 24 * 60 * 60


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

    # ------------------------------------------------ QR en el PDF y el correo
    def _cd_preparar_qr_impreso(self):
        """Deja listo el QR de CoDi que va en el PDF y en el correo (dura los días del proveedor).

        Se llama al publicar y al enviar la factura. Nunca impide publicar ni enviar: si pey falla,
        la factura sale sin QR.
        """
        for factura in self:
            proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(factura.company_id)
            if (not proveedor or not proveedor.cd_qr_en_facturas or not factura._cd_puede_cobrarse()
                    or factura.amount_residual <= 0):
                continue
            try:
                with self.env.cr.savepoint():
                    factura._portal_ensure_token()
                    factura._cd_cobro_qr(origen="impreso",
                                         vigencia_segundos=proveedor.cd_dias_vigencia_factura * UN_DIA,
                                         vigente_minimo=UN_DIA)
            except (ErrorCobro, Exception) as error:  # noqa: BLE001 - la factura sale aunque no haya QR
                _logger.warning("No se pudo preparar el QR de CoDi de %s: %s", factura.name, error)

    def _cd_qr_impreso(self):
        """QR vigente por el saldo para el PDF y el correo (solo lee: el PDF se imprime en solo lectura)."""
        self.ensure_one()
        if not self._cd_puede_cobrarse() or self.amount_residual <= 0:
            return self.env["cobro_directo.cobro"]
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id)
        if not proveedor or not proveedor.cd_qr_en_facturas:
            return self.env["cobro_directo.cobro"]
        ahora = fields.Datetime.now()
        cobros = self.sudo().cd_cobro_ids.filtered(
            lambda c: c.estado == "pendiente" and c.tipo == "qr" and c.qr_string and c.vence_el
            and c.vence_el > ahora and c.currency_id.compare_amounts(c.monto, self.amount_residual) == 0
            and c.simulado == proveedor._cd_es_simulacion()
        )
        return cobros.sorted(lambda c: c.vence_el, reverse=True)[:1]

    def _cd_bloque_correo(self):
        """HTML que se agrega al correo de la factura: QR de CoDi y botón para pagar."""
        self.ensure_one()
        cobro = self._cd_qr_impreso()
        url = self._cd_url_pago(asegurar_token=False)
        if not cobro or not url:
            return Markup()
        monto = formato_pesos(a_centavos(self.amount_residual))
        vence = fields.Datetime.context_timestamp(self, cobro.vence_el).strftime("%d/%m/%Y")
        return Markup(
            '<div style="margin:24px 0;padding:16px;border:1px solid #d1e7dd;border-radius:12px;'
            'background:#f6fbf9;text-align:center;font-family:Arial,sans-serif;">'
            '<div style="font-size:16px;font-weight:bold;color:#0e7c66;">Paga con CoDi desde la app de tu banco</div>'
            '<div style="font-size:13px;color:#555;margin:4px 0 12px;">Sin comisiones. Escanea el código o usa el botón.</div>'
            '<img src="%s" alt="QR de CoDi" width="200" height="200" style="display:block;margin:0 auto 12px;"/>'
            '<a href="%s" style="display:inline-block;background:#0e7c66;color:#ffffff;text-decoration:none;'
            'padding:10px 20px;border-radius:8px;font-weight:bold;">Pagar %s con CoDi</a>'
            '<div style="font-size:12px;color:#888;margin-top:10px;">El código vence el %s.</div>'
            '</div>'
        ) % (escape(cobro._cd_url_qr()), escape(url), escape(monto), escape(vence))

    # ------------------------------------------------------------ ganchos
    def _post(self, soft=True):
        publicadas = super()._post(soft=soft)
        publicadas.filtered(lambda m: m.move_type == "out_invoice")._cd_preparar_qr_impreso()
        return publicadas

    def action_send_and_print(self):
        self.filtered(lambda m: m.move_type == "out_invoice")._cd_preparar_qr_impreso()
        return super().action_send_and_print()

    def action_invoice_sent(self):
        self.filtered(lambda m: m.move_type == "out_invoice")._cd_preparar_qr_impreso()
        return super().action_invoice_sent()
