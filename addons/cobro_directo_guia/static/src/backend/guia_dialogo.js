// La «Guía de la demo»: un diálogo con los recorridos, el botón «Guía» de la barra de arriba y la
// regla para abrirla sola (las primeras 2 visitas en cada navegador, nunca a los administradores).

import { Component, onWillStart, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { iniciarRecorrido, recorridoActivo } from "@cobro_directo_guia/guia";

const VECES = "cd_guia_veces"; // cuántas visitas la abrieron sola (en este navegador)
const NO_MOSTRAR = "cd_guia_no_mostrar"; // pidió que no vuelva a salir sola
const VISITA = "cd_guia_visita"; // ya se contó esta visita (dura lo que la pestaña)
const MAXIMO = 2;

export class GuiaDialogo extends Component {
    static template = "cobro_directo_guia.GuiaDialogo";
    static components = { Dialog };
    static props = { close: Function, sola: { type: Boolean, optional: true } };

    setup() {
        this.orm = useService("orm");
        this.state = useState({ menus: [], verMenus: false });
        onWillStart(async () => {
            try {
                this.state.menus = await this.orm.call("pos.config", "cd_guia_menus", []);
            } catch {
                this.state.menus = [];
            }
        });
    }

    iniciar(id) {
        this.props.close();
        iniciarRecorrido(id);
    }

    qr(url) {
        return `/report/barcode/?barcode_type=QR&value=${encodeURIComponent(url)}&width=200&height=200`;
    }

    noVolverAMostrar() {
        browser.localStorage.setItem(NO_MOSTRAR, "1");
        this.props.close();
    }
}

export class GuiaBoton extends Component {
    static template = "cobro_directo_guia.GuiaBoton";
    static props = {};

    setup() {
        this.dialog = useService("dialog");
    }

    abrir() {
        this.dialog.add(GuiaDialogo, {});
    }
}

registry.category("systray").add("cobro_directo_guia.boton", { Component: GuiaBoton }, { sequence: 5 });

registry.category("services").add("cobro_directo_guia", {
    dependencies: ["dialog"],
    start(env, { dialog }) {
        if (user.isAdmin || recorridoActivo()) {
            return;
        }
        const { localStorage, sessionStorage } = browser;
        // Una visita = una pestaña: abrir la caja recarga la página, pero no cuenta como otra visita.
        if (sessionStorage.getItem(VISITA) || localStorage.getItem(NO_MOSTRAR)) {
            return;
        }
        sessionStorage.setItem(VISITA, "1");
        const veces = Number(localStorage.getItem(VECES)) || 0;
        if (veces >= MAXIMO) {
            return;
        }
        // Cada vez que se carga una acción, Odoo cierra los diálogos abiertos: se abre la guía cuando la
        // primera pantalla terminó de cargar (un momento después del último cambio).
        let espera;
        const abrir = () => {
            browser.clearTimeout(espera);
            espera = browser.setTimeout(() => {
                env.bus.removeEventListener("ACTION_MANAGER:UI-UPDATED", abrir);
                localStorage.setItem(VECES, String(veces + 1));
                dialog.add(GuiaDialogo, { sola: true });
            }, 900);
        };
        env.bus.addEventListener("ACTION_MANAGER:UI-UPDATED", abrir);
    },
});
