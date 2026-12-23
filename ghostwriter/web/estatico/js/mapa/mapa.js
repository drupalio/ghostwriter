/** La vista «Línea de tiempo»: un calendario con las escenas y dónde está cada personaje en cada una. */

import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { ir } from '../historia/ir.js';
import { problemasDe } from '../historia/problemas.js';
import { calendario } from './calendario.js';

/** Los choques que hablan de cuándo o dónde pasa algo. */
const DE_TIEMPO_O_LUGAR = ['tiempo', 'lugar', 'edad', 'vida', 'identidad'];

export function pintarMapa() {
  const { orden, escenas, personajes } = estado.historia,
    enOrden = [...escenas];
  if (estado.cronologico) enOrden.sort((una, otra) => orden.indexOf(una.id) - orden.indexOf(otra.id));
  $('mapa').replaceChildren(
    el('div', { class: 'titular' }, el('h1', {}, '¿Cuándo y dónde pasa cada cosa?')),
    el(
      'p',
      { class: 'dato guia' },
      'Sale de lo que anotas en cada escena: cuándo pasa, dónde y quién está. Aquí ves si alguien está en dos sitios a la vez, si no le da tiempo a viajar o si una fecha o una edad no cuadran.',
    ),
    problemasDe(
      (aviso) => aviso.clase === 'choque' && DE_TIEMPO_O_LUGAR.includes(aviso.tipo),
      'Todo cuadra: nadie está en dos sitios a la vez y las fechas y las edades encajan.',
    ),
    calendario(),
    el(
      'div',
      { class: 'titular', style: 'margin-top:24px;justify-content:flex-start;gap:8px' },
      el('h2', { style: 'margin:0' }, '¿Dónde está cada personaje?'),
      botonDeOrden('Como en el libro', false),
      botonDeOrden('Por fecha', true),
    ),
    el(
      'p',
      { class: 'dato' },
      'Una fila por personaje. Cada casilla dice dónde está en esa escena; si está vacía, no sale. En rojo, lo que no cuadra. Pulsa una casilla para ir a la escena.' +
        (estado.cronologico ? ' Las escenas sin fecha siguen el orden del libro.' : ''),
    ),
    el(
      'table',
      {},
      el(
        'thead',
        {},
        el(
          'tr',
          {},
          el('th'),
          ...enOrden.map(({ id, titulo, cuando }) =>
            el('th', { scope: 'col' }, `${id}. ${titulo}`, el('small', {}, cuando || 'sin fecha')),
          ),
        ),
      ),
      el(
        'tbody',
        {},
        ...personajes.map((personaje) =>
          el('tr', {}, el('th', { scope: 'row' }, personaje), ...enOrden.map((escena) => casilla(escena, personaje))),
        ),
      ),
    ),
  );
}

const botonDeOrden = (texto, cronologico) =>
  el(
    'button',
    {
      'aria-pressed': estado.cronologico === cronologico,
      onclick: () => {
        estado.cronologico = cronologico;
        pintarMapa();
      },
    },
    texto,
  );

const casilla = (escena, personaje) =>
  escena.presentes.includes(personaje)
    ? el(
        'td',
        { class: noCuadra(escena, personaje) ? 'choque' : '' },
        el('button', { onclick: () => ir(escena.id) }, escena.lugar || 'sin lugar'),
      )
    : el('td');

/** ¿Hay en la escena un choque de ese personaje, o uno que no nombre a nadie? */
const noCuadra = (escena, personaje) =>
  estado.historia.avisos.some(
    ({ clase, hechos, motivo }) =>
      clase === 'choque' &&
      hechos.some((hecho) => hecho.escena === escena.id) &&
      (motivo.includes(personaje) || !estado.historia.personajes.some((otro) => motivo.includes(otro))),
  );
