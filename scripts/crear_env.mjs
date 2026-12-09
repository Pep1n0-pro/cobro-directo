// Crea el archivo .env con claves aleatorias, sin mostrarlas en pantalla.
// Si .env ya existe, solo agrega las variables que falten (nunca cambia las que ya tienen valor).
// Uso: node scripts/crear_env.mjs
import { randomBytes } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..');
const rutaEnv = join(raiz, '.env');
const rutaEjemplo = join(raiz, '.env.example');

const aleatoria = (bytes = 24) => randomBytes(bytes).toString('base64url');
// Clave Fernet: 32 bytes en base64 urlsafe (con relleno "=")
const claveFernet = () => randomBytes(32).toString('base64').replace(/\+/g, '-').replace(/\//g, '_');

const generadas = {
  POSTGRES_PASSWORD: aleatoria,
  ODOO_MASTER_PASSWORD: aleatoria,
  ODOO_ADMIN_PASSWORD: () => aleatoria(12),
  COBRO_DIRECTO_CLAVE_MAESTRA: claveFernet,
};

const leer = (ruta) =>
  existsSync(ruta) ? readFileSync(ruta, 'utf8').replace(/\r\n/g, '\n').split('\n') : [];

const actual = new Map();
for (const linea of leer(rutaEnv)) {
  const m = linea.match(/^([A-Z0-9_]+)=(.*)$/);
  if (m) actual.set(m[1], m[2]);
}

const salida = [];
const llenadas = [];
for (const linea of leer(rutaEjemplo)) {
  const m = linea.match(/^([A-Z0-9_]+)=(.*)$/);
  if (!m) {
    salida.push(linea);
    continue;
  }
  const [, nombre, porDefecto] = m;
  let valor = actual.get(nombre);
  if (valor === undefined || valor === '') {
    if (generadas[nombre]) {
      valor = generadas[nombre]();
      llenadas.push(nombre);
    } else {
      valor = valor ?? porDefecto;
    }
  }
  actual.delete(nombre);
  salida.push(`${nombre}=${valor}`);
}
// Variables que existían en .env pero no en el ejemplo: se conservan al final
for (const [nombre, valor] of actual) salida.push(`${nombre}=${valor}`);

writeFileSync(rutaEnv, salida.join('\n').replace(/\n*$/, '\n'), 'utf8');
console.log(
  llenadas.length
    ? `.env listo. Generé: ${llenadas.join(', ')} (no se muestran).`
    : '.env listo. No hubo que generar nada.'
);
