/**
 * Terminal de pago "CoDi" del punto de venta.
 *
 * 1. Al elegir CoDi, pide al servidor un QR por el monto de la línea y lo muestra en pantalla.
 * 2. Espera el aviso del servidor por websocket (cuando llega el webhook firmado de pey) y,
 *    de respaldo, pregunta cada 4 segundos.
 * 3. Al pagarse: verde, campanita y la promesa se resuelve en true → el POS valida la venta solo
 *    (opción "Validar automáticamente" de la caja, activa por defecto).
 */
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PaymentInterface } from "@point_of_sale/app/utils/payment/payment_interface";
import { register_payment_method } from "@point_of_sale/app/services/pos_store";
import { waitImages } from "@point_of_sale/utils";
import { CobroDirectoPopup } from "./cobro_popup";
import { TicketCobroCoDi } from "./ticket_cobro";

const MODELO = "pos.payment.method";
const SONDEO_MS = 4000;
const PAUSA_VERDE_MS = 1800;
// El ticket se dibuja a 512 pixeles de ancho; el QR ocupa casi todo (con cuadritos de pixeles enteros)
const ANCHO_QR_TICKET = 480;
export const URL_SONIDO = "/cobro_directo/static/src/audio/pago.wav";

export function sonarPago() {
    try {
        new Audio(URL_SONIDO).play().catch(() => {});
    } catch {
        // Si el navegador bloquea el sonido, el aviso verde basta
    }
}

export class PaymentCobroDirecto extends PaymentInterface {
    setup() {
        super.setup(...arguments);
        this._limpiar();
    }

    _limpiar() {
        clearInterval(this.sondeo);
        clearInterval(this.esperaReabrir);
        this.sondeo = null;
        this.esperaReabrir = null;
        this.resolver = null;
        this.cobro = null;
        this.popup = null;
        this.cerrarPopup = null;
        this.terminado = false;
        this.lineUuid = null;
    }

    get orm() {
        return this.env.services.orm;
    }

    _llamar(metodo, ...args) {
        return this.orm.silent.call(MODELO, metodo, [[this.payment_method_id.id], ...args]);
    }

    _linea() {
        const orden = this.pos.getOrder();
        return orden?.payment_ids.find((l) => l.uuid === this.lineUuid) || orden?.getSelectedPaymentline();
    }

    async sendPaymentRequest(uuid) {
        await super.sendPaymentRequest(...arguments);
        this._limpiar();
        const orden = this.pos.getOrder();
        const linea = orden.payment_ids.find((l) => l.uuid === uuid) || orden.getSelectedPaymentline();
        this.lineUuid = linea.uuid;
        linea.setPaymentStatus("waitingCard");
        try {
            this.cobro = await this._llamar("cd_crear_cobro_pos", {
                amount: linea.amount,
                order_uuid: orden.uuid,
                order_name: orden.pos_reference || orden.name,
                line_uuid: linea.uuid,
                session_id: this.pos.session.id,
                partner_id: orden.partner_id?.id || false,
            });
        } catch (error) {
            this._mostrarError(error?.data?.message || error?.message || String(error));
            return false;
        }
        this._mostrarEnPantallaCliente();
        return this._esperarPago();
    }

    _esperarPago() {
        return new Promise((resolve) => {
            this.resolver = resolve;
            this._abrirPopup();
            this.sondeo = setInterval(() => this.revisar(), SONDEO_MS);
        });
    }

    _abrirPopup() {
        this.cerrarPopup = this.env.services.dialog.add(
            CobroDirectoPopup,
            { cobro: this.cobro, terminal: this },
            { onClose: (params) => this._alCerrarPopup(params) }
        );
    }

