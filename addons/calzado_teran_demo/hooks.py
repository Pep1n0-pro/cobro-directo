"""Carga los datos de demostración de Calzado Terán.

Los clientes y productos vienen en XML (data/). Aquí va lo que necesita la contabilidad ya
lista: datos de la empresa, facturas, pedidos y el punto de venta.
"""
import base64
import logging
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import file_open

_logger = logging.getLogger(__name__)

MODULO = "calzado_teran_demo"


def _ref(env, nombre):
    return env.ref(f"{MODULO}.{nombre}")


def _guardar_xmlid(env, nombre, registro):
    """Da un nombre fijo (xmlid) al registro para encontrarlo en pruebas y en los siguientes pasos."""
    env["ir.model.data"]._update_xmlids([
        {"xml_id": f"{MODULO}.{nombre}", "record": registro, "noupdate": True},
    ])


def _configurar_empresa(env):
    empresa = env.ref("base.main_company")
    with file_open(f"{MODULO}/static/img/logo.png", "rb") as archivo:
        logo = base64.b64encode(archivo.read())
    valores = {
        "name": "Calzado Terán",
        "logo": logo,
        "city": "Ciudad de México",
        "country_id": env.ref("base.mx").id,
        "website": "https://calzadoteran.com.mx",
        "primary_color": "#13294B",
        "secondary_color": "#13294B",
    }
    # Precios con IVA incluido, como se cobra en el mostrador. Solo se puede antes de facturar.
    if not empresa._existing_accounting():
        valores["account_price_include"] = "tax_included"
    empresa.write(valores)
    return empresa


def _factura(env, nombre, cliente, lineas, dias_atras=0, plazo_dias=15, publicar=True):
    hoy = fields.Date.context_today(env["account.move"])
    fecha = hoy - timedelta(days=dias_atras)
    factura = env["account.move"].create({
        "move_type": "out_invoice",
        "partner_id": cliente.id,
        "invoice_date": fecha,
        "invoice_date_due": fecha + timedelta(days=plazo_dias),
        "narration": "Gracias por su preferencia.",
        "invoice_line_ids": [
            Command.create({"product_id": producto.product_variant_id.id, "quantity": cantidad})
            for producto, cantidad in lineas
        ],
    })
    if publicar:
        factura.action_post()
    _guardar_xmlid(env, nombre, factura)
    return factura


def _pagar_en_banco(env, factura):
    asistente = env["account.payment.register"].with_context(
        active_model="account.move", active_ids=factura.ids,
    ).create({"payment_date": factura.invoice_date})
    asistente._create_payments()


def _crear_facturas(env):
    p = lambda nombre: _ref(env, nombre)  # noqa: E731
    _factura(env, "factura_maria_pendiente", p("cliente_maria_lopez"),
             [(p("servicio_media_suela"), 1), (p("servicio_limpieza"), 1)],
             dias_atras=2, plazo_dias=15)
    _factura(env, "factura_buen_paso_vencida", p("cliente_zapateria_buen_paso"),
             [(p("servicio_media_suela"), 6), (p("servicio_tapas"), 6)],
             dias_atras=20, plazo_dias=15)
    _factura(env, "factura_prueba_centavo", p("cliente_jose_ramirez"),
             [(p("producto_prueba_centavo"), 1)],
             dias_atras=0, plazo_dias=7)
    pagada = _factura(env, "factura_ana_pagada", p("cliente_ana_castillo"),
                      [(p("servicio_tenido"), 1)], dias_atras=5, plazo_dias=15)
    _pagar_en_banco(env, pagada)
    _factura(env, "factura_uniformes_borrador", p("cliente_uniformes_valle"),
             [(p("servicio_costura"), 3)], publicar=False)


def _crear_pedidos(env):
    p = lambda nombre: _ref(env, nombre)  # noqa: E731
    pedido = env["sale.order"].create({
        "partner_id": p("cliente_uniformes_valle").id,
        "order_line": [
            Command.create({"product_id": p("servicio_limpieza").product_variant_id.id,
                            "product_uom_qty": 20}),
            Command.create({"product_id": p("servicio_hormado").product_variant_id.id,
                            "product_uom_qty": 20}),
        ],
    })
    pedido.action_confirm()
    _guardar_xmlid(env, "pedido_uniformes_confirmado", pedido)

    cotizacion = env["sale.order"].create({
        "partner_id": p("cliente_maria_lopez").id,
        "order_line": [
            Command.create({"product_id": p("servicio_cierre").product_variant_id.id,
                            "product_uom_qty": 1}),
        ],
    })
    _guardar_xmlid(env, "cotizacion_maria", cotizacion)


def _crear_punto_de_venta(env):
    if env.ref(f"{MODULO}.pos_mostrador", raise_if_not_found=False):
        return
    resultado = env["pos.config"].load_onboarding_retail_scenario()
    caja = env["pos.config"].browse(resultado["config_id"])
    caja.write({
        "name": "Mostrador Terán",
        "limit_categories": True,
        "iface_available_categ_ids": [Command.set([
            _ref(env, "categoria_pos_reparaciones").id,
            _ref(env, "categoria_pos_productos").id,
        ])],
    })
    _guardar_xmlid(env, "pos_mostrador", caja)


def crear_caja_panaderia(env):
    """Segunda caja de ejemplo: la panadería de al lado (sirve para cualquier negocio con mostrador)."""
    if env.ref(f"{MODULO}.pos_panaderia", raise_if_not_found=False):
        return
    diario, metodos = env["pos.config"]._create_journal_and_payment_methods(
        cash_journal_vals={"name": "Efectivo Panadería", "show_on_dashboard": False},
    )
    caja = env["pos.config"].create({
        "name": "Panadería La Vecina",
        "journal_id": diario.id,
        "payment_method_ids": [Command.set(metodos)],
        "limit_categories": True,
        "iface_available_categ_ids": [Command.set([_ref(env, "categoria_pos_panaderia").id])],
    })
    _guardar_xmlid(env, "pos_panaderia", caja)


def cargar_datos_demo(env):
    empresa = env.ref("base.main_company")
    if not empresa.chart_template:
        raise UserError(
            "Primero instala la localización mexicana (l10n_mx) para que exista el plan "
            "contable, y después instala Calzado Terán (datos de demostración)."
        )
    _configurar_empresa(env)
    _crear_facturas(env)
    _crear_pedidos(env)
    _crear_punto_de_venta(env)
    crear_caja_panaderia(env)
    _logger.info("Datos de demostración de Calzado Terán cargados.")
