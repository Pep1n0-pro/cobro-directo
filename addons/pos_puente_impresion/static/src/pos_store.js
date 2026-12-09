import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PuentePrinter, puenteDisponible } from "./puente_printer";

// La primera conexión del navegador a la app puede tardar varios segundos (en Firefox para
// Android tardó ~5 s; las siguientes, ~20 ms). Por eso se pregunta sin detener la caja.
const ESPERA_PRIMERA_RESPUESTA = 10000;

patch(PosStore.prototype, {
    async afterProcessServerData() {
        await super.afterProcessServerData(...arguments);
        const config = this.config;
        if (!config.puente_activo) {
            return;
        }
        const impresora = config.puente_impresora || "tickets";
        // Solo si este aparato tiene la app; si no (por ejemplo, en la compu), se imprime como siempre
        puenteDisponible(impresora, ESPERA_PRIMERA_RESPUESTA).then((hayPuente) => {
            if (hayPuente) {
                this.hardwareProxy.printer = new PuentePrinter({
                    impresora,
                    anchoPuntos: config.puente_ancho_puntos || 576,
                });
            }
        });
    },
});
