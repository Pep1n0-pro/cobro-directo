/**
 * Mantiene la pantalla encendida mientras la caja o la pantalla del cliente están abiertas
 * (Screen Wake Lock). Sin esto, una tableta en el mostrador se apaga a los pocos minutos y el
 * cliente ya no ve el QR. Si el navegador no lo permite, no pasa nada.
 */
let bloqueo = null;

async function mantenerEncendida() {
    if (!("wakeLock" in navigator) || document.visibilityState !== "visible" || bloqueo) {
        return;
    }
    try {
        bloqueo = await navigator.wakeLock.request("screen");
        bloqueo.addEventListener("release", () => {
            bloqueo = null;
        });
    } catch {
        // Por ejemplo, con el ahorro de batería activado: la pantalla se apaga como siempre
    }
}

// El navegador suelta el bloqueo al cambiar de pestaña o apagar la pantalla: se pide otra vez al volver
document.addEventListener("visibilitychange", mantenerEncendida);
mantenerEncendida();
