/** El plan de un ensayo, una tesis o un informe: qué defiende (un informe, nada) y, sección a sección, con qué ideas y qué frase de los documentos las respalda. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { defiende } from '../base/genero.js';
import { campo, confirmarDescarte, losProblemas, pieDeDecidir } from './decidir.js';

/** `notas`: las frases de los documentos entre las que ha elegido la IA; el plan las nombra por su puesto en la lista. */
export function pintarPlanDeEnsayo({ plan, problemas, dudas }, notas, cambios, { hacer, corregir }) {
  const mio = cambios.plan ?? structuredClone(plan);
  return [
    el(
      'div',
      { oninput: () => corregir({ plan: mio }) },
      el('h1', {}, `El plan de «${mio.titulo}»`),
      el(
        'p',
        { class: 'es-nota' },
        'Lee y corrige lo que quieras. Al aprobarlo, sus secciones y notas pasan a tu texto.',
      ),
      ...losProblemas(problemas),
      ...lasDudas(dudas),
      ...(defiende() ? laTesis(mio) : []),
      el('h2', {}, 'Las secciones'),
      ...(mio.capitulos ? porCapitulos(mio.capitulos, notas) : lasSecciones(mio.secciones, 1, notas)),
    ),
    pieDeDecidir({
      aprobar: problemas.length ? 'Aprobarlo así y empezar' : 'Aprobar y empezar a escribir',
      alAprobar: () => hacer('aprobar', { aunque_choque: problemas.length > 0 }),
      ejemplo: 'Qué cambiarías: «empieza por el coste», «falta lo que dicen los que están en contra»…',
      alPedir: (peticion) => hacer('cambiar', { peticion }),
      otra: 'Otro plan',
      alOtra: () => hacer('rehacer'),
      alDescartar: () => confirmarDescarte(hacer, 'El plan se borra. Tu idea y tus documentos se quedan.'),
    }),
  ];
}

const lasSecciones = (secciones, desde, notas) =>
  (secciones ?? []).map((seccion, i) => unaSeccion(seccion, desde + i, notas));

/** Una tesis: cada capítulo con su título y, debajo, sus secciones, que se numeran seguidas. */
function porCapitulos(capitulos, notas) {
  let van = 1;
  return capitulos.flatMap((capitulo, i) => {
    const desde = van;
    van += capitulo.secciones?.length ?? 0;
    return [
      el(
        'h3',
        { class: 'es-capitulo' },
        `Capítulo ${i + 1}`,
        campo(capitulo, 'titulo', `Título del capítulo ${i + 1}`),
      ),
      ...lasSecciones(capitulo.secciones, desde, notas),
    ];
  });
}

const laTesis = (mio) => [
  el('h2', {}, 'Lo que defiende'),
  estado.historia.tesis ? el('p', {}, estado.historia.tesis) : campo(mio, 'tesis', 'Lo que defiende'),
];

const lasDudas = (dudas) =>
  dudas?.length
    ? [
        el(
          'div',
          { class: 'es-aviso' },
          el('p', {}, 'A la IA no le convence del todo. Puede equivocarse: míralo tú.'),
          el('ul', {}, ...dudas.map((duda) => el('li', {}, duda))),
        ),
      ]
    : [];

const unaSeccion = (seccion, numero, notas) =>
  el(
    'section',
    { class: 'es-escena' },
    el(
      'div',
      { class: 'es-titulo' },
      el('span', {}, `${numero}.`),
      campo(seccion, 'titulo', `Título de la sección ${numero}`),
    ),
    campo(seccion, 'que_cuenta', `Qué dice la sección ${numero}`),
    ...(seccion.ideas ?? []).map((idea, i) => unaIdea(idea, `Idea ${i + 1} de la sección ${numero}`, notas)),
  );

const unaIdea = (idea, nombre, notas) =>
  el(
    'div',
    { class: 'es-idea-del-plan' },
    campo(idea, 'idea', nombre),
    ...(idea.notas ?? [])
      .map((puesto) => notas[puesto - 1])
      .filter(Boolean)
      .map(({ texto, fuente }) => el('blockquote', {}, `«${texto}»`, el('small', {}, ` ${referenciaDe(fuente)}`))),
  );

const referenciaDe = (fuente) => estado.historia.fuentes.find(({ nombre }) => nombre === fuente)?.referencia ?? fuente;
