"""Lo que comparten la factura y el pedido para cobrar con CoDi."""
from odoo import models
from odoo.exceptions import UserError
from odoo.tools.urls import urljoin


class CobroDirectoDocumento(models.AbstractModel):
    _name = "cobro_directo.documento"
    _description = "Documento que se puede cobrar con CoDi"

    _cd_origen = None      # "factura" o "pedido"
    _cd_ruta = None        # tramo de la URL pública: /cobro-directo/pagar/<ruta>/<id>

    def _cd_saldo_por_cobrar(self):
        raise NotImplementedError

    def _cd_puede_cobrarse(self):
        raise NotImplementedError

    def _cd_validar_cobro(self):
        self.ensure_one()
        if not self._cd_puede_cobrarse():
            raise UserError("Este documento no se puede cobrar con CoDi (revisa que esté publicado y en pesos).")
        if self._cd_saldo_por_cobrar() <= 0:
            raise UserError("Este documento ya está pagado.")

    def _cd_proveedor(self):
        return self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id, obligatorio=True)

    def _cd_cobro_qr(self, origen=None, vigencia_segundos=None, vigente_minimo=None):
        """QR pendiente que siga vigente por el saldo, o uno nuevo.

        vigente_minimo: segundos que debe durar todavía el QR que se reusa (por defecto 1 minuto).
        """
        self.ensure_one()
        self._cd_validar_cobro()
        saldo = self._cd_saldo_por_cobrar()
        # sudo: revisar si el QR pendiente sigue sirviendo lee el proveedor de pago, y quien cobra
        # (facturación, ventas, caja) no tiene acceso al proveedor; el cobro nuevo también se crea con sudo.
        cobro = self.cd_cobro_ids.sudo()._cd_reusable(saldo, vigente_hasta=vigente_minimo)
        if cobro:
            return cobro
        es_factura = self._name == "account.move"
        return self.env["cobro_directo.cobro"].sudo()._cd_crear(
            self._cd_proveedor(), monto=saldo, origen=origen or self._cd_origen, partner=self.partner_id,
            move=self if es_factura else None, order=None if es_factura else self,
            vigencia_segundos=vigencia_segundos)

    def _cd_url_pago(self, asegurar_token=True):
        """Liga pública de pago (la que se manda por WhatsApp o correo).

        En el PDF (que se imprime en modo de solo lectura) no se puede crear el token: si no existe,
        no hay liga.
        """
        self.ensure_one()
        token = self._portal_ensure_token() if asegurar_token else self.access_token
        if not token:
            return ""
        return urljoin(self.get_base_url(), f"/cobro-directo/pagar/{self._cd_ruta}/{self.id}?access_token={token}")

    # ---------------------------------------------------------- botones
    def action_cd_cobrar_qr(self):
        """Muestra un QR de CoDi por el saldo (reusa el pendiente si sigue vigente)."""
        self.ensure_one()
        return self._cd_cobro_qr()._cd_accion_ver()

    def _cd_asistente(self, modelo, titulo):
        self.ensure_one()
        self._cd_validar_cobro()
        return {
            "type": "ir.actions.act_window",
            "name": titulo,
            "res_model": modelo,
            "view_mode": "form",
            "target": "new",
            "context": {"active_model": self._name, "active_id": self.id},
        }

    def action_cd_enviar_celular(self):
        return self._cd_asistente("cobro_directo.enviar_celular", "Enviar cobro al celular")

    def action_cd_enviar_whatsapp(self):
        return self._cd_asistente("cobro_directo.enviar_whatsapp", "Enviar por WhatsApp")

    def action_cd_ver_cobros(self):
        self.ensure_one()
        accion = self.env["ir.actions.act_window"]._for_xml_id("cobro_directo.cobro_action")
        campo = "move_id" if self._name == "account.move" else "sale_order_id"
        accion["domain"] = [(campo, "=", self.id)]
        accion["context"] = {"create": False}
        return accion
