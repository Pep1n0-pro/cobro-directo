// Un dibujo con forma de QR que no se puede leer: las QR de verdad de la página solo llevan a los menús de la demo.
// Módulos al azar (con semilla fija, para que siempre salga igual) y los tres «ojos» de las esquinas.
// Se pinta con <path d={QR_FALSO} fill-rule="evenodd" /> en un viewBox de "-1 -1 23 23".
const N = 21;
let semilla = 20261213;
const azar = () => (semilla = (semilla * 16807) % 2147483647) / 2147483647;
const esOjo = (x: number, y: number) => (x < 8 && y < 8) || (x > N - 9 && y < 8) || (x < 8 && y > N - 9);
const ojo = (x: number, y: number) => `M${x} ${y}h7v7h-7zM${x + 1} ${y + 1}v5h5v-5zM${x + 2} ${y + 2}h3v3h-3z`;

let modulos = '';
for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (!esOjo(x, y) && azar() < 0.45) modulos += `M${x} ${y}h1v1h-1z`;

export const QR_FALSO = modulos + ojo(0, 0) + ojo(N - 7, 0) + ojo(0, N - 7);
