import logging

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.urls import urljoin

from .. import cifrado
from ..cobro_motor import (
    ClientePey,
    ClienteSimulado,
    ErrorCobro,
    ProcesadorWebhook,
    a_centavos,
    formato_pesos,
    generar_secreto,
)
from ..const import CODIGO, CODIGO_METODO, RUTA_WEBHOOK

_logger = logging.getLogger(__name__)


class PaymentProvider(models.Model):
    _inherit = "payment.provider"

    code = fields.Selection(
        selection_add=[(CODIGO, "CoDi (Cobro Directo)")],
        ondelete={CODIGO: "set default"},
    )

    # --- Secretos: solo se guardan cifrados y solo los ven los administradores ---
    cd_llave_cifrada = fields.Char(copy=False, readonly=True, groups="base.group_system")
    cd_secreto_cifrado = fields.Char(copy=False, readonly=True, groups="base.group_system")
    # True si el secreto lo generó Odoo para simular (no sirve para los webhooks reales de pey)
    cd_secreto_simulado = fields.Boolean(copy=False, readonly=True, groups="base.group_system")
    cd_llave_api = fields.Char(
        string="Llave de la API de pey",
        help="Se crea en el portal de pey (Desarrolladores → Crear API Key). "
             "Se guarda cifrada y nunca se vuelve a mostrar.",
        compute="_compute_cd_campos_vacios", inverse="_inverse_cd_llave_api",
        copy=False, groups="base.group_system",
    )
    cd_secreto_webhook = fields.Char(
        string="Secreto del webhook",
        help="Se muestra una sola vez al crear el webhook en el portal de pey (empieza con whsec_). "
             "Se guarda cifrado y nunca se vuelve a mostrar.",
        compute="_compute_cd_campos_vacios", inverse="_inverse_cd_secreto_webhook",
        copy=False, groups="base.group_system",
    )
    cd_llave_resumen = fields.Char(string="Llave guardada", compute="_compute_cd_resumenes",
                                   groups="base.group_system")
    cd_secreto_resumen = fields.Char(string="Secreto guardado", compute="_compute_cd_resumenes",
                                     groups="base.group_system")
    cd_clave_origen = fields.Selection(
        string="Cifrado",
        selection=[
            ("variable", "Con clave maestra del servidor (recomendado)"),
            ("base_de_datos", "Con clave derivada de la base de datos (configura COBRO_DIRECTO_CLAVE_MAESTRA)"),
        ],
        compute="_compute_cd_clave_origen",
    )

    # --- Configuración ---
    cd_url_webhook = fields.Char(
        string="URL del webhook",
        help="Copia esta dirección en el portal de pey al crear el webhook. Debe ser https.",
        compute="_compute_cd_url_webhook",
    )
    cd_cuenta_bancaria_id = fields.Char(
        string="Cuenta bancaria en pey",
        help="Opcional. ID (ULID) de una cuenta registrada en pey con estado ACTIVE. "
             "Si lo dejas vacío, el dinero llega a la cuenta ligada a la llave.",
    )
    cd_minutos_vigencia = fields.Integer(
        string="Vigencia del QR en pantalla (minutos)", default=15,
        help="Para facturas, pedidos y punto de venta. Mínimo 6 minutos (regla de CoDi).",
    )
    cd_dias_vigencia_factura = fields.Integer(
        string="Vigencia del QR impreso (días)", default=7,
        help="Para el QR que va en el PDF y en el correo de la factura.",
    )
    cd_qr_en_facturas = fields.Boolean(
        string="QR en el PDF y el correo de la factura", default=True,
        help="Al publicar o enviar una factura se prepara un QR de CoDi que dura los días indicados.",
    )
    cd_monto_maximo = fields.Monetary(
        string="Tope por cobro real", currency_field="main_currency_id", default=0.01,
        help="Seguro para pruebas con dinero real: en producción no se crea ningún cobro mayor a este "
             "monto. Déjalo en $0.01 mientras pruebas; ponlo en 0 para quitar el tope.",
    )
    cd_whatsapp_pedidos = fields.Char(
        "WhatsApp del negocio para pedidos",
        help="Al pagar un pedido en línea (por ejemplo, desde el celular con el QR del mostrador), el "
             "cliente ve un botón para avisarle por WhatsApp a este número, con una liga para comprobar "
             "el pago. Vacío: no aparece el botón.",
    )

    # ------------------------------------------------------------ cómputos
    def _compute_cd_campos_vacios(self):
        # Los secretos nunca se regresan a la pantalla
        self.cd_llave_api = False
        self.cd_secreto_webhook = False

    def _inverse_cd_llave_api(self):
        for proveedor in self:
            if proveedor.cd_llave_api:
                proveedor.sudo().cd_llave_cifrada = cifrado.cifrar(self.env, proveedor.cd_llave_api.strip())

    def _inverse_cd_secreto_webhook(self):
        for proveedor in self:
            if proveedor.cd_secreto_webhook:
                secreto = proveedor.cd_secreto_webhook.strip()
                if not secreto.startswith("whsec_"):
                    raise ValidationError("El secreto del webhook de pey empieza con «whsec_».")
                proveedor.sudo().write({"cd_secreto_cifrado": cifrado.cifrar(self.env, secreto),
                                        "cd_secreto_simulado": False})

    @api.depends("cd_llave_cifrada", "cd_secreto_cifrado", "cd_secreto_simulado")
    def _compute_cd_resumenes(self):
        for proveedor in self:
            proveedor.cd_llave_resumen = proveedor._cd_resumen(proveedor.sudo().cd_llave_cifrada)
            if proveedor.sudo().cd_secreto_simulado:
                proveedor.cd_secreto_resumen = "Solo de simulación: pega el secreto real de pey para producción"
            else:
                proveedor.cd_secreto_resumen = proveedor._cd_resumen(proveedor.sudo().cd_secreto_cifrado)

    def _cd_resumen(self, valor_cifrado):
        if not valor_cifrado:
            return "Sin capturar"
        try:
            texto = cifrado.descifrar(self.env, valor_cifrado)
        except UserError:
            return "No se puede leer: vuelve a capturarlo"
        return f"Guardado y cifrado (termina en …{texto[-4:]})"

    def _compute_cd_clave_origen(self):
        self.cd_clave_origen = cifrado.origen_clave()

    def _compute_cd_url_webhook(self):
        for proveedor in self:
            proveedor.cd_url_webhook = urljoin(proveedor.get_base_url(), RUTA_WEBHOOK)

    def _compute_feature_support_fields(self):
        super()._compute_feature_support_fields()
        self.filtered(lambda p: p.code == CODIGO).update({
            "support_express_checkout": False,
            "support_manual_capture": False,
            "support_refund": "none",
            "support_tokenization": False,
        })

    def _get_redirect_form_view(self, is_validation=False):
        """Pago en línea de Odoo (portal, pedido desde el celular): lleva al cliente a la página del QR."""
        if self.code == CODIGO and not is_validation:
            return self.env.ref("cobro_directo.formulario_pago_en_linea")
        return super()._get_redirect_form_view(is_validation=is_validation)

    def _get_supported_currencies(self):
        if self.code != CODIGO:
            return super()._get_supported_currencies()
        return self.env.ref("base.MXN")

    def _get_default_payment_method_codes(self):
        self.ensure_one()
        if self.code != CODIGO:
            return super()._get_default_payment_method_codes()
        return {CODIGO_METODO}

    # ------------------------------------------------------------ reglas
    @api.constrains("state", "code")
    def _check_cd_produccion_con_llaves(self):
        for proveedor in self.sudo():
            if proveedor.code == CODIGO and proveedor.state == "enabled":
                if (not proveedor.cd_llave_cifrada or not proveedor.cd_secreto_cifrado
                        or proveedor.cd_secreto_simulado):
                    raise ValidationError(
                        "Para cobrar en producción captura la llave de la API de pey y el secreto "
                        "del webhook que te dio pey (el de simulación no sirve). Mientras tanto usa el "
                        "modo de prueba (simulación)."
                    )

    @api.constrains("cd_minutos_vigencia", "cd_dias_vigencia_factura", "cd_monto_maximo")
    def _check_cd_vigencias(self):
        for proveedor in self:
            if proveedor.code != CODIGO:
                continue
            if proveedor.cd_minutos_vigencia < 6:
                raise ValidationError("La vigencia mínima de un QR de CoDi es de 6 minutos.")
            if proveedor.cd_dias_vigencia_factura < 1:
                raise ValidationError("El QR impreso debe durar al menos 1 día.")
            if proveedor.cd_monto_maximo < 0:
                raise ValidationError("El tope por cobro no puede ser negativo.")

    # ------------------------------------------------------------ uso interno
    @api.model
    def _cd_proveedor_activo(self, company=None, obligatorio=False):
        """El proveedor CoDi activo (modo de prueba o habilitado) de la empresa."""
        dominio = [("code", "=", CODIGO), ("state", "in", ("enabled", "test"))]
        if company:
            dominio.append(("company_id", "=", company.id))
        proveedor = self.sudo().search(dominio, limit=1)
        if not proveedor and obligatorio:
            raise UserError(
                "Activa el proveedor de pago CoDi en Contabilidad → Configuración → Proveedores de pago "
                "(modo de prueba para simular, o habilitado para cobrar de verdad).")
        return proveedor

    def _cd_procesador(self):
        """Procesador del motor, con la base de datos de Odoo como almacén de avisos."""
        self.ensure_one()
        from .almacen import AlmacenOdoo

        simulacion = self._cd_es_simulacion()
        Cobro = self.env["cobro_directo.cobro"].sudo()

        def aplicar(evento, transaccion):
            # En un savepoint: si algo falla a medias, se deshace todo y pey reintenta
            with self.env.cr.savepoint():
                Cobro._cd_recibir_evento(evento, transaccion)

        return ProcesadorWebhook(
            self._cd_secreto(), AlmacenOdoo(self.env), aplicar,
            cliente=None if simulacion else self._cd_cliente(),
            confirmar_con_api=not simulacion,
        )

    def write(self, vals):
        resultado = super().write(vals)
        if vals.get("state") == "test":
            for proveedor in self.filtered(lambda p: p.code == CODIGO):
                proveedor._cd_secreto()  # deja listo el secreto para simular pagos
        return resultado

    def _cd_es_simulacion(self):
        """Modo de prueba = simulación: no se llama a pey ni se mueve dinero."""
        self.ensure_one()
        return self.state == "test"

    def _cd_llave(self):
        self.ensure_one()
        return cifrado.descifrar(self.env, self.sudo().cd_llave_cifrada)

    def _cd_secreto(self):
        """Secreto del webhook. En simulación, si no hay uno, se genera y se guarda (cifrado)."""
        self.ensure_one()
        secreto = cifrado.descifrar(self.env, self.sudo().cd_secreto_cifrado)
        if not secreto and self._cd_es_simulacion():
            secreto = generar_secreto()
            self.sudo().write({"cd_secreto_cifrado": cifrado.cifrar(self.env, secreto),
                               "cd_secreto_simulado": True})
        return secreto

    def _cd_cliente(self):
        """Cliente del motor: simulado en modo de prueba, real en producción."""
        self.ensure_one()
        if self._cd_es_simulacion():
            return ClienteSimulado()
        if self.state != "enabled":
            raise UserError("El proveedor de pago CoDi está desactivado.")
        llave = self._cd_llave()
        if not llave:
            raise UserError("Falta la llave de la API de pey en el proveedor de pago CoDi.")
        return ClientePey(llave)

    def _cd_validar_monto(self, monto_centavos):
        """En producción no deja crear cobros mayores al tope (seguro para pruebas con dinero real)."""
        self.ensure_one()
        if self.state == "enabled" and self.cd_monto_maximo:
            tope = a_centavos(self.cd_monto_maximo)
            if monto_centavos > tope:
                raise UserError(
                    f"Por seguridad, el tope de cobros reales está en {formato_pesos(tope)} y este cobro "
                    f"es de {formato_pesos(monto_centavos)}. Cámbialo en Configuración → Proveedores "
                    "de pago → CoDi → «Tope por cobro real»."
                )

    def _cd_expiracion_segundos(self):
        self.ensure_one()
        return max(self.cd_minutos_vigencia, 6) * 60

    # ------------------------------------------------------------ botones
    def action_cd_probar_conexion(self):
        self.ensure_one()
        if self._cd_es_simulacion():
            return self._cd_aviso(
                "Modo de prueba", "En modo de prueba no se llama a pey. Cambia a «Habilitado» para "
                "probar la conexión real.", "info")
        try:
            transacciones = self._cd_cliente().transacciones_recientes(max_paginas=1)
        except ErrorCobro as error:
            raise UserError(f"No se pudo conectar con pey: {error}") from error
        return self._cd_aviso(
            "Conexión correcta", f"pey respondió bien. Transacciones recientes: {len(transacciones)}.",
            "success")

    @staticmethod
    def _cd_aviso(titulo, mensaje, tipo):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": titulo, "message": mensaje, "type": tipo, "sticky": False},
        }
