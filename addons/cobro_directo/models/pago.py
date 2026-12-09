from odoo import fields, models

RESULTADOS = [
    ("aplicado", "Aplicado"),
    ("tardio", "Llegó después de vencer"),
    ("monto_distinto", "Monto distinto"),
    ("duplicado", "Pago duplicado"),
    ("sin_cobro", "Sin cobro en Odoo"),
]


class CobroDirectoPago(models.Model):
    """Un pago que avisó pey. El transactionId es único: un pago nunca se aplica dos veces."""
    _name = "cobro_directo.pago"
    _description = "Pago CoDi recibido"
    _order = "pagado_el desc, id desc"
    _rec_name = "pey_transaction_id"

    cobro_id = fields.Many2one("cobro_directo.cobro", "Cobro", index=True, ondelete="cascade")
    pey_transaction_id = fields.Char("Transacción en pey", required=True, readonly=True)
    monto = fields.Monetary("Monto", currency_field="currency_id", readonly=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.ref("base.MXN"), readonly=True)
    pagado_el = fields.Datetime("Pagado el", readonly=True)
    clave_rastreo = fields.Char("Clave de rastreo", readonly=True,
                                help="Clave de rastreo de Banxico; sirve para aclaraciones con el banco.")
    webhook_id = fields.Char("Aviso (webhook-id)", readonly=True)
    origen_aviso = fields.Selection([("webhook", "Webhook de pey"), ("conciliacion", "Revisión con pey")],
                                    string="Cómo llegó", readonly=True, default="webhook")
    resultado = fields.Selection(RESULTADOS, readonly=True, required=True, default="aplicado")
    transaction_id = fields.Many2one("payment.transaction", "Transacción de Odoo", readonly=True)
    payment_id = fields.Many2one(related="transaction_id.payment_id", string="Pago contable")
    crudo = fields.Text("Datos recibidos", readonly=True)

    _pey_transaction_unico = models.Constraint(
        "UNIQUE(pey_transaction_id)",
        "Este pago de pey ya se había registrado.",
    )
