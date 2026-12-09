from odoo import api, fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    puente_activo = fields.Boolean(
        string="Imprimir con la app Puente de impresión",
        help="En una tableta Android con la app «Puente de impresión», los tickets salen directo en la "
             "impresora de red o Bluetooth. Si la app no responde, se imprime con el navegador.",
    )
    puente_impresora = fields.Char(
        string="Nombre de la impresora en el Puente", default="tickets",
        help="El nombre con el que se dio de alta la impresora en la app (por ejemplo «tickets»).",
    )
    puente_ancho_puntos = fields.Integer(
        string="Ancho imprimible (puntos)", default=576,
        help="576 para papel de 80 mm (72 mm imprimibles a 203 dpi); 384 para papel de 58 mm.",
    )

    @api.model
    def _load_pos_data_fields(self, config):
        campos = super()._load_pos_data_fields(config)
        if campos:
            campos += ["puente_activo", "puente_impresora", "puente_ancho_puntos"]
        return campos
