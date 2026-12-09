import base64

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import file_open

from odoo.addons.cobro_directo.const import CODIGO

TERMINAL = "cobro_directo"


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    cd_provider_id = fields.Many2one(
        "payment.provider", string="Proveedor CoDi", domain=[("code", "=", CODIGO)],
        help="Usa las llaves (cifradas) y la configuración de este proveedor de pago. "
             "Vacío: el proveedor CoDi activo de la empresa.",
    )
    cd_simulado = fields.Boolean("CoDi en modo de prueba", compute="_compute_cd_simulado")

    def _get_payment_terminal_selection(self):
        return super()._get_payment_terminal_selection() + [(TERMINAL, "CoDi (Cobro Directo)")]

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ["cd_simulado"]

    def _compute_cd_simulado(self):
        for metodo in self:
            proveedor = metodo.sudo()._cd_proveedor(obligatorio=False) if metodo.use_payment_terminal == TERMINAL else False
            metodo.cd_simulado = bool(proveedor and proveedor._cd_es_simulacion())

    @api.model_create_multi
    def create(self, vals_list):
        metodos = super().create(vals_list)
        metodos._cd_poner_icono()
        return metodos

    def write(self, vals):
        resultado = super().write(vals)
        if vals.get("use_payment_terminal") == TERMINAL:
            self._cd_poner_icono()
        return resultado

    def _cd_poner_icono(self):
        """El botón de la caja lleva el ícono de Cobro Directo si no tiene otro."""
        sin_icono = self.filtered(lambda m: m.use_payment_terminal == TERMINAL and not m.image)
        if sin_icono:
            with file_open("cobro_directo/static/img/metodo_pago.png", "rb") as archivo:
                sin_icono.image = base64.b64encode(archivo.read())

    @api.constrains("use_payment_terminal", "company_id")
    def _check_cd_moneda(self):
        for metodo in self:
            if metodo.use_payment_terminal == TERMINAL and metodo.company_id.currency_id.name != "MXN":
                raise ValidationError("CoDi solo cobra en pesos mexicanos (MXN).")

    # ------------------------------------------------------------ uso interno
    def _cd_proveedor(self, obligatorio=True):
        self.ensure_one()
        if self.cd_provider_id and self.cd_provider_id.state in ("enabled", "test"):
            return self.cd_provider_id
        return self.env["payment.provider"].sudo()._cd_proveedor_activo(self.company_id, obligatorio=obligatorio)

    def _cd_revisar_acceso(self):
        self.ensure_one()
        if not self.env.su and not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError("No tienes acceso al punto de venta.")
        if self.use_payment_terminal != TERMINAL:
            raise UserError("Este método de pago no es CoDi.")

    def _cd_cobro(self, cobro_id):
        cobro = self.env["cobro_directo.cobro"].sudo().browse(int(cobro_id)).exists()
        if not cobro or cobro.pos_payment_method_id != self:
            raise UserError("No se encontró el cobro CoDi.")
        return cobro

    # ------------------------------------------------- llamados desde la caja
    def cd_crear_cobro_pos(self, datos):
        """Crea el QR de CoDi por el monto de la línea de pago y regresa lo que muestra la pantalla."""
        self._cd_revisar_acceso()
        sesion = self.env["pos.session"].sudo().browse(int(datos.get("session_id") or 0)).exists()
        if not sesion or sesion.state == "closed" or self not in sesion.config_id.payment_method_ids:
            raise UserError("La sesión del punto de venta no está abierta para este método de pago.")
        cliente = self.env["res.partner"].sudo().browse(int(datos.get("partner_id") or 0)).exists()
        nombre = datos.get("order_name") or "Mostrador"
        cobro = self.env["cobro_directo.cobro"].sudo()._cd_crear(
            self.sudo()._cd_proveedor(), monto=float(datos.get("amount") or 0), origen="pos",
            partner=cliente or None, con_transaccion=False, company=self.company_id, nombre_doc=nombre,
            concepto=f"{self.company_id.name} {nombre}",
            valores_extra={
                "pos_config_id": sesion.config_id.id,
                "pos_session_id": sesion.id,
                "pos_payment_method_id": self.id,
                "pos_order_uuid": datos.get("order_uuid") or False,
                "pos_line_uuid": datos.get("line_uuid") or False,
            },
        )
        return cobro._cd_datos_pos(con_qr=True)

    def cd_estado_cobro(self, cobro_id):
        """Respaldo del websocket: la caja pregunta cada pocos segundos."""
        self._cd_revisar_acceso()
        return self._cd_cobro(cobro_id)._cd_datos_pos()

    def cd_cancelar_cobro(self, cobro_id):
        self._cd_revisar_acceso()
        cobro = self._cd_cobro(cobro_id)
        cobro.action_cd_cancelar()
        return cobro._cd_datos_pos()

    def cd_simular_pago(self, cobro_id):
        """Modo de prueba: manda el webhook firmado como lo haría pey."""
        self._cd_revisar_acceso()
        cobro = self._cd_cobro(cobro_id)
        asistente = self.env["cobro_directo.simular_pago"].sudo().create({"cobro_id": cobro.id, "monto": cobro.monto})
        codigo, estado = asistente._enviar()[0]
        return {"codigo": codigo, "estado": estado}
