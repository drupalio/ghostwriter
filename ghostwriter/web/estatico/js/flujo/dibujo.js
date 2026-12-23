/** El dibujo del flujo: las cajas, las flechas y sus rótulos, donde dice el plano. */

import { elSvg } from '../base/dom.js';
import { mirada } from './datos.js';
import { ANCHO_DE_NODO, hacerPlano } from './plano.js';
import { colocarRotulos, trazar } from './trazos.js';

/**
 *   diagrama  { nodos, flechas }
 *   elegida   la caja elegida, o null: se apaga todo lo que no la toca
 *   entero    encogerlo para que quepa todo
 *   elegir    qué hacer al pulsar una caja
 */
export function dibujarFlujo({ nodos, flechas }, { elegida, entero, elegir }) {
  const plano = hacerPlano(nodos, flechas, mirada.datos.orden),
    { izquierda, ancho, alto } = plano,
    // los caminos posibles, por encima de lo escrito
    trazadas = trazar(plano).sort((una, otra) => esCamino(una.flecha) - esCamino(otra.flecha)),
    cerca = cercaDe(elegida, flechas),
    laToca = (flecha) => !elegida || tocaA(elegida, flecha, cerca);
  return elSvg(
    'svg',
    {
      viewBox: `${izquierda - 8} 0 ${ancho} ${alto}`,
      style: entero ? 'width:100%' : `width:${ancho}px;max-width:max(100%,${Math.round(ancho * 0.72)}px);height:auto`,
      role: 'group',
      'aria-label': 'Flujo de las escenas',
    },
    elSvg('g', {}, ...trazadas.map((trazada) => dibujarFlecha(trazada, elegida, laToca))),
    ...nodos.map(({ id }) => dibujarCaja(plano.cajas[id], { elegida, lejos: !!elegida && !cerca.has(id), elegir })),
    elSvg(
      'g',
      {},
      ...colocarRotulos(trazadas, plano, laToca).map(({ flecha, x, y }) =>
        elSvg('text', { x, y, class: 'fl-t ' + flecha.tipo }, flecha.texto),
      ),
    ),
  );
}

const esCamino = (flecha) => flecha.tipo === 'camino';
const esCaminoLaCaja = (id) => id.startsWith('c:');
const esEscena = (id) => id.startsWith('e:');

/** La caja elegida y las que une; si es una escena, también adonde llevan sus caminos posibles. */
function cercaDe(elegida, flechas) {
  const cerca = new Set();
  if (!elegida) return cerca;
  cerca.add(elegida);
  for (const { de, a } of flechas) if (de === elegida || a === elegida) cerca.add(de).add(a);
  if (esEscena(elegida)) for (const { de, a } of flechas) if (esCaminoLaCaja(de) && cerca.has(de)) cerca.add(a);
  return cerca;
}

const tocaA = (elegida, { de, a }, cerca) =>
  de === elegida || a === elegida || (esCaminoLaCaja(de) && cerca.has(de) && cerca.has(a) && esEscena(elegida));

function dibujarFlecha({ flecha, linea, punta: [x, y] }, elegida, laToca) {
  let clase = '';
  if (elegida) clase = laToca(flecha) ? 'cerca' : 'lejos';
  return elSvg(
    'g',
    { class: clase },
    elSvg('title', {}, flecha.largo),
    elSvg('path', { d: linea, class: 'fl-l ' + flecha.tipo }),
    elSvg('polygon', { points: `${x},${y + 7} ${x - 5},${y - 3} ${x + 5},${y - 3}`, class: 'fl-p ' + flecha.tipo }),
  );
}

function dibujarCaja(caja, { elegida, lejos, elegir }) {
  const { id, tipo, texto, giros = [], aposta, renglones, rotulo, giro, centro: x, arriba: y, alto } = caja,
    esElegida = elegida === id,
    seElige = id !== 'fin',
    frase = [rotulo, texto, ...giros].filter(Boolean).join('. '),
    primero = y + (rotulo ? 15 : 3) + 15,
    clases = ['fl', tipo];
  if (aposta && tipo === 'abierto') clases.push('aposta');
  if (esElegida) clases.push('elegido');
  if (lejos) clases.push('lejos');
  return elSvg(
    'g',
    {
      class: clases.join(' '),
      'data-id': id,
      ...(seElige ? { tabindex: 0, role: 'button', 'aria-pressed': esElegida } : {}),
      'aria-label': frase,
      onclick: () => seElige && elegir(id),
      onkeydown: (evento) => {
        if (evento.key === 'Enter' || evento.key === ' ') {
          evento.preventDefault();
          if (seElige) elegir(id);
        } else if (evento.key === 'Escape' && elegida) elegir(elegida);
      },
    },
    elSvg('title', {}, frase),
    elSvg('rect', { x: x - ANCHO_DE_NODO / 2, y, width: ANCHO_DE_NODO, height: alto, rx: redondez(tipo, alto) }),
    ...(rotulo ? [elSvg('text', { class: 'est', x, y: y + 15 }, rotulo)] : []),
    ...renglones.map((renglon, i) => elSvg('text', { x, y: primero + i * 16 }, renglon)),
    ...(giro ? [elSvg('text', { class: 'gi', x, y: y + alto - 8 }, giro)] : []),
  );
}

function redondez(tipo, alto) {
  if (tipo === 'fin' || tipo === 'abierto') return alto / 2;
  return tipo === 'pregunta' ? 14 : 5;
}
