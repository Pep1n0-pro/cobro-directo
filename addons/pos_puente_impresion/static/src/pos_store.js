import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PuentePrinter, puenteDisponible } from "./puente_printer";

patch(PosStore.prototype, {
    async afterProcessServerData() {
        await super.afterProcessServerData(...arguments);
        const config = this.config;
        if (!config.puente_activo) {
            return;
        }
        const impresora = config.puente_impresora || "tickets";
        // Solo si este aparato tiene la app; si no (por ejemplo, en la compu), se imprime como siempre
        if (await puenteDisponible(impresora)) {
            this.hardwareProxy.printer = new PuentePrinter({
                impresora,
                anchoPuntos: config.puente_ancho_puntos || 576,
            });
        }
    },
});
