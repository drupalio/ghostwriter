/** El dibujo de los personajes: el elegido en el centro, los demás alrededor, y lo que hay entre ellos. */

import { preguntar } from '../base/dialogos.js';
import { $, el, elSvg, puntoEnSvg } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { FICHA } from '../formularios/tablas.js';
import { hasta, pos, vinculoEn } from '../historia/momento.js';
import { guardarPosicion, posiciones } from './posiciones.js';

const ANCHO = 760;
const ALTO = 500;
const RADIO = 190; // a qué distancia del centro están los demás
const RADIO_DE_NODO = 28;
const CERCA = 36; // a esta distancia de otro personaje, se suelta sobre él
const SIN_TEMBLOR = 6; // por debajo de esto es una pulsación, no un arrastre

/** `repintar`: qué hacer cuando se elige o se mueve a alguien. */
export function grafoDePersonajes(personajes, momento, repintar) {
  const lugar = repartir(personajes),
    alturas = Object.values(lugar).map(([, y]) => y),
    arriba = Math.min(...alturas) - 60,
    abajo = Math.max(...alturas) + 70,
    svg = elSvg('svg', {
      viewBox: `0 ${arriba} ${ANCHO} ${abajo - arriba}`,
      role: 'group',
      'aria-label': 'Grafo de personajes',
    });
  personajes.forEach((uno, i) => {
    for (const otro of personajes.slice(i + 1)) {
      const union = unionEntre(uno, otro, lugar, momento);
      if (union) svg.append(union);
    }
  });
  const nodos = {};
  for (const personaje of personajes) {
    nodos[personaje] = nodo(personaje, lugar[personaje], repintar);
    svg.append(nodos[personaje]);
  }
  for (const personaje of personajes) hacerArrastrable(personaje, { svg, nodos, lugar, repintar });
  return svg;
}

/** El elegido, en el centro; los demás, en un óvalo alrededor o donde los dejó quien escribe. */
function repartir(personajes) {
  const centro = [ANCHO / 2, ALTO / 2 - 10],
    otros = personajes.filter((personaje) => personaje !== estado.personaje),
    lugar = { [estado.personaje]: centro },
    movidos = posiciones();
  otros.forEach((personaje, i) => {
    const angulo = -Math.PI / 2 + ((i + 0.5) * 2 * Math.PI) / otros.length;
    lugar[personaje] = [centro[0] + RADIO * 1.6 * Math.cos(angulo), centro[1] + RADIO * Math.sin(angulo)];
  });
  for (const personaje of personajes) if (movidos[personaje]) lugar[personaje] = movidos[personaje];
  return lugar;
}

// Lo que hay entre dos

/** La línea, las flechas y los nombres de lo que une a dos personajes; null si no los une nada. */
function unionEntre(uno, otro, lugar, momento) {
  const { relaciones, mismos, escenas } = estado.historia,
    todas = [...relaciones, ...mismos.map((mismo) => ({ ...mismo, sonUno: true }))],
    suyas = todas.filter(({ a, b }) => (a === uno && b === otro) || (a === otro && b === uno)),
    dichas = hasta(suyas, momento),
    ida = vinculoEn(uno, otro, momento),
    vuelta = vinculoEn(otro, uno, momento),
    coinciden = escenas.some(
      ({ id, presentes }) => pos(id) <= momento && presentes.includes(uno) && presentes.includes(otro),
    );
  if (!dichas.length && !ida && !vuelta && !coinciden) return null;
  const esDelElegido = uno === estado.personaje || otro === estado.personaje,
    [x1, y1] = lugar[uno],
    [x2, y2] = lugar[otro],
    grupo = elSvg('g', { class: esDelElegido ? '' : 'apagado' });
  if (dichas.length || !(ida || vuelta))
    grupo.append(elSvg('line', { x1, y1, x2, y2, class: 'junta', 'stroke-width': dichas.length ? 2 : 1 }));
  if (!esDelElegido) return grupo;
  if (ida) grupo.append(...flecha(lugar[uno], lugar[otro], ida));
  if (vuelta) grupo.append(...flecha(lugar[otro], lugar[uno], vuelta));
  dichas.forEach(({ a, b, tipo, sonUno }, i) => {
    const y = (y1 + y2) / 2 + 5 + (i - (dichas.length - 1) / 2) * 17,
      texto = sonUno ? `${a} y ${b} son la misma persona` : `${a}, ${tipo} ${b}`;
    grupo.append(elSvg('text', { class: 'rel', x: (x1 + x2) / 2, y }, texto));
  });
  return grupo;
}

