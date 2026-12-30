/** Lo que se puede decidir con algo de la IA delante: aprobarlo, pedir un cambio, pedir otra versión o descartarlo. */

import { preguntar } from '../base/dialogos.js';
import { el } from '../base/dom.js';

/** La barra de abajo. Lo que no se le pase, no sale. */
export function pieDeDecidir({ aprobar, alAprobar, yParar, alDescartar, ...resto }) {
  return el(
    'div',
    { class: 'es-pie' },
    resto.alPedir ? decidirSobre(resto) : null,
    el(
      'div',
      { class: 'acciones' },
      el('button', { class: 'fuerte', onclick: alAprobar }, aprobar),
      yParar ? el('button', { onclick: yParar }, 'Aprobar y parar') : null,
      el('button', { class: 'es-enlace', onclick: alDescartar }, 'Descartar…'),
    ),
  );
}

/** «Pedir cambios» con palabras, otra versión o, si ya se ha pedido, la de antes. */
export function decidirSobre({ ejemplo, alPedir, otra, alOtra, alVolver }) {
  const peticion = el('input', {
      placeholder: ejemplo,
      'aria-label': 'Qué quieres cambiar',
      onkeydown: (evento) => {
        if (evento.key === 'Enter') pedir();
      },
    }),
    pedir = () => (peticion.value.trim() ? alPedir(peticion.value) : peticion.focus());
  return el(
    'div',
    { class: 'es-pedir' },
    peticion,
    el('button', { onclick: pedir }, 'Pedir el cambio'),
    el('button', { onclick: alOtra }, otra),
    alVolver ? el('button', { onclick: alVolver }, 'La de antes') : null,
  );
}

export async function confirmarDescarte(hacer, aviso) {
  if (await preguntar('¿Descartarlo?', 'Descartar', el('p', {}, aviso))) hacer('descartar');
}

/** Un campo tan alto como lo que lleva dentro. */
export function crecer(area) {
  area.style.height = 'auto';
  area.style.height = area.scrollHeight + 2 + 'px';
}

/** Un trozo del plan que se puede corregir. */
export function campo(ficha, clave, nombre) {
  const area = el('textarea', {
    rows: 1,
    'aria-label': nombre,
    oninput: () => {
      ficha[clave] = area.value;
      crecer(area);
    },
  });
  area.value = ficha[clave] ?? '';
  requestAnimationFrame(() => crecer(area));
  return area;
}

/** Lo que no convence de un plan que cuadra: se puede aprobar igual. */
export const lasDudas = (dudas) =>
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

/** Lo que no cuadra en un plan, antes de aprobarlo. */
export function losProblemas(problemas) {
  if (!problemas.length) return [];
  return [
    el(
      'div',
      { class: 'es-aviso' },
      el('p', {}, 'La IA no ha conseguido que todo cuadre. Pide un cambio u otro plan, o apruébalo y arréglalo tú:'),
      el('ul', {}, ...problemas.map((problema) => el('li', {}, problema))),
    ),
  ];
}