    /**
     * Después de recargar la caja: si la línea de pago tenía un cobro CoDi, lo vuelve a mostrar.
     * Regresa true (ya pagado o pagado después), false (ya no está pendiente) o null (sin conexión).
     */
    async reanudar(linea) {
        let datos;
        try {
            datos = await this._llamar("cd_cobro_de_linea", linea.uuid);
        } catch {
            return null;
        }
        if (!datos) {
            return false;
        }
        this._limpiar();
        this.lineUuid = linea.uuid;
        this.cobro = datos;
        if (datos.estado === "pagado") {
            this._anotarPago(datos);
            return true;
        }
        if (datos.estado !== "pendiente") {
            return false;
        }
        this._mostrarEnPantallaCliente();
        return this._esperarPago();
    }

    /** Respaldo del websocket. */
    async revisar() {
        if (!this.cobro || this.terminado) {
            return;
        }
        try {
            this.recibirEstado(await this._llamar("cd_estado_cobro", this.cobro.id));
        } catch {
            // Sin conexión por un momento: se reintenta en el siguiente ciclo
        }
    }

    /** Llega por websocket (COBRO_DIRECTO_ESTADO) o por el sondeo. */
    recibirEstado(datos) {
        if (!this.cobro || this.terminado || !datos || datos.id !== this.cobro.id) {
            return;
        }
        Object.assign(this.cobro, datos);
        this.popup?.actualizar(datos);
        if (datos.estado === "pagado") {
            this.terminado = true;
            sonarPago();
            this._anotarPago(datos);
            this.env.services.notification.add(_t("¡Pago CoDi recibido!"), { type: "success" });
            setTimeout(() => this._terminar(true), PAUSA_VERDE_MS);
        } else if (["vencido", "cancelado", "error", "monto_distinto"].includes(datos.estado)) {
            // Se queda la ventana con el aviso hasta que la cajera la cierre
            this.terminado = true;
            clearInterval(this.sondeo);
            this._quitarDePantallaCliente();
        }
    }

    _anotarPago(datos) {
        const linea = this._linea();
        if (linea) {
            linea.transaction_id = datos.pey_transaction_id || datos.name;
            linea.payment_ref_no = datos.clave_rastreo || datos.name;
        }
    }

    /**
     * Pantalla del cliente (segundo monitor): Odoo muestra solo el QR que lleve la línea de pago
     * seleccionada en `qrPaymentData` (el mismo mecanismo que sus QR bancarios).
     */
    _mostrarEnPantallaCliente() {
        const linea = this._linea();
        if (linea && this.cobro?.qr && this.cobro.tipo !== "push") {
            linea.qrPaymentData = {
                name: _t("la app de tu banco (CoDi)"),
                amount: this.env.utils.formatCurrency(this.cobro.monto),
                qrCode: this.cobro.qr,
            };
        }
    }

    _quitarDePantallaCliente() {
        const linea = this._linea();
        if (linea) {
            linea.qrPaymentData = null;
        }
    }

    /**
     * Cambia el QR por un cobro directo al celular del cliente, o reenvía el cobro al celular si no le
     * llegó (sin número: al mismo). Los errores los muestra la ventana.
     */
    async enviarAlCelular(telefono) {
        if (!this.cobro || this.terminado) {
            return;
        }
        const nuevo = await this._llamar("cd_enviar_celular_pos", this.cobro.id, telefono || false);
        this._quitarDePantallaCliente();
        this.cobro = nuevo;
        this.popup?.actualizar({ ...nuevo, qr: false });
    }

