/**
 * Estado del cobro "en vivo": mientras está pendiente revisa cada 3 segundos si ya se pagó.
 * Cuando llega el pago (por el webhook de pey) se pone verde y suena una campanita.
 */
import { Component, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const INTERVALO_MS = 3000;
export const URL_SONIDO = "/cobro_directo/static/src/audio/pago.wav";

export function sonarPago() {
    try {
        const audio = new Audio(URL_SONIDO);
        audio.play().catch(() => {});
    } catch {
        // Algunos navegadores bloquean el sonido; el aviso verde basta
    }
}

export class EstadoEnVivo extends Component {
    static template = "cobro_directo.EstadoEnVivo";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ restante: "", recienPagado: false });
        onMounted(() => {
            this.actualizarReloj();
            this.reloj = setInterval(() => this.actualizarReloj(), 1000);
            this.sondeo = setInterval(() => this.revisar(), INTERVALO_MS);
        });
        onWillUnmount(() => {
            clearInterval(this.reloj);
            clearInterval(this.sondeo);
        });
    }

    get estado() {
        return this.props.record.data[this.props.name];
    }

    get textoEstado() {
        const seleccion = this.props.record.fields[this.props.name].selection;
        return (seleccion.find(([valor]) => valor === this.estado) || [null, this.estado])[1];
    }

    actualizarReloj() {
        const vence = this.props.record.data.vence_el;
        if (this.estado !== "pendiente" || !vence) {
            this.state.restante = "";
            return;
        }
        const segundos = Math.max(0, Math.floor((vence.toMillis() - Date.now()) / 1000));
        const minutos = Math.floor(segundos / 60);
        this.state.restante = `${minutos}:${String(segundos % 60).padStart(2, "0")}`;
    }

    async revisar() {
        const record = this.props.record;
        if (this.estado !== "pendiente" || !record.resId) {
            return;
        }
        const [fila] = await this.orm.silent.read(record.resModel, [record.resId], ["estado"]);
        if (fila && fila.estado !== this.estado) {
            await record.load();
            if (fila.estado === "pagado") {
                this.state.recienPagado = true;
                sonarPago();
            }
        }
    }
}

registry.category("fields").add("cd_estado_en_vivo", {
    component: EstadoEnVivo,
    supportedTypes: ["selection"],
});
