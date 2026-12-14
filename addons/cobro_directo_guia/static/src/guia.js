// Guía de la demo: señala en pantalla dónde tocar, paso a paso, en el backend y en la caja (POS).
//
// No usa el sistema de recorridos de Odoo (web_tour) a propósito: ese guarda en el servidor qué
// recorridos vio cada usuario y, al empezar uno, enciende los recorridos de bienvenida de Odoo para ese
// usuario. Como el jurado comparte un solo usuario, aquí todo se guarda en el navegador (localStorage):
// el avance del recorrido y cuántas veces se abrió la guía. La guía solo señala: no toca ni paga nada.

import { RECORRIDOS } from "@cobro_directo_guia/recorridos";

const CLAVE = "cd_guia_recorrido";

const VIGENCIA = 2 * 60 * 60 * 1000; // un recorrido olvidado a medias se descarta a las 2 horas

function leerEstado() {
    try {
        const estado = JSON.parse(window.localStorage.getItem(CLAVE));
        if (estado && !(Date.now() - (estado.desde || 0) < VIGENCIA)) {
            window.localStorage.removeItem(CLAVE);
            return null;
        }
        return estado;
    } catch {
        return null;
    }
}

function guardarEstado(estado) {
    window.localStorage.setItem(CLAVE, JSON.stringify(estado));
}

export function recorridoActivo() {
    const estado = leerEstado();
    return Boolean(estado && RECORRIDOS[estado.id]);
}

export function iniciarRecorrido(id) {
    const recorrido = RECORRIDOS[id];
    if (!recorrido) {
        return;
    }
    guardarEstado({ id, paso: 0, desde: Date.now() });
    window.location.assign(recorrido.url);
}

export function salirDelRecorrido() {
    window.localStorage.removeItem(CLAVE);
    quitarDibujo();
}

// ---------- Buscar el elemento de cada paso ----------

function esVisible(el) {
    const caja = el.getBoundingClientRect();
    return caja.width > 0 && caja.height > 0 && window.getComputedStyle(el).visibility !== "hidden";
}

function primeroVisible(raiz, selector, contiene) {
    for (const el of raiz.querySelectorAll(selector)) {
        if (esVisible(el) && (!contiene || el.textContent.includes(contiene))) {
            return el;
        }
    }
    return null;
}

function buscar(paso) {
    if (!paso || (paso.soloSi && !document.querySelector(paso.soloSi))) {
        return null;
    }
    let raiz = document;
    if (paso.dentro) {
        raiz = primeroVisible(document, paso.dentro.sel, paso.dentro.contiene);
        if (!raiz) {
            return null;
        }
    }
    return primeroVisible(raiz, paso.sel, paso.contiene);
}

// ---------- Dibujo: un marco alrededor del elemento y un globo con el texto ----------

let marco = null;
let globo = null;
let actual = { id: null, indice: -1, el: null };

function quitarDibujo() {
    marco?.remove();
    globo?.remove();
    marco = globo = null;
    actual = { id: null, indice: -1, el: null };
}

function boton(texto, clase, alTocar) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = clase;
    b.textContent = texto;
    b.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        alTocar();
    });
    return b;
}

function armarGlobo(recorrido, indice, paso) {
    globo?.remove();
    globo = document.createElement("div");
    globo.className = "o_cd_guia_globo";
    globo.setAttribute("role", "dialog");
    globo.setAttribute("aria-live", "polite");

    const cabeza = document.createElement("div");
    cabeza.className = "o_cd_guia_cabeza";
    cabeza.textContent = `Guía · ${recorrido.titulo} · paso ${indice + 1} de ${recorrido.pasos.length}`;

    const texto = document.createElement("p");
    texto.className = "o_cd_guia_texto";
    texto.textContent = paso.texto;

    const espera = document.createElement("p");
    espera.className = "o_cd_guia_espera";
    espera.textContent = "Si no ves dónde, espera un momento a que cargue la pantalla.";

    const botones = document.createElement("div");
    botones.className = "o_cd_guia_botones";
    botones.append(boton("Salir de la guía", "o_cd_guia_salir", salirDelRecorrido));
    const ultimo = indice === recorrido.pasos.length - 1;
    if (paso.accion === "leer") {
        botones.append(
            boton(ultimo ? "Terminar" : "Siguiente", "o_cd_guia_si", () => {
                if (ultimo) {
                    salirDelRecorrido();
                } else {
                    avanzar(indice + 1);
                }
            })
        );
    }

    globo.append(cabeza, texto, espera, botones);
    document.body.append(globo);
}

