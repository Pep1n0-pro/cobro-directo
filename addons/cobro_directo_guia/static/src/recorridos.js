// Recorridos de la guía de la demo. Cada paso señala un elemento de la pantalla y dice qué hacer.
//
//   sel       selector CSS del elemento que se señala (se toma el primero visible)
//   contiene  (opcional) texto que debe traer el elemento, por ejemplo el nombre de un producto
//   dentro    (opcional) { sel, contiene }: buscar solo dentro de ese contenedor (una tarjeta, un diálogo)
//   accion    "click": avanza cuando tocan el elemento · "leer": avanza con el botón «Siguiente»
//   opcional  si no aparece pero ya aparece el paso siguiente, se salta (por ejemplo, la caja ya abierta)
//   lado      "derecha": poner el globo a un lado en vez de abajo (para no tapar lo que sigue)
//   soloSi    (opcional) selector que debe existir para que el paso cuente (por ejemplo, una orden con productos)
//
// Se señalan los elementos por su clase o su nombre, nunca por ids de registros, para que sirva
// aunque otra persona haya dejado la caja abierta o con otro pedido.

export const RECORRIDOS = {
    caja: {
        titulo: "Cobrar en la caja",
        url: "/odoo/action-point_of_sale.action_pos_config_kanban",
        pasos: [
            {
                dentro: { sel: ".o_kanban_record", contiene: "Panadería La Vecina" },
                sel: "button[name='open_ui']",
                texto: "Abre la caja de la Panadería La Vecina.",
                accion: "click",
            },
            {
                sel: ".open-register-btn",
                texto: "Toca «Abrir caja registradora» para entrar a la caja.",
                accion: "click",
                opcional: true,
            },
            {
                sel: ".modal-content:has(.opening-notes) .modal-footer .btn-primary",
                texto: "Abre la caja. No hace falta contar el efectivo.",
                accion: "click",
                opcional: true,
            },
            {
                sel: ".list-plus-btn",
                soloSi: ".orderline",
                texto: "Esta orden ya trae productos (quizá de otra persona). Toca ⊕ para empezar una orden nueva.",
                accion: "click",
                opcional: true,
            },
            {
                sel: "article.product",
                contiene: "Pan de prueba",
                texto: "Toca una sola vez «Pan de prueba ($0.01)». La demo cobra de verdad, con un tope de $0.01 por cobro.",
                accion: "click",
            },
            {
                sel: ".pay-order-button",
                texto: "Toca «Pago».",
                accion: "click",
            },
            {
                sel: ".paymentmethod",
                contiene: "CoDi",
                texto: "Elige CoDi.",
                accion: "click",
            },
            {
                sel: ".o_cd_pos_cuerpo",
                texto:
                    "Este es el cobro: escanéalo con la app de tu banco, en CoDi, y paga $0.01. Al pagar suena una " +
                    "campanita, el aviso se pone verde y la venta se valida sola. ¿Sin CoDi a la mano? Escribe un " +
                    "celular para mandarle el cobro. Para verlo como cliente: menú ☰ → «Pantalla del cliente».",
                accion: "leer",
            },
        ],
    },
    factura: {
        titulo: "Cobrar una factura",
        url: "/odoo/action-account.action_move_out_invoice_type",
        pasos: [
            {
                sel: ".o_list_button_add, .o-kanban-button-new",
                texto: "Crea una factura nueva.",
                accion: "click",
            },
            {
                sel: ".o_field_widget[name='partner_id']",
                lado: "derecha",
                texto:
                    "Elige un cliente y, en las líneas, agrega el producto «Prueba de cobro ($0.01)». " +
                    "Cuando esté lista, toca «Siguiente».",
                accion: "leer",
            },
            {
                sel: "button[name='action_post']",
                texto: "Confirma la factura.",
                accion: "click",
            },
            {
                sel: "button[name='action_cd_cobrar_qr']",
                texto: "Toca «Cobrar con CoDi».",
                accion: "click",
            },
            {
                sel: ".o_cd_dialogo .o_cd_qr img",
                lado: "derecha",
                texto:
                    "Este es el QR de la factura: escanéalo con la app de tu banco y paga $0.01. Al pagar, la " +
                    "factura queda pagada y conciliada sola. También puedes mandarlo a un celular o por WhatsApp, " +
                    "y en «Imprimir» el PDF trae el recuadro «Paga con CoDi».",
                accion: "leer",
            },
        ],
    },
    tablero: {
        titulo: "Ver el tablero de cobros",
        url: "/odoo/action-cobro_directo.cobro_action",
        pasos: [
            {
                sel: ".o_action_manager .o_content",
                texto:
                    "Aquí están todos los cobros CoDi: pagados, pendientes y vencidos, con sus totales. Cada " +
                    "pago trae su clave de rastreo de Banxico.",
                accion: "leer",
            },
        ],
    },
};