    /** Ticket con el QR, para quien no tiene segunda pantalla (impresora de tickets o del navegador). */
    async imprimirQR() {
        if (!this.cobro?.qr) {
            return;
        }
        const vence = this.cobro.vence_ms ? new Date(this.cobro.vence_ms) : null;
        // QR grande y a su tamaño exacto en pixeles: encogido sale borroso y el celular no lo lee
        let qr = this.cobro.qr;
        try {
            qr = (await this._llamar("cd_qr_ticket", this.cobro.id, ANCHO_QR_TICKET)) || qr;
        } catch {
            // Sin conexión: se imprime el QR de la pantalla
        }
        const props = {
            empresa: this.pos.company.name,
            folio: this.cobro.name,
            monto: this.env.utils.formatCurrency(this.cobro.monto),
            qr,
            vence: vence ? vence.toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" }) : "",
            simulado: this.cobro.simulado,
        };
        const impresora = this.pos.printer;
        impresora.setPrinter(this.pos.hardwareProxy?.printer);
        if (!impresora.device) {
            // Sin impresora de tickets: la impresión del navegador
            await impresora.print(TicketCobroCoDi, props, { webPrintFallback: true });
            return;
        }
        // Con impresora se manda directo: si falla, Odoo cerraría todas las ventanas (también la del
        // QR) para avisar. Aquí solo sale un aviso y el QR se queda en pantalla.
        let resultado;
        try {
            const el = await impresora.renderer.toHtml(TicketCobroCoDi, props);
            await waitImages(el).catch(() => {});
            resultado = await impresora.device.printReceipt(el);
        } catch (error) {
            resultado = { successful: false, message: { body: error?.message || String(error) } };
        }
        if (!resultado?.successful) {
            this.env.services.notification.add(
                resultado?.message?.body || _t("Revisa que la impresora esté prendida."),
                { title: _t("No se pudo imprimir el QR"), type: "danger" }
            );
        }
    }

    _terminar(exito) {
        this._quitarDePantallaCliente();
        const resolver = this.resolver;
        const cerrar = this.cerrarPopup;
        // Si la ventana estaba escondida (esperando a que se cierre otro aviso), no hay nada que cerrar
        this.cerrandoPorCodigo = Boolean(cerrar);
        this._limpiar();
        cerrar?.();
        resolver?.(exito);
    }

    async _alCerrarPopup(params) {
        this.popup = null;
        if (this.cerrandoPorCodigo) {
            this.cerrandoPorCodigo = false;
            return;
        }
        if (!params?.dismiss && !params?.cancelar) {
            // No fue la cajera: Odoo cerró todas las ventanas (por ejemplo, para avisar que no se pudo
            // imprimir un recibo). El cobro sigue; la ventana vuelve cuando se cierre ese aviso.
            this.cerrarPopup = null;
            this._reabrirDespues();
            return;
        }
        // La cajera cerró la ventana (la X o "Cancelar cobro"): si el cobro sigue pendiente, se cancela
        this._quitarDePantallaCliente();
        const pendiente = this.cobro && !this.terminado;
        const cobroId = this.cobro?.id;
        const resolver = this.resolver;
        this._limpiar();
        if (pendiente) {
            try {
                await this._llamar("cd_cancelar_cobro", cobroId);
            } catch {
                // Si no se pudo cancelar, el cobro vence solo
            }
        }
        resolver?.(false);
    }

    _reabrirDespues() {
        clearInterval(this.esperaReabrir);
        let vueltas = 0;
        this.esperaReabrir = setInterval(() => {
            vueltas += 1;
            if (!this.cobro || !this.resolver || this.cerrarPopup) {
                clearInterval(this.esperaReabrir);
                return;
            }
            // Espera a que se cierre la otra ventana (hasta 5 minutos)
            if (document.querySelector(".modal") && vueltas < 600) {
                return;
            }
            clearInterval(this.esperaReabrir);
            this._abrirPopup();
        }, 500);
    }

    async sendPaymentCancel(order, uuid) {
        await super.sendPaymentCancel(...arguments);
        if (this.cobro && !this.terminado) {
            try {
                await this._llamar("cd_cancelar_cobro", this.cobro.id);
            } catch {
                // vence solo
            }
        }
        this._terminar(false);
        return true;
    }

    async simular() {
        if (!this.cobro) {
            return;
        }
        await this._llamar("cd_simular_pago", this.cobro.id);
        await this.revisar();
    }

    close() {
        super.close?.();
    }

    _mostrarError(mensaje) {
        this.env.services.dialog.add(AlertDialog, { title: _t("No se pudo crear el cobro CoDi"), body: mensaje });
    }
}

register_payment_method("cobro_directo", PaymentCobroDirecto);
