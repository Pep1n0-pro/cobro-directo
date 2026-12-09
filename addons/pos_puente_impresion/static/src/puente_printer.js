/**
 * Impresora del POS que manda los tickets a la app Android «Puente de impresión»
 * (http://127.0.0.1:8765). Basada en la impresión del ERP de Calzado Terán:
 * el ticket de Odoo (HTML) ya viene dibujado en un canvas; aquí se escala al ancho de la
 * impresora, se pasa a blanco y negro y se convierte a ESC/POS (imagen GS v 0 + corte).
 */
import { _t } from "@web/core/l10n/translation";
import { BasePrinter } from "@point_of_sale/app/utils/printer/base_printer";

export const PUENTE = "http://127.0.0.1:8765";
const UMBRAL = 128; // más oscuro que esto se imprime negro
const FRANJA = 128; // renglones por comando de imagen (algunas impresoras no aceptan imágenes muy altas)

/** Como AbortSignal.timeout, que no existe en Chrome 101 (el de la tableta). */
function conLimite(ms) {
    const control = new AbortController();
    setTimeout(() => control.abort(), ms);
    return control.signal;
}

/**
 * Ajusta el ticket al ancho del papel: si es más ancho se reduce; si es más angosto (el ticket de
 * Odoo mide 512 puntos y el papel de 80 mm 576) se deja a tamaño real, centrado, para que salga nítido.
 */
export function escalarAlAncho(canvas, anchoPuntos) {
    const ancho = Math.floor(anchoPuntos / 8) * 8;
    const escala = Math.min(1, ancho / canvas.width);
    const anchoDibujo = Math.round(canvas.width * escala);
    const alto = Math.round(canvas.height * escala);
    const salida = document.createElement("canvas");
    salida.width = ancho;
    salida.height = alto;
    const ctx = salida.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, ancho, alto);
    ctx.drawImage(canvas, Math.floor((ancho - anchoDibujo) / 2), 0, anchoDibujo, alto);
    return salida;
}

/** Canvas → bytes ESC/POS: reinicia, imagen en franjas (GS v 0), avanza y corta. */
export function canvasAEscPos(canvas, { abrirCajon = false } = {}) {
    const { width, height } = canvas;
    const pixeles = canvas.getContext("2d").getImageData(0, 0, width, height).data;
    const bytesPorFila = width / 8;
    const partes = [new Uint8Array([0x1b, 0x40])]; // ESC @
    if (abrirCajon) {
        partes.push(new Uint8Array([0x1b, 0x70, 0x00, 0x19, 0xfa])); // ESC p: pulso al cajón
    }
    for (let inicio = 0; inicio < height; inicio += FRANJA) {
        const alto = Math.min(FRANJA, height - inicio);
        const bloque = new Uint8Array(8 + bytesPorFila * alto);
        bloque.set([0x1d, 0x76, 0x30, 0x00, bytesPorFila & 0xff, bytesPorFila >> 8, alto & 0xff, alto >> 8]);
        for (let y = 0; y < alto; y++) {
            for (let xb = 0; xb < bytesPorFila; xb++) {
                let byte = 0;
                for (let bit = 0; bit < 8; bit++) {
                    const p = ((inicio + y) * width + xb * 8 + bit) * 4;
                    const luz = 0.299 * pixeles[p] + 0.587 * pixeles[p + 1] + 0.114 * pixeles[p + 2];
                    if (luz < UMBRAL) {
                        byte |= 0x80 >> bit;
                    }
                }
                bloque[8 + y * bytesPorFila + xb] = byte;
            }
        }
        partes.push(bloque);
    }
    partes.push(new Uint8Array([0x1b, 0x64, 0x04, 0x1d, 0x56, 0x00])); // ESC d 4 + GS V 0 (corte)
    const total = partes.reduce((n, p) => n + p.length, 0);
    const salida = new Uint8Array(total);
    let pos = 0;
    for (const p of partes) {
        salida.set(p, pos);
        pos += p.length;
    }
    return salida;
}

export function aBase64(bytes) {
    let texto = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
        texto += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return btoa(texto);
}

/** ¿Está la app en este aparato y tiene la impresora? (respuesta rápida o nada) */
export async function puenteDisponible(impresora, espera = 1500) {
    try {
        const respuesta = await fetch(`${PUENTE}/estado`, { signal: conLimite(espera) });
        const datos = await respuesta.json();
        return datos?.app === "puente-impresion" && (datos.impresoras || []).includes(impresora);
    } catch {
        return false;
    }
}

export class PuentePrinter extends BasePrinter {
    setup({ impresora = "tickets", anchoPuntos = 576 } = {}) {
        super.setup(...arguments);
        this.impresora = impresora;
        this.anchoPuntos = anchoPuntos;
    }

    processCanvas(canvas) {
        return aBase64(canvasAEscPos(escalarAlAncho(canvas, this.anchoPuntos)));
    }

    async _mandar(datos) {
        const respuesta = await fetch(`${PUENTE}/imprimir`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ impresora: this.impresora, datos }),
            signal: conLimite(20000),
        });
        const r = await respuesta.json().catch(() => ({}));
        return { result: Boolean(respuesta.ok && r.ok), error: r.error };
    }

    async sendPrintingJob(datos) {
        return this._mandar(datos);
    }

    openCashbox() {
        const cajon = new Uint8Array([0x1b, 0x40, 0x1b, 0x70, 0x00, 0x19, 0xfa]);
        return this._mandar(aBase64(cajon));
    }

    getActionError() {
        return {
            successful: false,
            canRetry: true,
            message: {
                title: _t("La app «Puente de impresión» no responde"),
                body: _t("Ábrela en la tableta y revisa que diga «activo»."),
            },
        };
    }

    getResultsError(resultado) {
        return {
            successful: false,
            canRetry: true,
            message: {
                title: _t("No se pudo imprimir"),
                body: resultado?.error || _t("Revisa que la impresora esté prendida y en la red."),
            },
        };
    }
}
