/** El dibujo del Grafo: los puntos, las líneas que los unen y la leyenda. */

import { $, el, elSvg } from '../base/dom.js';
import { colocarPuntos } from './fuerzas.js';
import { irAlDestino, irAlPunto } from './ir.js';
import { dejarMover, encajar, hacerMovible, ponerEnLienzo } from './lienzo.js';
import { DE_ESTRUCTURA, TIPOS, colorDe } from './tipos.js';

const CABEN = 250; // puntos; a partir de ahí se queda con los más unidos

export function dibujarGrafo(grafo) {
  const svg = $('nv-svg');
  svg.replaceChildren();
  $('nv-leyenda').replaceChildren();
  ponerEnLienzo(null);
  $('nv-vacio').hidden = !!grafo?.nodos.length;
  if (!grafo?.nodos.length) return;
  const ancho = svg.clientWidth || 800,
    alto = svg.clientHeight || 600,
    { puntos, aristas } = losQueCaben(grafo),
    deId = new Map(puntos.map((punto) => [punto.id, punto])),
    pares = [...juntarPorPares(aristas).values()].map((par) => ({ ...par, a: deId.get(par.a), de: deId.get(par.de) }));
  colocarPuntos(puntos, aristas, ancho, alto);
  const lineas = pares.map((par) => dibujarPar(par, deId, pares.length <= 40)),
    nodos = puntos.map((punto) => dibujarPunto(punto, puntos.length <= 30));
  svg.append(
    elSvg('defs', {}, puntaDeFlecha()),
    elSvg('g', {}, ...lineas.map((linea) => linea.grupo)),
    elSvg('g', {}, ...nodos.map((nodo) => nodo.grupo)),
  );
  const situar = () => {
    for (const { grupo, punto } of nodos) grupo.setAttribute('transform', `translate(${punto.x},${punto.y})`);
    lineas.forEach(situarLinea);
  };
  situar();
  ponerEnLienzo({
    puntos,
    ancho,
    alto,
    recolocar: () => {
      colocarPuntos(puntos, aristas, ancho, alto);
      situar();
      encajar();
    },
  });
  for (const nodo of nodos) dejarMover(nodo, { situar, abrir: () => irAlPunto(nodo.punto.id) });
  hacerMovible(svg);
  $('nv-leyenda').replaceChildren(...leyenda(puntos, grafo.nodos.length - puntos.length));
}

/** Los puntos que se dibujan, con cuántas líneas tiene cada uno (`grado`), y las aristas entre ellos. */
function losQueCaben({ nodos, aristas }) {
  const grado = new Map();
  for (const { de, a } of aristas) for (const id of [de, a]) grado.set(id, (grado.get(id) || 0) + 1);
  let puntos = nodos.map((nodo) => ({ ...nodo, grado: grado.get(nodo.id) || 0 }));
  if (puntos.length > CABEN)
    puntos = puntos.sort((uno, otro) => !!otro.foco - !!uno.foco || otro.grado - uno.grado).slice(0, CABEN);
  const estan = new Set(puntos.map((punto) => punto.id));
  return { puntos, aristas: aristas.filter(({ de, a }) => estan.has(de) && estan.has(a) && de !== a) };
}

/** Entre dos puntos se dibuja una sola línea, aunque los unan varias cosas: { de, a, todas, vuelta }. */
function juntarPorPares(aristas) {
  const pares = new Map();
  for (const arista of aristas) {
    const { de, a } = arista,
      clave = [de, a].sort().join('\0');
    if (!pares.has(clave)) pares.set(clave, { de, a, todas: [], vuelta: false });
    const par = pares.get(clave);
    par.todas.push(arista);
    if (de !== par.de) par.vuelta = true;
  }
  return pares;
}

const recortar = (texto, largo) => (texto.length > largo ? texto.slice(0, largo - 1) + '…' : texto);

const puntaDeFlecha = () =>
  elSvg(
    'marker',
    {
      id: 'nv-flecha',
      viewBox: '0 0 10 10',
      refX: 10,
      refY: 5,
      markerWidth: 7,
      markerHeight: 7,
      orient: 'auto-start-reverse',
    },
    elSvg('path', { d: 'M0,0 L10,5 L0,10 z', class: 'nv-punta' }),
  );

// Las líneas

const FLECHA = 'url(#nv-flecha)';

