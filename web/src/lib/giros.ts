// Los tres negocios de ejemplo de la demo (mismos productos y precios que en Odoo).
// La escena del mostrador es la misma para los tres; cambian el decorado, el menú y el último paso.

export type IdGiro = 'panaderia' | 'sushi' | 'cine';

export interface Producto { foto: string; nombre: string; precio: string }
export interface Giro {
  id: IdGiro;
  etiqueta: string;          // botón del selector
  negocio: string;           // nombre del negocio de ejemplo
  lema: string;              // texto del letrero del QR
  menu: Producto[];          // lo que se ve en el celular
  elegido: string;           // lo que pide el cliente en la escena
  monto: string;             // lo que paga en la escena (ilustrativo; la demo cobra $0.01)
  final: { titulo: string; texto: string };       // paso 6
  ticket: { tipo: string; lineas: string[] };      // lo que sale de la impresora
  colores: { acento: string; fondo: string };
}

export const GIROS: Giro[] = [
  {
    id: 'panaderia', etiqueta: 'Panadería', negocio: 'Panadería La Vecina', lema: 'Pide desde tu celular',
    menu: [
      { foto: 'pan_concha', nombre: 'Concha', precio: '$10' },
      { foto: 'pan_cuerno', nombre: 'Cuerno', precio: '$12' },
      { foto: 'pan_dona', nombre: 'Dona de chocolate', precio: '$14' },
      { foto: 'pan_cafe_olla', nombre: 'Café de olla', precio: '$25' },
    ],
    elegido: 'Concha', monto: '$10.00',
    final: { titulo: 'Pasa por su pedido, sin fila', texto: 'El mostrador ya no se detiene a cobrar: despacha con un flujo constante y entrega a quien muestre su número.' },
    ticket: { tipo: 'PEDIDO', lineas: ['Panadería La Vecina', 'Número S4', '1 × Concha', 'Pagado con CoDi ✓'] },
    colores: { acento: '#f5b94a', fondo: '#2a1d12' },
  },
  {
    id: 'sushi', etiqueta: 'Barra de sushi', negocio: 'Barra Umi · Sushi', lema: 'Pide desde tu lugar',
    menu: [
      { foto: 'sushi_california', nombre: 'Rollo California', precio: '$145' },
      { foto: 'sushi_nigiri', nombre: 'Nigiri de salmón', precio: '$85' },
      { foto: 'sushi_edamame', nombre: 'Edamames', precio: '$70' },
      { foto: 'sushi_te', nombre: 'Té verde', precio: '$35' },
    ],
    elegido: 'Rollo California', monto: '$145.00',
    final: { titulo: 'La comanda entra pagada', texto: 'Una sola persona puede atender su barra: cocina y entrega, sin manejar dinero.' },
    ticket: { tipo: 'COMANDA', lineas: ['Barra Umi · Sushi', 'Número S4', '1 × Rollo California', 'Pagado con CoDi ✓'] },
    colores: { acento: '#f87171', fondo: '#1c1416' },
  },
  {
    id: 'cine', etiqueta: 'Cine', negocio: 'Cine Luna', lema: 'Pide desde tu butaca',
    menu: [
      { foto: 'cine_boleto', nombre: 'Boleto · Sala 1 · 19:30', precio: '$80' },
      { foto: 'cine_palomitas', nombre: 'Palomitas grandes', precio: '$95' },
      { foto: 'cine_refresco', nombre: 'Refresco grande', precio: '$65' },
      { foto: 'cine_nachos', nombre: 'Nachos con queso', precio: '$85' },
    ],
    elegido: 'Boleto · Sala 1 · 19:30', monto: '$80.00',
    final: { titulo: 'Sale su boleto impreso', texto: 'Sin kioscos ni pantallas de autoservicio: lo único físico es la impresora del ticket. O se queda en digital, en su celular.' },
    ticket: { tipo: 'BOLETO', lineas: ['Cine Luna', 'Sala 1 · Función 19:30', 'Número S4', 'Pagado con CoDi ✓'] },
    colores: { acento: '#a78bfa', fondo: '#15122a' },
  },
];

export const PASOS = [
  { titulo: 'Escanea el QR del mostrador', texto: 'Con la cámara del celular, sin instalar nada: se abre el menú del negocio.' },
  { titulo: 'Pide desde su lugar', texto: 'Elige del menú en su celular y toca «Pagar». Nadie hace fila.' },
  { titulo: 'Paga con CoDi desde su banco', texto: 'El cobro le llega a la app de su banco y lo acepta. Si ya pagó antes, el cobro le llega solo.' },
  { titulo: 'pey avisa y Cobro Directo comprueba', texto: 'El aviso llega firmado: se verifica la firma y se confirma el monto con la API de pey antes de aplicar el pago.' },
  { titulo: 'La caja se pone en verde', texto: 'El pedido llega pagado, con su número para recoger. Nadie cobró y nadie revisó el banco.' },
] as const;
