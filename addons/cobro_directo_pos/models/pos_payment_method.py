import base64

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import file_open

from odoo.addons.cobro_directo.cobro_motor import ErrorValidacion
from odoo.addons.cobro_directo.cobro_motor.qr import qr_png_ancho
from odoo.addons.cobro_directo.cobro_motor.validaciones import normalizar_telefono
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
        cobro = self._cd_nuevo_cobro_pos(
            monto=float(datos.get("amount") or 0), cliente=cliente, nombre=nombre, tipo="qr",
            valores_extra={
                "pos_config_id": sesion.config_id.id,
                "pos_session_id": sesion.id,
                "pos_payment_method_id": self.id,
                "pos_order_uuid": datos.get("order_uuid") or False,
                "pos_line_uuid": datos.get("line_uuid") or False,
            },
        )
        return cobro._cd_datos_pos(con_qr=True)

    def _cd_nuevo_cobro_pos(self, *, monto, cliente, nombre, tipo, valores_extra, telefono=None):
        proveedor = self.sudo()._cd_proveedor()
        return self.env["cobro_directo.cobro"].sudo()._cd_crear(
            proveedor, monto=monto, origen="pos", partner=cliente or None, con_transaccion=False,
            company=self.company_id, nombre_doc=nombre, concepto=f"{self.company_id.name} {nombre}",
            tipo=tipo, telefono=telefono, valores_extra=valores_extra,
            # En la caja el QR dura poco: el cliente está enfrente y un QR acepta pagos hasta que vence
            vigencia_segundos=max(proveedor.cd_minutos_vigencia_pos, 6) * 60,
        )

    def cd_enviar_celular_pos(self, cobro_id, telefono=None):
        """Cambia el QR por un cobro directo al celular del cliente (cuando no puede escanear).

        También sirve para reenviar un cobro al celular que no le llegó: sin número, usa el mismo.
        """
        self._cd_revisar_acceso()
        qr = self._cd_cobro(cobro_id)
        if qr.estado != "pendiente":
            raise UserError("Este cobro ya no está pendiente.")
        try:
            numero = normalizar_telefono(telefono or qr.telefono or "")
        except ErrorValidacion as error:
            raise UserError(str(error)) from error
        push = self._cd_nuevo_cobro_pos(
            monto=qr.monto, cliente=qr.partner_id, nombre=qr.documento or "Mostrador", tipo="push",
            telefono=numero,
            valores_extra={campo: qr[campo].id if hasattr(qr[campo], "id") else qr[campo] for campo in (
                "pos_config_id", "pos_session_id", "pos_payment_method_id", "pos_order_uuid", "pos_line_uuid")},
        )
        # El QR se da de baja sin avisar a la caja (ya sigue el cobro nuevo). Si aun así lo pagan,
        # el pago se registra y queda una actividad para devolverlo.
        qr.write({"estado": "cancelado", "pos_line_uuid": False})
        qr._cd_mensaje_documento(f"Cobro {qr.name} cambiado por un cobro al celular ({push.name}).")
        return push._cd_datos_pos()

    def cd_qr_ticket(self, cobro_id, ancho=480):
        """QR para el ticket impreso: del tamaño exacto en pixeles, para que la impresora no lo reescale."""
        self._cd_revisar_acceso()
        cobro = self._cd_cobro(cobro_id)
        if not cobro.qr_string:
            return False
        png = qr_png_ancho(cobro.qr_string, min(max(int(ancho or 480), 200), 576))
        return "data:image/png;base64," + base64.b64encode(png).decode()

    def cd_cobro_de_linea(self, line_uuid):
        """Al recargar la caja: el último cobro de esa línea de pago, con su QR, para volver a mostrarlo."""
        self._cd_revisar_acceso()
        if not line_uuid:
            return False
        cobro = self.env["cobro_directo.cobro"].sudo().search([
            ("pos_payment_method_id", "=", self.id), ("pos_line_uuid", "=", line_uuid),
        ], order="id desc", limit=1)
        return cobro._cd_datos_pos(con_qr=True) if cobro else False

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