/**
 * La flecha curva de lo que uno siente por otro: el lazo, la punta y las palabras.
 * Va por un lado de la recta que los une, para que la de vuelta quepa por el otro.
 */
function flecha([x1, y1], [x2, y2], vinculo) {
  const { afecto, confianza } = vinculo,
    { escalas } = estado.historia,
    largo = Math.hypot(x2 - x1, y2 - y1),
    [ux, uy] = [(x2 - x1) / largo, (y2 - y1) / largo], // hacia dónde va
    [nx, ny] = [-uy, ux], // hacia el lado
    SEPARACION = 10,
    CURVA = 26,
    desde = [x1 + ux * 30 + nx * SEPARACION, y1 + uy * 30 + ny * SEPARACION],
    hasta = [x2 - ux * 38 + nx * SEPARACION, y2 - uy * 38 + ny * SEPARACION],
    codo = [(desde[0] + hasta[0]) / 2 + nx * CURVA, (desde[1] + hasta[1]) / 2 + ny * CURVA],
    color = afecto > 0 ? 'bien' : afecto < 0 ? 'mal' : '';
  return [
    elSvg('path', {
      d: `M${desde}Q${codo} ${hasta}`,
      class: 'lazo ' + color,
      'stroke-width': 1.5 + Math.abs(afecto || 0) * 0.8,
      ...(confianza < 0 ? { 'stroke-dasharray': '7 5' } : {}),
    }),
    elSvg('polygon', { points: punta(codo, hasta), class: 'punta ' + color }),
    elSvg(
      'text',
      { class: 'sen ' + color, ...juntoALaCurva(desde, codo, hasta, [nx, ny]) },
      afecto != null ? escalas.afecto[afecto] : 'confianza ' + escalas.confianza[confianza],
    ),
  ];
}

/** El triángulo del final de la flecha, en la dirección en que llega. */
function punta(codo, final) {
  const [dx, dy] = [final[0] - codo[0], final[1] - codo[1]],
    largo = Math.hypot(dx, dy),
    [vx, vy] = [dx / largo, dy / largo],
    punto = (adelante, lado) => `${final[0] + vx * adelante - vy * lado},${final[1] + vy * adelante + vx * lado}`;
  return [punto(9, 0), punto(-3, 5.5), punto(-3, -5.5)].join(' ');
}

/** Dónde se escribe: al 30 % de la curva y un poco hacia fuera. */
function juntoALaCurva(desde, codo, hasta, haciaElLado) {
  const T = 0.3,
    enLaCurva = (i) => (1 - T) ** 2 * desde[i] + 2 * T * (1 - T) * codo[i] + T * T * hasta[i] + haciaElLado[i] * 10;
  return { x: enLaCurva(0), y: enLaCurva(1) + 4 };
}

// Los personajes

function elegir(personaje, repintar) {
  estado.personaje = personaje;
  repintar();
}

