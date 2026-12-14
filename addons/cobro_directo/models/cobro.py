"""Cobro CoDi: un QR o un cobro al celular ligado a una factura, pedido o venta de mostrador.

Cada pago que avisa pey (cobro_directo.pago) se convierte en una transacción de pago de Odoo y en
un pago contable conciliado con el documento. Casos especiales que se manejan solos:

- Pago exacto a tiempo → la transacción del cobro se confirma; Odoo crea el pago y concilia.
- Monto distinto → la transacción queda en error; se registra el dinero que sí llegó (conciliación
  parcial o con saldo a favor) y se crea una actividad para revisarlo.
- Pago después de vencer → se aplica igual (el dinero sí llegó) y se avisa en el historial.
- Pago duplicado (el QR se pagó dos veces) → se registra como saldo a favor del cliente y se crea
  una actividad para devolverlo o aplicarlo.
"""
import base64
import json
import logging
import secrets
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.urls import urljoin

from ..cobro_motor import (
    TIPO_PAGO_PUSH,
    TIPO_PAGO_QR,
    ComparacionMonto,
    ErrorCobro,
    EventoPago,
    ResultadoIncierto,
    a_centavos,
    a_pesos,
    comparar_montos,
    formato_pesos,
)
from ..cobro_motor.qr import qr_png
from ..cobro_motor.validaciones import num_ref_desde_id
from ..const import CODIGO

_logger = logging.getLogger(__name__)

ESTADOS = [
    ("pendiente", "Pendiente"),
    ("pagado", "Pagado"),
    ("vencido", "Vencido"),
    ("monto_distinto", "Monto distinto"),
    ("cancelado", "Cancelado"),
    ("error", "Error"),
]


