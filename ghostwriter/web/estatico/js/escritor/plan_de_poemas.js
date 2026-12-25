/** El plan de un poema, de un libro de ellos o de una canción: de qué va cada uno, con qué forma y qué se repite. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { campo, confirmarDescarte, losProblemas, pieDeDecidir } from './decidir.js';

export function pintarPlanDePoemas({ plan, problemas }, cambios, { hacer, corregir }) {
  const mio = cambios.plan ?? structuredClone(plan),
    guardar = () => corregir({ plan: mio }),
    varios = mio.poemas?.length > 1;
  return [
    el(
      'div',
      { oninput: guardar },
      el('h1', {}, `El plan de «${mio.titulo}»`),
      el(
        'p',
        { class: 'es-nota' },
        conSuNombre('Lee y corrige lo que quieras, también la forma. Lo que veas aquí es de lo que hablará la escena.'),
      ),
      ...losProblemas(problemas),
      ...(mio.poemas ?? []).map((poema, i) => unPoema(poema, varios ? `${i + 1}.` : '')),
    ),
    pieDeDecidir({
      aprobar: problemas.length ? 'Aprobarlo así y empezar' : 'Aprobar y empezar a escribir',
      alAprobar: () => hacer('aprobar', { aunque_choque: problemas.length > 0 }),
      ejemplo: 'Qué cambiarías: «que hable la abuela», «que pase en la playa», «el final, más triste»…',
      alPedir: (peticion) => hacer('cambiar', { peticion }),
      otra: 'Otro plan',
      alOtra: () => hacer('rehacer'),
      alDescartar: () => confirmarDescarte(hacer, 'El plan se borra. Tu idea se queda.'),
    }),
  ];
}

const unPoema = (poema, numero) =>
  el(
    'section',
    { class: 'es-escena' },
    el(
      'div',
      { class: 'es-titulo' },
      el('span', {}, numero),
      campo(poema, 'titulo', conSuNombre('Título de la escena')),
    ),
    campo(poema, 'de_que_va', conSuNombre('De qué va la escena')),
    'estribillo' in poema
      ? el(
          'label',
          { class: 'es-estribillo' },
          'Lo que dice el estribillo',
          campo(poema, 'estribillo', 'Lo que dice el estribillo'),
        )
      : null,
    eligeForma(poema),
  );

/** El desplegable avisa como un campo de texto: su «input» sube hasta el plan, que se guarda. */
function eligeForma(poema) {
  const lista = el(
    'select',
    { oninput: () => (poema.forma = lista.value) },
    ...[{ clave: 'libre', nombre: 'Verso libre', dice: 'Sin medida ni rima' }, ...estado.historia.formas].map(
      ({ clave, nombre, dice }) =>
        el(
          'option',
          { value: clave, selected: clave === poema.forma },
          dice ? `${nombre}: ${enMinuscula(dice)}` : nombre,
        ),
    ),
  );
  return el('label', { class: 'es-forma' }, 'Forma', lista);
}

const enMinuscula = (dice) => dice[0].toLowerCase() + dice.slice(1);
