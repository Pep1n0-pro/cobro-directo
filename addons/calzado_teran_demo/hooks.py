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


# ------------------------------------------------------------------ más negocios de ejemplo
# Fotos de licencia libre (ver static/img/fotos/CREDITOS.md). Precios de ejemplo; cada caja trae un
# producto de $0.01 para las pruebas con dinero real.
FOTOS_PANADERIA = {
    "pan_concha": "pan_concha", "pan_bolillo": "pan_bolillo", "pan_cuerno": "pan_cuerno",
    "pan_dona": "pan_dona", "pan_cafe_olla": "pan_cafe_olla", "pan_prueba_centavo": "pan_prueba",
}

NEGOCIOS = [
    {
        "xmlid": "pos_cine", "nombre": "Cine Luna", "categoria": "Dulcería", "efectivo": "Efectivo Cine",
        "productos": [
            ("cine_palomitas", "Palomitas grandes", 95, "CINE-001"),
            ("cine_refresco", "Refresco grande", 65, "CINE-002"),
            ("cine_nachos", "Nachos con queso", 85, "CINE-003"),
            ("cine_hot_dog", "Hot dog", 70, "CINE-004"),
            ("cine_combo", "Combo pareja (2 palomitas y 2 refrescos)", 180, "CINE-005"),
            ("cine_boleto", "Boleto general", 80, "CINE-006"),
            ("cine_prueba", "Palomitas de prueba ($0.01)", 0.01, "CINE-PRUEBA"),
            # Sale impreso en el ticket del pedido: el boleto se paga en el celular y se recoge en papel
            ("cine_boleto_prueba", "Boleto de prueba · Sala 1 · Función 19:30 ($0.01)", 0.01, "CINE-BOLETO-PRUEBA"),
        ],
    },
    {
        "xmlid": "pos_sushi", "nombre": "Barra Umi · Sushi", "categoria": "Barra de sushi", "efectivo": "Efectivo Sushi",
        "productos": [
            ("sushi_california", "Rollo California", 145, "SUSHI-001"),
            ("sushi_nigiri", "Nigiri de salmón (2 piezas)", 85, "SUSHI-002"),
            ("sushi_sashimi", "Sashimi mixto", 190, "SUSHI-003"),
            ("sushi_tataki", "Nigiri de atún flameado", 95, "SUSHI-004"),
            ("sushi_edamame", "Edamames", 70, "SUSHI-005"),
            ("sushi_te", "Té verde", 35, "SUSHI-006"),
            ("sushi_prueba", "Pieza de prueba ($0.01)", 0.01, "SUSHI-PRUEBA"),
        ],
    },
]

PORTADAS = {"pos_panaderia": "portada_panaderia", "pos_cine": "portada_cine", "pos_sushi": "portada_sushi"}


def _foto(nombre):
    with file_open(f"{MODULO}/static/img/fotos/{nombre}.jpg", "rb") as archivo:
        return base64.b64encode(archivo.read())


def poner_fotos_panaderia(env):
    for xmlid, foto in FOTOS_PANADERIA.items():
        producto = env.ref(f"{MODULO}.{xmlid}", raise_if_not_found=False)
        if producto and not producto.image_1920:
            producto.image_1920 = _foto(foto)


FOTO_DE = {"cine_boleto_prueba": "cine_boleto"}


def _crear_productos(env, negocio, categoria):
    """Crea los productos que falten (en bases que ya tenían la caja, solo los nuevos)."""
    for clave, nombre, precio, codigo in negocio["productos"]:
        if env.ref(f"{MODULO}.{clave}", raise_if_not_found=False):
            continue
        producto = env["product.template"].create({
            "name": nombre, "default_code": codigo, "type": "consu", "list_price": precio,
            "taxes_id": [Command.clear()], "available_in_pos": True,
            "pos_categ_ids": [Command.link(categoria.id)], "image_1920": _foto(FOTO_DE.get(clave, clave)),
        })
        _guardar_xmlid(env, clave, producto)


def crear_negocios_de_ejemplo(env):
    """Un cine y una barra de sushi: el mismo cobro con CoDi en otros giros (pedido desde el celular)."""
    for negocio in NEGOCIOS:
        if env.ref(f"{MODULO}.{negocio['xmlid']}", raise_if_not_found=False):
            categoria = env.ref(f"{MODULO}.categoria_{negocio['xmlid']}", raise_if_not_found=False)
            if categoria:
                _crear_productos(env, negocio, categoria)
            continue
        categoria = env["pos.category"].create({"name": negocio["categoria"]})
        _guardar_xmlid(env, f"categoria_{negocio['xmlid']}", categoria)
        _crear_productos(env, negocio, categoria)
        diario, metodos = env["pos.config"]._create_journal_and_payment_methods(
            cash_journal_vals={"name": negocio["efectivo"], "show_on_dashboard": False},
        )
        caja = env["pos.config"].create({
            "name": negocio["nombre"],
            "journal_id": diario.id,
            "payment_method_ids": [Command.set(metodos)],
            "limit_categories": True,
            "iface_available_categ_ids": [Command.set(categoria.ids)],
        })
        _guardar_xmlid(env, negocio["xmlid"], caja)


def poner_portadas(env):
    """Portada del pedido desde el celular (si está instalado), en lugar de la foto genérica de Odoo."""
    if "self_ordering_image_home_ids" not in env["pos.config"]._fields:
        return
    for xmlid, portada in PORTADAS.items():
        caja = env.ref(f"{MODULO}.{xmlid}", raise_if_not_found=False)
        if not caja:
            continue
        adjunto = env["ir.attachment"].create({
            "name": f"{portada}.jpg", "datas": _foto(portada), "res_model": "pos.config", "res_id": caja.id,
            "mimetype": "image/jpeg",
        })
        caja.self_ordering_image_home_ids = [Command.set(adjunto.ids)]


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
    poner_fotos_panaderia(env)
    crear_negocios_de_ejemplo(env)
    _logger.info("Datos de demostración de Calzado Terán cargados.")