class CobroDirectoCobro(models.Model):
    _name = "cobro_directo.cobro"
    _description = "Cobro CoDi"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char("Folio", readonly=True, default="Nuevo", copy=False)
    tipo = fields.Selection([("qr", "QR en pantalla"), ("push", "Cobro al celular")],
                            required=True, default="qr", readonly=True)
    origen = fields.Selection([("factura", "Factura"), ("pedido", "Pedido de venta"),
                               ("pos", "Punto de venta"), ("portal", "Liga de pago"),
                               ("impreso", "Factura impresa o correo"),
                               ("en_linea", "Pago en línea (pedido desde el celular, portal)")],
                              readonly=True)
    estado = fields.Selection(ESTADOS, default="pendiente", required=True, readonly=True,
                              tracking=True, index=True)
    simulado = fields.Boolean("Simulado", readonly=True,
                              help="Creado en modo de prueba: no existe en pey y no mueve dinero.")
    provider_id = fields.Many2one("payment.provider", "Proveedor", required=True, readonly=True,
                                  ondelete="restrict")
    transaction_id = fields.Many2one("payment.transaction", "Transacción", readonly=True,
                                     ondelete="set null", index=True)
    move_id = fields.Many2one("account.move", "Factura", readonly=True, index=True, ondelete="set null")
    sale_order_id = fields.Many2one("sale.order", "Pedido", readonly=True, index=True, ondelete="set null")
    partner_id = fields.Many2one("res.partner", "Cliente", readonly=True)
    company_id = fields.Many2one("res.company", "Empresa", required=True, readonly=True,
                                 default=lambda self: self.env.company)
    currency_id = fields.Many2one("res.currency", "Moneda", required=True, readonly=True,
                                  default=lambda self: self.env.ref("base.MXN"))
    monto = fields.Monetary("Monto", required=True, readonly=True)
    monto_recibido = fields.Monetary("Recibido", compute="_compute_pagos", store=True)
    pagos_count = fields.Integer("Pagos", compute="_compute_pagos", store=True)
    concepto = fields.Char("Concepto", readonly=True)
    num_ref = fields.Char("Referencia numérica", readonly=True)
    vence_el = fields.Datetime("Vence", readonly=True, index=True)
    idc = fields.Char("IDC del QR", readonly=True, index=True, copy=False,
                      help="Identificador del QR asignado por Banxico.")
    pey_transaction_id = fields.Char("Transacción en pey", readonly=True, index=True, copy=False,
                                     help="Para cobros al celular: el ID de la transacción en pey.")
    codi_folio = fields.Char("Folio CoDi", readonly=True, help="Folio de Banxico del cobro al celular.")
    telefono = fields.Char("Celular", readonly=True)
    qr_string = fields.Char("Contenido del QR", readonly=True, copy=False)
    qr_imagen = fields.Binary("QR", compute="_compute_qr_imagen")
    pago_ids = fields.One2many("cobro_directo.pago", "cobro_id", "Pagos recibidos", readonly=True)
    ultimo_error = fields.Char("Último error", readonly=True)
    ultima_revision = fields.Datetime("Última revisión con pey", readonly=True)
    access_token = fields.Char(copy=False, readonly=True, groups="base.group_system")
    documento = fields.Char("Documento", compute="_compute_documento")

    # ----------------------------------------------------------- cómputos
    @api.depends("pago_ids.monto")
    def _compute_pagos(self):
        for cobro in self:
            cobro.monto_recibido = sum(cobro.pago_ids.mapped("monto"))
            cobro.pagos_count = len(cobro.pago_ids)

    @api.depends("qr_string")
    def _compute_qr_imagen(self):
        for cobro in self:
            cobro.qr_imagen = base64.b64encode(qr_png(cobro.qr_string)) if cobro.qr_string else False

    @api.depends("move_id", "sale_order_id")
    def _compute_documento(self):
        for cobro in self:
            documento = cobro.move_id or cobro.sale_order_id
            cobro.documento = documento.display_name if documento else ""

    def _documento(self):
        self.ensure_one()
        return self.move_id or self.sale_order_id

    def _cd_reusable(self, monto, vigente_hasta=None):
        """QR pendiente del mismo monto que todavía sirve (para no crear uno nuevo en cada clic).

        vigente_hasta: segundos que todavía debe durar (por ejemplo, días para el QR impreso).
        """
        margen = fields.Datetime.now() + timedelta(seconds=vigente_hasta or 60)
        return self.filtered(
            lambda c: c.estado == "pendiente" and c.tipo == "qr" and c.qr_string and c.vence_el
            and c.vence_el > margen
            and c.currency_id.compare_amounts(c.monto, monto) == 0
            and c.simulado == c.provider_id._cd_es_simulacion()
        )[:1]

    # ----------------------------------------------------------- crear
    @api.model
    def _cd_crear(self, proveedor, *, monto, origen, partner, move=None, order=None, tipo="qr",
                  telefono=None, vigencia_segundos=None, concepto=None, con_transaccion=True,
                  company=None, nombre_doc=None, valores_extra=None, transaccion=None):
        """Crea el cobro en pey (o simulado) y, para facturas y pedidos, su transacción de pago.

        En el punto de venta (con_transaccion=False) no se crea transacción: la venta registra su
        propio pago al cerrar la caja y crear otro contaría el dinero dos veces.
        En el pago en línea de Odoo (`transaccion`), la transacción ya existe: el cobro se liga a ella.
        """
        proveedor.ensure_one()
        if proveedor.code != CODIGO or proveedor.state not in ("enabled", "test"):
            raise UserError("Activa el proveedor de pago CoDi (modo de prueba o habilitado).")
        documento = move or order
        moneda = documento.currency_id if documento else self.env.ref("base.MXN")
        if moneda != self.env.ref("base.MXN"):
            raise UserError("CoDi solo cobra en pesos mexicanos (MXN).")
        centavos = a_centavos(monto)
        if centavos <= 0:
            raise UserError("No hay saldo por cobrar.")
        proveedor._cd_validar_monto(centavos)
        if proveedor._cd_es_simulacion():
            proveedor._cd_secreto()  # el secreto de simulación debe existir antes de simular el pago

        vigencia = vigencia_segundos or proveedor._cd_expiracion_segundos()
        transaccion = transaccion or self.env["payment.transaction"]
        if con_transaccion and not transaccion:
            transaccion = self._cd_crear_transaccion(proveedor, a_pesos(centavos), partner, move, order)
        nombre_doc = nombre_doc or (documento.name if documento else "")
        cobro = self.create({
            "name": self.env["ir.sequence"].next_by_code("cobro_directo.cobro") or "Nuevo",
            "tipo": tipo,
            "origen": origen,
            "simulado": proveedor._cd_es_simulacion(),
            "provider_id": proveedor.id,
            "transaction_id": transaccion.id,
            "move_id": move.id if move else False,
            "sale_order_id": order.id if order else False,
            "partner_id": partner.id if partner else False,
            "company_id": (company or (documento.company_id if documento else self.env.company)).id,
            "monto": float(a_pesos(centavos)),
            "telefono": telefono or False,
            **(valores_extra or {}),
        })
        cobro._cd_token()  # el correo y el PDF solo lo leen (se imprimen en modo de solo lectura)
        cobro.concepto = (concepto or f"{cobro.company_id.name} {nombre_doc}").strip()
        cobro.num_ref = num_ref_desde_id(documento.id if documento else cobro.id)
        metadata = {"cobro": cobro.name}
        if transaccion:
            metadata["referencia"] = transaccion.reference
        if nombre_doc:
            metadata["documento"] = nombre_doc

        cobro.vence_el = fields.Datetime.now() + timedelta(seconds=vigencia)
        cliente = proveedor._cd_cliente()
        cuenta = proveedor.cd_cuenta_bancaria_id or None
        try:
            if tipo == "qr":
                qr = cliente.crear_qr(centavos, concepto=cobro.concepto, expiracion=vigencia,
                                      num_ref=cobro.num_ref, metadata=metadata, cuenta_bancaria_id=cuenta)
                cobro.write({"idc": qr.idc, "qr_string": qr.qr_string})
                if transaccion:
                    transaccion.provider_reference = qr.idc
            else:
                push = cliente.crear_push(centavos, telefono, concepto=cobro.concepto, expiracion=vigencia,
                                          num_ref=cobro.num_ref, metadata=metadata, cuenta_bancaria_id=cuenta)
                cobro.write({"pey_transaction_id": push.transaction_id, "codi_folio": push.codi_id})
                if transaccion:
                    transaccion.provider_reference = push.transaction_id
        except ResultadoIncierto as error:
            # El cobro pudo haberse creado en pey: no se borra nada, se deja para conciliar
            mensaje = ("pey no respondió a tiempo; el cobro pudo haberse creado. "
                       "Se revisará solo en unos minutos.")
            cobro.write({"estado": "error", "ultimo_error": mensaje})
            if transaccion:
                transaccion._set_error(mensaje)
            _logger.warning("Cobro %s con resultado incierto: %s", cobro.name, error)
            return cobro
        except ErrorCobro as error:
            raise UserError(str(error)) from error

        # El QR impreso dura días: su transacción se queda en borrador para no esconder el botón
        # «Pagar ahora» del portal de Odoo (que se oculta si hay transacciones pendientes)
        if transaccion and origen != "impreso":
            transaccion._set_pending()
        cobro._cd_mensaje_documento(
            f"Cobro CoDi {cobro.name} creado por {formato_pesos(centavos)}"
            f"{' (simulado)' if cobro.simulado else ''}."
        )
        return cobro

    @api.model
    def _cd_crear_transaccion(self, proveedor, monto, partner, move=None, order=None, prefijo=None,
                              referencia_pey=None):
        metodo = proveedor.payment_method_ids.filtered(lambda m: m.code == "codi")[:1] \
            or proveedor.payment_method_ids[:1]
        Transaccion = self.env["payment.transaction"].sudo()
        documento = move or order
        valores = {
            "provider_id": proveedor.id,
            "payment_method_id": metodo.id,
            "reference": Transaccion._compute_reference(
                CODIGO, prefix=prefijo or (documento.name if documento else None)),
            "amount": float(monto),
            "currency_id": self.env.ref("base.MXN").id,
            "partner_id": (partner or (documento.partner_id if documento else self.env.company.partner_id)).id,
            "operation": "online_direct",
        }
        if referencia_pey:
            valores["provider_reference"] = referencia_pey
        if move:
            valores["invoice_ids"] = [Command.set(move.ids)]
        if order:
            valores["sale_order_ids"] = [Command.set(order.ids)]
        return Transaccion.create(valores)

    # ----------------------------------------------------------- recibir pagos
    @api.model
    def _cd_buscar_por_evento(self, evento):
        dominio = [("idc", "=", evento.idc)] if evento.es_qr and evento.idc else \
                  [("pey_transaction_id", "=", evento.transaction_id)]
        cobro = self.sudo().search(dominio, limit=1)
        if not cobro and evento.metadata_externa.get("cobro"):
            cobro = self.sudo().search([("name", "=", evento.metadata_externa["cobro"])], limit=1)
        return cobro

    @api.model
    def _cd_recibir_evento(self, evento, transaccion_pey=None, origen_aviso="webhook"):
        """Punto de entrada desde el webhook (o la conciliación): aplica el pago a su cobro."""
        cobro = self._cd_buscar_por_evento(evento)
        proveedor = cobro.provider_id if cobro else self.env["payment.provider"].sudo().search(
            [("code", "=", CODIGO)], limit=1)
        if cobro and cobro.simulado != proveedor._cd_es_simulacion():
            # Nunca se mezclan: en modo de prueba solo se pagan cobros simulados y en producción solo reales
            _logger.warning("Aviso %s ignorado: el cobro %s es %s y el proveedor está en otro modo.",
                          evento.webhook_id, cobro.name, "simulado" if cobro.simulado else "real")
            cobro = self.browse()
        if not cobro:
            self.env["cobro_directo.pago"].sudo().create(
                self._cd_valores_pago(evento, origen_aviso) | {"resultado": "sin_cobro"})
            _logger.warning("Pago %s sin cobro en Odoo (IDC %s).", evento.transaction_id, evento.idc)
            return self.env["cobro_directo.pago"]
        return cobro.sudo()._cd_aplicar_pago(evento, transaccion_pey, origen_aviso)

    @api.model
    def _cd_valores_pago(self, evento, origen_aviso):
        return {
            "pey_transaction_id": evento.transaction_id,
            "monto": float(a_pesos(evento.monto_centavos)),
            "pagado_el": evento.pagado_en.replace(tzinfo=None) if evento.pagado_en else fields.Datetime.now(),
            "clave_rastreo": evento.clave_rastreo or False,
            "webhook_id": evento.webhook_id or False,
            "origen_aviso": origen_aviso,
            "crudo": json.dumps(evento.crudo, ensure_ascii=False) if evento.crudo else False,
        }

    def _cd_aplicar_pago(self, evento, transaccion_pey=None, origen_aviso="webhook"):
        self.ensure_one()
        # Se crea primero: el índice único por transactionId frena cualquier pago repetido
        pago = self.env["cobro_directo.pago"].create(
            self._cd_valores_pago(evento, origen_aviso) | {"cobro_id": self.id, "resultado": "aplicado"})

        recibido = evento.monto_centavos
        esperado = a_centavos(self.monto)
        comparacion = comparar_montos(esperado, recibido)
        if not self.transaction_id:
            self._cd_aplicar_pago_sin_transaccion(pago, recibido, esperado, comparacion)
            self._cd_al_cambiar_estado()
            return pago
        transaccion = self.transaction_id
        datos_pago = {
            "reference": transaccion.reference,
            "amount": float(a_pesos(recibido)),
            "currency": "MXN",
            "pey_transaction_id": evento.transaction_id,
        }

        if (self.estado == "pendiente" and transaccion.state in ("draft", "pending")
                and comparacion == ComparacionMonto.EXACTO and not self._cd_documento_pagado()):
            transaccion._process(CODIGO, datos_pago)
            transaccion._post_process()
            pago.transaction_id = transaccion
            self.estado = "pagado"
            self._cd_mensaje_documento(
                f"✅ Pagado con CoDi: {formato_pesos(recibido)} (cobro {self.name}"
                f"{', clave de rastreo ' + evento.clave_rastreo if evento.clave_rastreo else ''}).")
            self._cd_al_cambiar_estado()
            return pago

        # --- Casos especiales: el dinero llegó, pero no como se esperaba ---
        if self.estado == "pagado" or self._cd_documento_pagado():
            resultado = "duplicado"
        elif comparacion != ComparacionMonto.EXACTO:
            resultado = "monto_distinto"
        else:
            resultado = "tardio"

        if transaccion.state in ("draft", "pending"):
            if resultado == "monto_distinto":
                transaccion._set_error(
                    f"Monto distinto: se esperaba {formato_pesos(esperado)} y llegó {formato_pesos(recibido)}.")
            else:
                transaccion._set_canceled(state_message="Reemplazada por el pago recibido.")
        extra = self._cd_crear_transaccion(
            self.provider_id, a_pesos(recibido), self.partner_id, self.move_id or None,
            self.sale_order_id or None, prefijo=transaccion.reference, referencia_pey=evento.transaction_id)
        extra._set_done(state_message=f"Pago CoDi recibido ({dict(pago._fields['resultado'].selection)[resultado]}).")
        extra._post_process()
        pago.write({"resultado": resultado, "transaction_id": extra.id})

        if resultado == "monto_distinto":
            self.estado = "monto_distinto"
            diferencia = recibido - esperado
            detalle = (f"faltan {formato_pesos(-diferencia)}" if diferencia < 0
                       else f"sobran {formato_pesos(diferencia)} (quedan como saldo a favor)")
            self._cd_actividad(
                "Revisar pago CoDi con monto distinto",
                f"Se esperaba {formato_pesos(esperado)} y llegó {formato_pesos(recibido)}: {detalle}. "
                "El dinero recibido ya está registrado y conciliado hasta donde alcanzó.")
            self._cd_mensaje_documento(
                f"⚠️ Pago CoDi con monto distinto: se esperaba {formato_pesos(esperado)} "
                f"y llegó {formato_pesos(recibido)}.")
        elif resultado == "duplicado":
            self._cd_actividad(
                "Pago CoDi duplicado: devolver o aplicar",
                f"El cliente pagó otra vez {formato_pesos(recibido)} (cobro {self.name}). "
                "Quedó como saldo a favor del cliente: devuélvelo o aplícalo a otra factura.")
            self._cd_mensaje_documento(
                f"⚠️ Pago CoDi duplicado de {formato_pesos(recibido)}: quedó como saldo a favor.")
        else:
            self.estado = "pagado"
            self._cd_mensaje_documento(
                f"✅ Pagado con CoDi después de vencer el QR: {formato_pesos(recibido)} (cobro {self.name}).")
        self._cd_al_cambiar_estado()
        return pago

    def _cd_aplicar_pago_sin_transaccion(self, pago, recibido, esperado, comparacion):
        """Cobros del punto de venta: el pago contable lo hace la venta al cerrar la caja."""
        self.ensure_one()
        if self.estado == "pendiente" and comparacion == ComparacionMonto.EXACTO:
            self.estado = "pagado"
            self._cd_mensaje_documento(f"✅ Pagado con CoDi: {formato_pesos(recibido)} (cobro {self.name}).")
            return
        if self.estado == "pendiente":
            pago.resultado = "monto_distinto"
            self.estado = "monto_distinto"
            self._cd_actividad(
                "Revisar pago CoDi con monto distinto (punto de venta)",
                f"Se esperaba {formato_pesos(esperado)} y llegó {formato_pesos(recibido)}. La venta no se "
                "validó sola: revisa con el cliente y devuelve o cobra la diferencia.")
        else:
            pago.resultado = "duplicado" if self.estado == "pagado" else "tardio"
            self._cd_actividad(
                "Pago CoDi fuera de tiempo (punto de venta)",
                f"Llegó un pago de {formato_pesos(recibido)} al cobro {self.name}, que ya estaba "
                f"«{dict(self._fields['estado'].selection)[self.estado]}». Revisa si hay que devolverlo.")
        self._cd_mensaje_documento(
            f"⚠️ Pago CoDi de {formato_pesos(recibido)} que no se aplicó solo (cobro {self.name}).")

    def _cd_al_cambiar_estado(self):
        """Gancho para avisar a otras pantallas (el módulo del punto de venta lo usa)."""

    def _cd_documento_pagado(self):
        self.ensure_one()
        if self.move_id:
            return self.move_id.payment_state in ("paid", "in_payment")
        if self.sale_order_id:
            return self.sale_order_id.amount_paid >= self.sale_order_id.amount_total > 0
        return False

    # ----------------------------------------------------------- vencer y conciliar
    def _cd_marcar_vencido(self):
        for cobro in self.filtered(lambda c: c.estado == "pendiente"):
            cobro.estado = "vencido"
            if cobro.transaction_id.state in ("draft", "pending"):
                cobro.transaction_id._set_canceled(state_message="El cobro CoDi venció sin pago.")
            cobro._cd_mensaje_documento(f"El cobro CoDi {cobro.name} venció sin pago.")
            cobro._cd_al_cambiar_estado()

    def _cd_conciliar_con_pey(self):
        """Pregunta a pey por pagos que no llegaron por webhook (por ejemplo, si el túnel se cayó)."""
        self.ensure_one()
        if self.simulado or self.provider_id.state != "enabled":
            return 0
        self.ultima_revision = fields.Datetime.now()
        cliente = self.provider_id._cd_cliente()
        if self.tipo == "qr" and self.idc:
            transacciones = cliente.transacciones_de_qr(self.idc)
        elif self.pey_transaction_id:
            transacciones = [cliente.consultar_transaccion(self.pey_transaction_id)]
        else:
            # Resultado incierto al crearlo (no sabemos su IDC): se busca por folio en lo reciente
            transacciones = [t for t in cliente.transacciones_recientes(max_paginas=2)
                             if t.metadata_externa.get("cobro") == self.name]
            if self.tipo == "push" and transacciones:
                self.write({"pey_transaction_id": transacciones[0].id, "ultimo_error": False})
        aplicados = 0
        ya = set(self.env["cobro_directo.pago"].sudo().search(
            [("pey_transaction_id", "in", [t.id for t in transacciones])]).mapped("pey_transaction_id"))
        for transaccion in transacciones:
            if not transaccion.pagada or transaccion.id in ya:
                continue
            evento = EventoPago(
                webhook_id="", tipo=TIPO_PAGO_QR if self.tipo == "qr" else TIPO_PAGO_PUSH,
                transaction_id=transaccion.id, monto_centavos=transaccion.monto_centavos,
                idc=self.idc or "", pagado_en=transaccion.pagada_en,
                metadata_externa=transaccion.metadata_externa, clave_rastreo=transaccion.clave_rastreo,
            )
            self._cd_aplicar_pago(evento, transaccion, origen_aviso="conciliacion")
            aplicados += 1
        return aplicados

    def _cd_toca_revisar(self, ahora):
        """Cada 2 minutos la primera media hora; después cada 30 (para no topar el límite de pey)."""
        self.ensure_one()
        if self.simulado or not self.create_date:
            return False
        edad = ahora - self.create_date
        if edad < timedelta(minutes=1):
            return False
        intervalo = timedelta(minutes=2) if edad < timedelta(minutes=30) else timedelta(minutes=30)
        return not self.ultima_revision or self.ultima_revision <= ahora - intervalo

    @api.model
    def _cron_revisar_cobros(self):
        """Cada pocos minutos: rescata pagos sin webhook y marca los cobros vencidos."""
        ahora = fields.Datetime.now()
        for cobro in self.search([("estado", "in", ("pendiente", "error"))]):
            try:
                with self.env.cr.savepoint():
                    if cobro._cd_toca_revisar(ahora):
                        cobro._cd_conciliar_con_pey()
                    if cobro.estado == "pendiente" and cobro.vence_el and cobro.vence_el <= ahora:
                        cobro._cd_marcar_vencido()
                    elif (cobro.estado == "error" and cobro.vence_el
                          and cobro.vence_el <= ahora - timedelta(minutes=10)):
                        cobro.estado = "cancelado"
                        cobro._cd_mensaje_documento(
                            f"El cobro CoDi {cobro.name} no se pudo confirmar con pey y ya venció.")
            except Exception as error:  # noqa: BLE001 - un cobro con problemas no frena a los demás
                _logger.warning("No se pudo revisar el cobro %s: %s", cobro.name, error)

    # ----------------------------------------------------------- avisos
    def _cd_mensaje_documento(self, texto):
        for cobro in self:
            cobro.message_post(body=texto)
            documento = cobro._documento()
            if documento:
                documento.sudo().message_post(body=texto)

    def _cd_actividad(self, resumen, nota):
        for cobro in self:
            documento = cobro._documento() or cobro
            responsable = (getattr(documento, "invoice_user_id", False) or getattr(documento, "user_id", False)
                           or self.env.ref("base.user_admin"))
            documento.sudo().activity_schedule(
                "mail.mail_activity_data_todo", summary=resumen, note=nota, user_id=responsable.id)

    # ----------------------------------------------------------- botones
    def _cd_accion_ver(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": f"Cobro CoDi {self.name}",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "views": [(self.env.ref("cobro_directo.cobro_view_form_dialogo").id, "form")],
            "target": "new",
        }

    def action_cd_nuevo_qr(self):
        """Genera un QR nuevo por el saldo pendiente del mismo documento."""
        self.ensure_one()
        documento = self._documento()
        if not documento:
            raise UserError("Este cobro no está ligado a un documento.")
        return documento.action_cd_cobrar_qr()

    # ----------------------------------------------------------- acceso público
    def _cd_token(self):
        """Token para ver el QR y el estado desde la liga pública (sin iniciar sesión)."""
        self.ensure_one()
        cobro = self.sudo()
        if not cobro.access_token:
            cobro.access_token = secrets.token_urlsafe(24)
        return cobro.access_token

    def _cd_url_qr(self):
        self.ensure_one()
        return urljoin(self.get_base_url(), f"/cobro-directo/qr/{self.id}.png?access_token={self._cd_token()}")

    def action_cd_cancelar(self):
        for cobro in self.filtered(lambda c: c.estado == "pendiente"):
            cobro.estado = "cancelado"
            if cobro.transaction_id.state in ("draft", "pending"):
                cobro.transaction_id._set_canceled(state_message="Cobro CoDi cancelado.")
            cobro._cd_mensaje_documento(f"Cobro CoDi {cobro.name} cancelado.")
            cobro._cd_al_cambiar_estado()
        return True

    def action_cd_revisar_en_pey(self):
        self.ensure_one()
        try:
            # sudo: consultar a pey usa la llave del proveedor, que quien cobra (facturación, caja) no ve
            aplicados = self.sudo()._cd_conciliar_con_pey()
        except ErrorCobro as error:
            raise UserError(f"No se pudo consultar a pey: {error}") from error
        mensaje = f"Pagos nuevos encontrados: {aplicados}." if aplicados else "pey no reporta pagos nuevos."
        return self.provider_id._cd_aviso("Revisión con pey", mensaje, "info")

    def action_cd_simular_pago(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Simular pago",
            "res_model": "cobro_directo.simular_pago",
            "view_mode": "form",
            "target": "new",
            "context": {"default_cobro_id": self.id},
        }
