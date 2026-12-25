/** El plan de lo que sale de tus datos (una carta, un manual, una noticia): de qué trata cada parte. */

import { el } from '../base/dom.js';
import { conSuNombre } from '../base/genero.js';
import { campo, confirmarDescarte, losProblemas, pieDeDecidir } from './decidir.js';

export function pintarPlanDeProsa({ plan, problemas }, cambios, { hacer, corregir }) {
  const mio = cambios.plan ?? structuredClone(plan),
    partes = mio.partes ?? [];
  return [
    el(
      'div',
      { oninput: () => corregir({ plan: mio }) },
      el('h1', {}, `El plan de «${mio.titulo}»`),
      el(
        'p',
        { class: 'es-nota' },
        'Lee y corrige lo que quieras. Las fechas, los nombres y las cantidades de tu idea pasan a «Tus datos».',
      ),
      ...losProblemas(problemas),
      ...partes.map((parte, i) => unaParte(parte, i + 1, partes.length > 1)),
    ),
    pieDeDecidir({
      aprobar: problemas.length ? 'Aprobarlo así y empezar' : 'Aprobar y empezar a escribir',
      alAprobar: () => hacer('aprobar', { aunque_choque: problemas.length > 0 }),
      ejemplo: 'Qué cambiarías: «empieza por lo que pido», «no cuentes lo de la llamada»…',
      alPedir: (peticion) => hacer('cambiar', { peticion }),
      otra: 'Otro plan',
      alOtra: () => hacer('rehacer'),
      alDescartar: () => confirmarDescarte(hacer, 'El plan se borra. Tu idea se queda.'),
    }),
  ];
}

const unaParte = (parte, numero, hayMas) =>
  el(
    'section',
    { class: 'es-escena' },
    hayMas
      ? el(
          'div',
          { class: 'es-titulo' },
          el('span', {}, `${numero}.`),
          campo(parte, 'titulo', conSuNombre(`Título de la escena ${numero}`)),
        )
      : null,
    campo(parte, 'que_cuenta', conSuNombre(`Qué dice la escena ${numero}`)),
  );
