import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";

patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        // El servidor avisa al instante cuando un cobro CoDi cambia de estado (webhook de pey)
        this.data.connectWebSocket("COBRO_DIRECTO_ESTADO", (datos) => {
            const linea = this.getPendingPaymentLine("cobro_directo");
            linea?.payment_method_id?.payment_terminal?.recibirEstado(datos);
        });
    },
});
