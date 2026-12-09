import { Component } from "@odoo/owl";

/** Ticket con el QR de CoDi, para imprimir en la impresora de tickets cuando no hay segunda pantalla. */
export class TicketCobroCoDi extends Component {
    static template = "cobro_directo_pos.TicketCobroCoDi";
    static props = {
        empresa: String,
        folio: String,
        monto: String,
        qr: String,
        vence: { type: String, optional: true },
        simulado: { type: Boolean, optional: true },
    };
}
