from odoo import models
from odoo.addons.payment import utils as payment_utils

from ..const import CODIGO


class PaymentTransaction(models.Model):
    """Integra los pagos CoDi con el flujo estándar de Odoo (igual que payment_stripe).

    `_process()` valida el monto y llama a `_apply_updates()`; después `_post_process()` crea el
    pago contable y lo concilia con la factura.
    """
    _inherit = "payment.transaction"

    def _get_specific_rendering_values(self, processing_values):
        """Pago en línea: el formulario de Odoo manda al cliente a la página con el QR de CoDi."""
        if self.provider_code != CODIGO:
            return super()._get_specific_rendering_values(processing_values)
        return {
            "api_url": f"/cobro-directo/en-linea/{self.id}",
            "access_token": payment_utils.generate_access_token(self.reference, env=self.env),
        }

    def _cd_datos_pedido(self):
        """Lo que el cliente necesita para recoger su pedido (número y nombre). Lo llenan otros módulos."""
        self.ensure_one()
        return {}

    def _extract_reference(self, provider_code, payment_data):
        if provider_code != CODIGO:
            return super()._extract_reference(provider_code, payment_data)
        return payment_data.get("reference")

    def _extract_amount_data(self, payment_data):
        if self.provider_code != CODIGO:
            return super()._extract_amount_data(payment_data)
        return {
            "amount": float(payment_data.get("amount") or 0),
            "currency_code": payment_data.get("currency") or "MXN",
        }

    def _apply_updates(self, payment_data):
        if self.provider_code != CODIGO:
            return super()._apply_updates(payment_data)
        if payment_data.get("pey_transaction_id"):
            self.provider_reference = payment_data["pey_transaction_id"]
        self._set_done(state_message="Pago CoDi confirmado.")
