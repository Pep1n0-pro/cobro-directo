"""Asistentes para mandar el cobro al cliente: al celular (push de CoDi) o por WhatsApp (wa.me)."""
import re
from urllib.parse import quote

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..cobro_motor import ErrorValidacion, formato_pesos, a_centavos
from ..cobro_motor.validaciones import normalizar_telefono


def _documento_de_contexto(env):
    modelo = env.context.get("active_model")
    if modelo in ("account.move", "sale.order") and env.context.get("active_id"):
        return env[modelo].browse(env.context["active_id"])
    return None


class CobroDirectoEnviarCelular(models.TransientModel):
    """Manda la solicitud de cobro CoDi directo al celular del cliente (pey /codi/pn)."""
    _name = "cobro_directo.enviar_celular"
    _description = "Enviar cobro CoDi al celular"

    move_id = fields.Many2one("account.move", readonly=True)
    sale_order_id = fields.Many2one("sale.order", readonly=True)
    partner_id = fields.Many2one("res.partner", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    monto = fields.Monetary("Monto", readonly=True)
    telefono = fields.Char("Celular del cliente", required=True,
                           help="10 dígitos. Al cliente le llega una notificación de CoDi en la app de su banco.")
    simulado = fields.Boolean(readonly=True)

    @api.model
    def default_get(self, campos):
        valores = super().default_get(campos)
        documento = _documento_de_contexto(self.env)
        if not documento:
            return valores
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(documento.company_id, obligatorio=True)
        simulado = proveedor._cd_es_simulacion()
        valores.update({
            "move_id": documento.id if documento._name == "account.move" else False,
            "sale_order_id": documento.id if documento._name == "sale.order" else False,
            "partner_id": documento.partner_id.id,
            "currency_id": documento.currency_id.id,
            "monto": documento._cd_saldo_por_cobrar(),
            "simulado": simulado,
        })
        # Con dinero real, el número siempre lo teclea quien cobra (nunca se toma solo del contacto)
        if simulado and documento.partner_id.phone:
            valores["telefono"] = documento.partner_id.phone
        return valores

    def action_enviar(self):
        self.ensure_one()
        documento = self.move_id or self.sale_order_id
        try:
            telefono = normalizar_telefono(self.telefono)
        except ErrorValidacion as error:
            raise UserError(str(error)) from error
        proveedor = self.env["payment.provider"].sudo()._cd_proveedor_activo(documento.company_id, obligatorio=True)
        saldo = documento._cd_saldo_por_cobrar()
        if saldo <= 0:
            raise UserError("No hay saldo por cobrar.")
        cobro = self.env["cobro_directo.cobro"].sudo()._cd_crear(
            proveedor, monto=saldo, origen="factura" if self.move_id else "pedido",
            partner=documento.partner_id, move=self.move_id or None, order=self.sale_order_id or None,
            tipo="push", telefono=telefono)
        cobro._cd_mensaje_documento(
            f"📱 Cobro CoDi enviado al celular …{telefono[-4:]} por {formato_pesos(a_centavos(saldo))}.")
        return cobro._cd_accion_ver()


class CobroDirectoEnviarWhatsapp(models.TransientModel):
    """Arma un link de wa.me con el mensaje y la liga de pago (no usa la API de WhatsApp)."""
    _name = "cobro_directo.enviar_whatsapp"
    _description = "Enviar liga de pago CoDi por WhatsApp"

    move_id = fields.Many2one("account.move", readonly=True)
    sale_order_id = fields.Many2one("sale.order", readonly=True)
    telefono = fields.Char("WhatsApp del cliente",
                           help="Opcional. Si lo dejas vacío, WhatsApp te deja elegir el contacto.")
    mensaje = fields.Text("Mensaje", required=True)
    url_pago = fields.Char("Liga de pago", readonly=True)

    @api.model
    def default_get(self, campos):
        valores = super().default_get(campos)
        documento = _documento_de_contexto(self.env)
        if not documento:
            return valores
        url = documento._cd_url_pago()
        saldo = formato_pesos(a_centavos(documento._cd_saldo_por_cobrar()))
        nombre = (documento.partner_id.name or "").split(" ")[0]
        tipo = "factura" if documento._name == "account.move" else "pedido"
        valores.update({
            "move_id": documento.id if documento._name == "account.move" else False,
            "sale_order_id": documento.id if documento._name == "sale.order" else False,
            "telefono": documento.partner_id.phone or False,
            "url_pago": url,
            "mensaje": (
                f"Hola{' ' + nombre if nombre else ''}, te compartimos tu {tipo} {documento.name} de "
                f"{documento.company_id.name} por {saldo}.\n\n"
                f"Puedes pagarla con CoDi desde la app de tu banco, sin comisiones, aquí:\n{url}\n\n¡Gracias!"
            ),
        })
        return valores

    def _url_whatsapp(self):
        self.ensure_one()
        numero = ""
        if self.telefono:
            digitos = re.sub(r"\D", "", self.telefono)
            try:
                numero = "52" + normalizar_telefono(digitos)
            except ErrorValidacion as error:
                raise UserError(f"El WhatsApp no es válido: {error}") from error
        return f"https://wa.me/{numero}?text={quote(self.mensaje)}"

    def action_abrir_whatsapp(self):
        self.ensure_one()
        url = self._url_whatsapp()
        documento = self.move_id or self.sale_order_id
        documento.message_post(body="💬 Se compartió la liga de pago CoDi por WhatsApp.")
        return {"type": "ir.actions.act_url", "url": url, "target": "new"}