function colocar(el, paso) {
    const margen = 12;
    const ancho = window.innerWidth;
    const alto = window.innerHeight;
    if (!el) {
        // Sin elemento a la vista: el globo se queda en una esquina con el texto del paso.
        if (marco) {
            marco.style.display = "none";
        }
        globo.classList.add("o_cd_guia_suelto");
        globo.style.left = "";
        globo.style.top = "";
        return;
    }
    globo.classList.remove("o_cd_guia_suelto");
    if (!marco) {
        marco = document.createElement("div");
        marco.className = "o_cd_guia_marco";
        document.body.append(marco);
    }
    marco.style.display = "";
    const caja = el.getBoundingClientRect();
    Object.assign(marco.style, {
        left: `${caja.left - 6}px`,
        top: `${caja.top - 6}px`,
        width: `${caja.width + 12}px`,
        height: `${caja.height + 12}px`,
    });
    const g = globo.getBoundingClientRect();
    const dentro = (valor, minimo, maximo) => Math.min(Math.max(minimo, valor), maximo);
    let top;
    let left;
    const cabeDerecha = caja.right + margen + g.width <= ancho - margen;
    if (paso.lado === "derecha" && cabeDerecha) {
        // A un lado, cuando abajo hay algo que la persona necesita tocar (como «Agregar una línea»).
        top = caja.top + caja.height / 2 - g.height / 2;
        left = caja.right + margen;
    } else if (caja.bottom + margen + g.height <= alto - margen) {
        // Abajo del elemento.
        top = caja.bottom + margen;
        left = caja.left + caja.width / 2 - g.width / 2;
    } else if (caja.top - margen - g.height >= margen) {
        // Arriba.
        top = caja.top - g.height - margen;
        left = caja.left + caja.width / 2 - g.width / 2;
    } else if (cabeDerecha) {
        // Elementos altos (un diálogo): a la derecha, para no tapar el QR.
        top = caja.top;
        left = caja.right + margen;
    } else if (caja.left - margen - g.width >= margen) {
        // O a la izquierda.
        top = caja.top;
        left = caja.left - g.width - margen;
    } else {
        // Sin lugar afuera (pantallas chicas): abajo de la pantalla, encima del elemento.
        top = alto - g.height - margen;
        left = caja.left + caja.width / 2 - g.width / 2;
    }
    globo.style.left = `${dentro(left, margen, ancho - g.width - margen)}px`;
    globo.style.top = `${dentro(top, margen, alto - g.height - margen)}px`;
}

function avanzar(indice) {
    const estado = leerEstado();
    if (!estado) {
        return;
    }
    const recorrido = RECORRIDOS[estado.id];
    if (!recorrido || indice >= recorrido.pasos.length) {
        salirDelRecorrido();
        return;
    }
    guardarEstado({ ...estado, paso: indice });
    revisar();
}

// ---------- Vuelta: cada cuarto de segundo revisa qué paso toca y dónde está ----------

function revisar() {
    const estado = leerEstado();
    const recorrido = estado && RECORRIDOS[estado.id];
    if (!recorrido) {
        if (globo) {
            quitarDibujo();
        }
        return;
    }
    let indice = Math.max(0, Number(estado.paso) || 0);
    // Pasos opcionales que no aparecen (la caja ya estaba abierta): si ya se ve un paso posterior, se saltan.
    if (recorrido.pasos[indice]?.opcional && !buscar(recorrido.pasos[indice])) {
        let siguiente = indice;
        while (recorrido.pasos[siguiente]?.opcional && !buscar(recorrido.pasos[siguiente])) {
            siguiente++;
        }
        if (buscar(recorrido.pasos[siguiente])) {
            indice = siguiente;
        }
    }
    if (indice >= recorrido.pasos.length) {
        salirDelRecorrido();
        return;
    }
    if (indice !== estado.paso) {
        guardarEstado({ ...estado, paso: indice });
    }
    const paso = recorrido.pasos[indice];
    if (actual.id !== estado.id || actual.indice !== indice || !globo || !globo.isConnected) {
        armarGlobo(recorrido, indice, paso);
        actual = { id: estado.id, indice, el: null };
    }
    const el = buscar(paso);
    if (el && el !== actual.el) {
        el.scrollIntoView({ block: "center", inline: "nearest" });
    }
    actual.el = el;
    colocar(el, paso);
}

// Un toque en el elemento señalado (en fase de captura, antes que la pantalla) pasa al paso siguiente.
// No se detiene el toque: la pantalla hace lo de siempre.
document.addEventListener(
    "click",
    (ev) => {
        const estado = leerEstado();
        const recorrido = estado && RECORRIDOS[estado.id];
        const paso = recorrido?.pasos[estado.paso];
        if (paso?.accion === "click" && actual.el && actual.el.contains(ev.target)) {
            guardarEstado({ ...estado, paso: estado.paso + 1 });
        }
    },
    true
);

window.setInterval(revisar, 250);
window.addEventListener("storage", (ev) => ev.key === CLAVE && revisar());
