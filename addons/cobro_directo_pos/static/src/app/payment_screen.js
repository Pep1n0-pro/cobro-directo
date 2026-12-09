import { patch } from "@web/core/utils/patch";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { PaymentCobroDirecto } from "./payment_cobro_directo";

/**
 * Si se recarga la caja a media venta (o se cierra el navegador), la línea de pago CoDi se queda
 * "esperando" sin su ventana. Al volver a la pantalla de pago se recupera el cobro del servidor:
 * si sigue pendiente vuelve el QR; si ya se pagó, la venta se valida como siempre.
 */
patch(PaymentScreen.prototype, {
    onMounted() {
        super.onMounted(...arguments);
        this.cdReanudarCobros();
    },

    async cdReanudarCobros() {
        for (const linea of this.paymentLines) {
            const terminal = linea.payment_method_id?.payment_terminal;
            if (
                !(terminal instanceof PaymentCobroDirecto) ||
                terminal.cobro ||
                !["waiting", "waitingCard"].includes(linea.payment_status)
            ) {
                continue;
            }
            const pagado = await terminal.reanudar(linea);
            if (pagado === null) {
                continue; // sin conexión: se queda como estaba (Odoo deja cancelar o forzar)
            }
            linea.handlePaymentResponse(pagado);
            const orden = linea.pos_order_id;
            if (
                pagado &&
                orden.isPaid() &&
                this.pos.config.auto_validate_terminal_payment &&
                !orden.isRefundInProcess()
            ) {
                this.validateOrder(false);
            }
        }
    },
});
