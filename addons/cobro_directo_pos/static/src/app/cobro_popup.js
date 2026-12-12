import { Component, onMounted, onWillUnmount, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

/** Ventana del QR de CoDi en la caja. La terminal le avisa los cambios de estado. */
export class CobroDirectoPopup extends Component {
    static template = "cobro_directo_pos.CobroDirectoPopup";
    static components = { Dialog };
    static props = {
        cobro: Object,
        terminal: Object,
        close: Function,
    };

    setup() {
        this.state = useState({
            cobro: { ...this.props.cobro }, restante: "", simulando: false,
            telefono: "", enviando: false, errorCelular: "", reenviado: false, pausaReenvio: false,
        });
        this.props.terminal.popup = this;
        onMounted(() => {
            this.tic();
            this.reloj = setInterval(() => this.tic(), 1000);
        });
        onWillUnmount(() => clearInterval(this.reloj));
    }

    get monto() {
        return this.env.utils.formatCurrency(this.state.cobro.monto);
    }

    get montoRecibido() {
        return this.env.utils.formatCurrency(this.state.cobro.monto_recibido || 0);
    }

    actualizar(datos) {
        Object.assign(this.state.cobro, datos);
        this.tic();
    }

    tic() {
        const vence = this.state.cobro.vence_ms;
        if (this.state.cobro.estado !== "pendiente" || !vence) {
            this.state.restante = "";
            return;
        }
        const segundos = Math.max(0, Math.floor((vence - Date.now()) / 1000));
        this.state.restante = `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}`;
    }

    alTeclear(ev) {
        if (ev.key === "Enter") {
            this.enviarAlCelular();
        }
    }

    /** Del QR al celular; si ya era cobro al celular, lo reenvía (sin número: al mismo). */
    async enviarAlCelular() {
        const reenvio = this.state.cobro.tipo === "push";
        if ((!reenvio && !this.state.telefono) || this.state.enviando || this.state.pausaReenvio) {
            return;
        }
        this.state.enviando = true;
        this.state.errorCelular = "";
        this.state.reenviado = false;
        try {
            await this.props.terminal.enviarAlCelular(this.state.telefono);
            this.state.telefono = "";
            if (reenvio) {
                this.state.reenviado = true;
            }
            // Que no se manden varios seguidos por picarle de más
            this.state.pausaReenvio = true;
            setTimeout(() => (this.state.pausaReenvio = false), 15000);
        } catch (error) {
            this.state.errorCelular = error?.data?.message || error?.message || String(error);
        } finally {
            this.state.enviando = false;
        }
    }

    async imprimir() {
        await this.props.terminal.imprimirQR();
    }

    async simular() {
        this.state.simulando = true;
        try {
            await this.props.terminal.simular();
        } finally {
            this.state.simulando = false;
        }
    }
}