function nodo(personaje, [x, y], repintar) {
  const esElElegido = personaje === estado.personaje;
  return elSvg(
    'g',
    {
      class: 'nodo' + (esElElegido ? ' activo' : ''),
      tabindex: 0,
      role: 'button',
      'aria-label': personaje + '. Arrástralo sobre otro personaje para unirlos, o a un hueco para moverlo.',
      'aria-pressed': esElElegido,
      onkeydown: (evento) => {
        if (evento.key !== 'Enter' && evento.key !== ' ') return;
        evento.preventDefault();
        elegir(personaje, repintar);
        document.querySelector('.nodo.activo').focus();
      },
    },
    elSvg('title', {}, `${personaje}: pulsa para ver su ficha; arrástralo sobre otro personaje para unirlos`),
    elSvg('circle', { cx: x, cy: y, r: RADIO_DE_NODO }),
    elSvg('text', { x, y: y + 6, class: 'ini' }, personaje[0].toUpperCase()),
    elSvg('text', { x, y: y + 46, class: 'rel', style: 'fill:var(--tinta);font-size:15px' }, personaje),
  );
}

/** Pulsar: ver su ficha. Arrastrar sobre otro: unirlos. Arrastrar a un hueco: dejarlo ahí. */
function hacerArrastrable(personaje, { svg, nodos, lugar, repintar }) {
  const suyo = nodos[personaje],
    [x, y] = lugar[personaje];
  const quienHayEn = (punto) =>
    Object.keys(nodos).find(
      (otro) => otro !== personaje && Math.hypot(lugar[otro][0] - punto.x, lugar[otro][1] - punto.y) < CERCA,
    ) || null;
  suyo.onpointerdown = (evento) => {
    if (evento.button) return;
    const inicio = puntoEnSvg(svg, evento);
    let hilo = null, // la línea que va dejando; si la hay, se está arrastrando
      destino = null;
    suyo.setPointerCapture(evento.pointerId);
    suyo.onpointermove = (evento) => {
      const punto = puntoEnSvg(svg, evento);
      if (!hilo) {
        if (Math.hypot(punto.x - inicio.x, punto.y - inicio.y) < SIN_TEMBLOR) return;
        svg.classList.add('tirando');
        hilo = elSvg('line', { x1: x, y1: y, x2: x, y2: y, class: 'tirando' });
        svg.insertBefore(hilo, svg.firstChild);
      }
      suyo.setAttribute('transform', `translate(${punto.x - x} ${punto.y - y})`);
      hilo.setAttribute('x2', punto.x);
      hilo.setAttribute('y2', punto.y);
      nodos[destino]?.classList.remove('destino');
      destino = quienHayEn(punto);
      nodos[destino]?.classList.add('destino');
    };
    suyo.onpointerup = (evento) => {
      suyo.onpointermove = suyo.onpointerup = null;
      if (!hilo) return elegir(personaje, repintar);
      svg.classList.remove('tirando');
      hilo.remove();
      if (destino) {
        nodos[destino].classList.remove('destino');
        suyo.removeAttribute('transform');
        return unir(personaje, destino);
      }
      const punto = puntoEnSvg(svg, evento);
      guardarPosicion(personaje, [punto.x, punto.y]);
      repintar();
    };
  };
}

async function unir(uno, otro) {
  const loQueSiente = await preguntar(
    `${uno} y ${otro}`,
    'Lo que siente',
    el('p', {}, `¿Qué quieres anotar entre ${uno} y ${otro}?`),
    el(
      'ul',
      { class: 'dato', style: 'margin:0;padding-left:18px' },
      el(
        'li',
        {},
        el('b', {}, 'Lo que siente: '),
        `el afecto y la confianza de ${uno} hacia ${otro} (de ${otro} hacia ${uno} se anota aparte).`,
      ),
      el('li', {}, el('b', {}, 'Su relación: '), 'hermanos, madre e hija, socios, ex pareja…'),
    ),
    el('button', { type: 'button', onclick: () => $('dlg').close('relacion') }, 'Su relación'),
  );
  if (loQueSiente) return hechoNuevo(FICHA, 'Vínculo', [uno, otro]);
  if ($('dlg').returnValue === 'relacion') hechoNuevo(FICHA, 'Relación', [uno, null, otro]);
}