function dibujarPar({ de, a, todas, vuelta }, deId, conRotulo) {
  const sinSentido = todas.every((arista) => arista.simetrica), // une, pero no va de uno a otro
    flechas = { 'marker-end': FLECHA, ...(vuelta ? { 'marker-start': FLECHA } : {}) },
    linea = elSvg('line', sinSentido ? {} : flechas),
    zona = elSvg('line', { class: 'toque' }), // más ancha y transparente, para acertar al pulsar
    detalle = todas.map((arista) => decirArista(arista, deId)).join('\n'),
    grupo = elSvg('g', { class: 'nv-a', onclick: () => abrirLinea(de, a) }, linea, zona, elSvg('title', {}, detalle));
  if (sinSentido) linea.style.strokeWidth = 1 + Math.sqrt(Math.max(...todas.map((arista) => arista.peso || 1))) * 0.6;
  let rotulo = null;
  if (conRotulo && !sinSentido) {
    const tipos = [...new Set(todas.map((arista) => arista.tipo))].join(' · ');
    rotulo = elSvg('text', {}, recortar(tipos, 30));
    grupo.append(rotulo);
  }
  return { de, a, linea, zona, rotulo, grupo };
}

const decirArista = ({ de, a, tipo, escena, veces }, deId) =>
  `${deId.get(de).nombre} — ${tipo} → ${deId.get(a).nombre}` +
  (escena != null ? ` · escena ${escena}` : '') +
  (veces > 1 ? ` · ${veces} veces` : '');

/** Una línea abre lo que une: la relación entre los dos o, si uno solo dice dónde está algo, ese. */
function abrirLinea(de, a) {
  if (de.tipo === 'capa' || a.tipo === 'capa') return irAlPunto((a.foco ? de : a).id);
  if (!DE_ESTRUCTURA.has(de.tipo) && !DE_ESTRUCTURA.has(a.tipo))
    return irAlDestino({ vista: 'relacion', args: de.id + '|' + a.id });
  if (de.foco) return irAlPunto(a.id);
  if (a.foco) return irAlPunto(de.id);
  irAlPunto((DE_ESTRUCTURA.has(de.tipo) ? de : a).id);
}

/** De borde a borde de los dos círculos, con el rótulo en medio. */
function situarLinea({ de, a, linea, zona, rotulo }) {
  const dx = a.x - de.x,
    dy = a.y - de.y,
    largo = Math.hypot(dx, dy) || 1,
    alSalir = radioDe(de),
    alLlegar = radioDe(a) + 3,
    x1 = de.x + (dx / largo) * alSalir,
    y1 = de.y + (dy / largo) * alSalir,
    x2 = a.x - (dx / largo) * alLlegar,
    y2 = a.y - (dy / largo) * alLlegar;
  for (const trazo of [linea, zona])
    for (const [nombre, valor] of Object.entries({ x1, y1, x2, y2 })) trazo.setAttribute(nombre, valor);
  rotulo?.setAttribute('x', (x1 + x2) / 2);
  rotulo?.setAttribute('y', (y1 + y2) / 2 - 3);
}

// Los puntos

const SIEMPRE_CON_NOMBRE = ['personaje', 'lugar', 'capitulo', 'capa', 'hilo', 'historia'];

const radioDe = ({ grado, foco, tipo }) =>
  6 + Math.min(10, Math.sqrt(grado) * 2.2) + (foco ? 3 : 0) + (tipo === 'capa' ? 8 : 0);

function dibujarPunto(punto, hayPocos) {
  const { id, tipo, foco, grado } = punto,
    nombre = punto.nombre || id,
    radio = radioDe(punto),
    circulo = elSvg('circle', { r: radio }),
    destaca = hayPocos || foco || grado >= 3 || SIEMPRE_CON_NOMBRE.includes(tipo),
    grupo = elSvg(
      'g',
      {
        class: 'nv-n' + (foco ? ' foco' : ''),
        tabindex: 0,
        role: 'link',
        onkeydown: (evento) => {
          if (evento.key === 'Enter') irAlPunto(id);
        },
      },
      circulo,
      elSvg('text', { x: radio + 4, y: 4, ...(destaca ? {} : { class: 'tenue' }) }, recortar(nombre, 28)),
      elSvg('title', {}, `${nombre}\n${TIPOS[tipo] || tipo}`),
    );
  circulo.style.fill = colorDe(punto);
  return { punto, grupo };
}

/** Cuántos hay de cada tipo, con su color. `fuera`: los que no caben. */
function leyenda(puntos, fuera) {
  const cuantos = new Map();
  for (const { tipo } of puntos) if (tipo !== 'capa') cuantos.set(tipo, (cuantos.get(tipo) || 0) + 1);
  const deTipo = ([tipo, numero]) => {
    const muestra = el('span', {}, `${TIPOS[tipo] || tipo} ${numero}`);
    muestra.style.setProperty('--c', colorDe({ tipo }));
    return muestra;
  };
  const soloCapas =
    'Cada línea une dos capas que comparten puntos; cuanto más gruesa, más comparten. Pulsa una capa para abrirla.';
  return [
    ...(cuantos.size ? [...cuantos].map(deTipo) : [el('span', {}, soloCapas)]),
    ...(fuera ? [el('span', {}, `(y ${fuera} más: filtra para verlos)`)] : []),
  ];
}
