// Tiempo que le queda a un cobro, para leerse de un vistazo: «7:59», «3 h 20 min» o «6 días y 23 h».
// (El QR impreso de una factura dura 7 días: contado en minutos se leía «vence en 10063:08».)
// Las páginas públicas de pago tienen una copia de esta misma regla en su script.
export function formatoRestante(segundos) {
    const s = Math.max(0, Math.floor(segundos));
    if (s < 3600) {
        return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    }
    if (s < 86400) {
        const horas = Math.floor(s / 3600);
        const minutos = Math.floor((s % 3600) / 60);
        return minutos ? `${horas} h ${minutos} min` : `${horas} h`;
    }
    const dias = Math.floor(s / 86400);
    const horas = Math.floor((s % 86400) / 3600);
    const textoDias = dias === 1 ? "1 día" : `${dias} días`;
    return horas ? `${textoDias} y ${horas} h` : textoDias;
}
