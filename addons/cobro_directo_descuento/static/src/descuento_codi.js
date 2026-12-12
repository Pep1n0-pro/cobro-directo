import { patch } from "@web/core/utils/patch";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";

/**
 * Descuento por pagar con CoDi: al elegir CoDi como forma de pago (y si todavía no hay otros pagos),
 * se agrega el descuento global de la caja como una línea más del ticket. Si la cajera quita el
 * pago CoDi, el descuento se quita también.
 */
const esCodi = (metodo) => metodo?.use_payment_terminal === "cobro_directo";

patch(PaymentScreen.prototype, {
    async addNewPaymentLine(paymentMethod) {
        const orden = this.currentOrder;
        const porcentaje = this.pos.config.cd_descuento_codi || 0;
        if (
            esCodi(paymentMethod) &&
            porcentaje > 0 &&
            this.pos.config.discount_product_id &&
            orden &&
            !orden.payment_ids.length &&
            !orden.uiState.cdDescuentoCodi
        ) {
            await this.pos.applyDiscount(porcentaje, orden);
            orden.uiState.cdDescuentoCodi = true;
        }
        return super.addNewPaymentLine(...arguments);
    },

    deletePaymentLine(uuid) {
        const orden = this.currentOrder;
        const resultado = super.deletePaymentLine(...arguments);
        if (orden?.uiState.cdDescuentoCodi && !orden.payment_ids.some((l) => esCodi(l.payment_method_id))) {
            orden.lines.filter((l) => l.isDiscountLine).forEach((l) => l.delete());
            orden.uiState.cdDescuentoCodi = false;
        }
        return resultado;
    },
});
