from odoo import api, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    @api.model
    def cd_guia_menus(self):
        """Cajas con «Pide y paga» desde el celular: nombre y liga del menú, para la guía de la demo.

        Solo lee lo que el usuario ya puede ver (sus cajas); no cambia nada.
        """
        cajas = self.search([("self_ordering_mode", "=", "mobile")], order="id")
        return [{"nombre": caja.name, "url": caja.self_ordering_url} for caja in cajas if caja.self_ordering_url]
