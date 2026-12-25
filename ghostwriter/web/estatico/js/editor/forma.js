/** La forma del poema del cursor (soneto, romance, haiku…): se elige de una lista y se escribe sola en el plan. */

import { decirUnRato, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { cambiarLineas } from './anotar.js';
import { poemaMedido } from './medida.js';
import { escenaDelCursor } from './textos.js';
import { comillas, entrecomillar } from '../formularios/opciones.js';

const LIBRE = 'libre';
/** La de los poemas que no dicen otra: la que se pide para todo el libro, o la de su género. */
const laDelLibro = () => estado.historia.como.lleva.find(({ clave }) => clave === 'forma')?.es ?? LIBRE;
const LINEA = /^\s*(?:::\s*)?forma\s+("[^"]*"|\S+)\s*$/;

/** Para la paleta (paleta.js). */
export function laForma() {
  const id = escenaDelCursor() ?? estado.editor.escenas.ghost[0]?.id ?? null,
    poema = poemaMedido(id),
    actual = laEscrita(id) ?? laDelLibro();
  return {
    datos: [id, actual, poema?.parece, poema?.de_todos, estado.historia.formas],
    partes: () => (id ? elegirForma(id, poema, actual) : [cuandoNoHay()]),
  };
}

const cuandoNoHay = () =>
  el('p', { class: 'dato' }, conSuNombre('Escribe el primer verso y aquí podrás elegir la forma de la escena.'));

function elegirForma(id, poema, actual) {
  const { formas, escenas } = estado.historia,
    titulo = escenas.find((escena) => escena.id === id)?.titulo,
    suya = formas.find(({ clave }) => clave === actual),
    elegir = (clave) => ponerForma(id, clave);
  return [
    el('h2', {}, titulo ? `Forma de «${titulo}»` : conSuNombre(`Forma de la escena ${id}`)),
    el(
      'select',
      {
        class: 'elegir-forma',
        'aria-label': conSuNombre('Forma de la escena'),
        onchange: ({ target }) => elegir(target.value),
      },
      el('option', { value: LIBRE, selected: !suya }, 'Verso libre'),
      ...formas.map(({ clave, nombre }) => el('option', { value: clave, selected: clave === actual }, nombre)),
    ),
    el('p', { class: 'dato' }, suya ? `${suya.dice}.` : 'Sin medida ni rima fijas. Al margen, cuánto mide cada verso.'),
    laDelLibro() !== LIBRE && !laEscrita(id)
      ? el('p', { class: 'dato' }, 'Es la de todo el texto, si no eliges otra.')
      : null,
    ...(poema?.de_todos ?? []).map((falta) => el('p', { class: 'falta' }, `${falta}.`)),
    poema?.parece
      ? el(
          'p',
          { class: 'dato' },
          `Mide y rima como «${poema.parece.nombre}». `,
          el('button', { class: 'ir', onclick: () => elegir(poema.parece.clave) }, 'Usar esa forma'),
        )
      : null,
  ];
}

/** Dónde está escrita: { cual, linea (contando desde 0), clave }, o null. */
function dondeEsta(id) {
  for (const cual of ['ghost', 'md']) {
    const lineas = estado.editor[cual]?.texto.split('\n') ?? [],
      escenas = estado.editor.escenas[cual],
      i = escenas.findIndex((escena) => escena.id === id);
    if (i < 0) continue;
    const hasta = escenas[i + 1] ? escenas[i + 1].linea - 1 : lineas.length;
    for (let linea = escenas[i].linea - 1; linea < hasta; linea++) {
      const escrita = lineas[linea].match(LINEA);
      if (escrita) return { cual, linea, clave: escrita[1].replaceAll('"', '') };
    }
  }
  return null;
}

const laEscrita = (id) => dondeEsta(id)?.clave ?? null;

function ponerForma(id, clave) {
  const esta = dondeEsta(id),
    escrito = clave === laDelLibro() ? [] : [`  forma ${entrecomillar(clave)}`];
  if (esta) {
    const conSuMarca = esta.cual === 'md' ? escrito.map((linea) => linea.replace('  ', ':: ')) : escrito;
    cambiarLineas(esta.cual, esta.linea, 1, conSuMarca);
  } else if (escrito.length) {
    const { linea, faltan } = sitioEnElPlan(id);
    cambiarLineas('ghost', linea, 0, [...faltan, ...escrito]);
  }
  const { nombre } = estado.historia.formas.find((forma) => forma.clave === clave) ?? {};
  decirUnRato(nombre ? `Forma: ${nombre}.` : 'Verso libre: ya no se comprueba la forma.', 2500);
}

/** Detrás de qué línea del plan va. Los poemas escritos que aún no están en él se añaden al final. */
function sitioEnElPlan(id) {
  const { ghost, md } = estado.editor.escenas,
    suya = ghost.find((escena) => escena.id === id);
  if (suya) return { linea: suya.linea, faltan: [] };
  const lineas = estado.editor.ghost.texto.trimEnd().split('\n'),
    hastaEl = md.slice(0, md.findIndex((escena) => escena.id === id) + 1),
    sinPoner = hastaEl.filter((escrita) => !ghost.some((escena) => escena.id === escrita.id));
  return {
    linea: lineas.length,
    faltan: sinPoner.map((escena) => `escena ${escena.id} "${comillas(primerVerso(escena.id))}"`),
  };
}

const primerVerso = (id) => poemaMedido(id)?.versos[0].texto.replace(/[\s.,;:…]+$/, '') ?? conSuNombre(`Escena ${id}`);
