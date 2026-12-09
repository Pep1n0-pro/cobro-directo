from odoo import fields, models


class CobroDirectoEvento(models.Model):
    """Cada aviso (webhook) que llega de pey, para no procesar dos veces el mismo."""
    _name = "cobro_directo.evento"
    _description = "Aviso de pey (webhook)"
    _order = "id desc"
    _rec_name = "webhook_id"

    webhook_id = fields.Char("webhook-id", required=True, readonly=True)
    tipo = fields.Char("Tipo", readonly=True)
    estado = fields.Selection([("pendiente", "Pendiente"), ("procesado", "Procesado"), ("error", "Error")],
                              default="pendiente", required=True, readonly=True, index=True)
    error = fields.Char("Error", readonly=True)
    payload = fields.Text("Contenido", readonly=True)
    procesado_el = fields.Datetime("Procesado el", readonly=True)

    _webhook_id_unico = models.Constraint("UNIQUE(webhook_id)", "Este aviso ya se había registrado.")
