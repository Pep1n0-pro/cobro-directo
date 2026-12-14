from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestGuia(TransactionCase):
    def test_menus_de_pide_y_paga(self):
        """La guía lista solo las cajas con «Pide y paga» desde el celular, con su liga."""
        caja = self.env["pos.config"].create({"name": "Caja de la guía", "self_ordering_mode": "mobile"})
        otra = self.env["pos.config"].create({"name": "Caja sin menú", "self_ordering_mode": "nothing"})

        menus = self.env["pos.config"].cd_guia_menus()

        nombres = [menu["nombre"] for menu in menus]
        self.assertIn(caja.name, nombres)
        self.assertNotIn(otra.name, nombres)
        self.assertTrue(all(menu["url"] for menu in menus))

    def test_los_recursos_cargan_en_backend_y_caja(self):
        """Los archivos de la guía están en los paquetes del backend y de la caja."""
        for paquete in ("web.assets_backend", "point_of_sale._assets_pos"):
            archivos = self.env["ir.asset"]._get_asset_paths(paquete, {})
            rutas = [ruta for ruta, *_ in archivos]
            self.assertTrue(any("cobro_directo_guia/static/src/guia.js" in ruta for ruta in rutas), paquete)

    def test_los_estilos_compilan(self):
        """Un error de estilos rompería la apariencia de toda la demo: los paquetes deben compilar limpios."""
        for paquete in ("web.assets_backend", "point_of_sale._assets_pos"):
            bundle = self.env["ir.qweb"]._get_asset_bundle(paquete, css=True, js=False)
            bundle.css()
            self.assertFalse(bundle.css_errors, f"{paquete}: {bundle.css_errors}")
