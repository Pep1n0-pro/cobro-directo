from odoo import api, models


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _get_default_mail_body(self, move, mail_template, mail_lang):
        """Agrega al correo de la factura el QR de CoDi y el botón para pagar."""
        cuerpo = super()._get_default_mail_body(move, mail_template, mail_lang)
        if move.move_type == "out_invoice":
            bloque = move._cd_bloque_correo()
            if bloque:
                cuerpo = (cuerpo or "") + bloque
        return cuerpo
