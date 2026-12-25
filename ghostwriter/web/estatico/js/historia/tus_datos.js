/**
 * «Tus datos», en una carta, una noticia o un anuncio: lo que cuenta el autor y la IA puede dar por cierto. Lo demás que
 * salga en el texto (una fecha, un nombre) se avisa.
 */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { soltar } from '../base/pantalla.js';
import { actuar, cambiar } from './cambios.js';

export const susDatos = () => estado.historia.hechos.filter(({ verbo }) => verbo === 'dato');

/** La lista, con su «Quitar», y dónde escribir otro. */
export function tusDatos() {
  const datos = susDatos();
  return [
    el('h2', {}, 'Tus datos'),
    el('p', { class: 'dato', style: 'margin:0 0 4px' }, PARA_QUE),
    ...datos.map(unDato),
    otroDato(),
  ];
}

const PARA_QUE = 'Nombres, fechas, cantidades. La IA solo da por cierto lo que pongas aquí.';

const unDato = (hecho) =>
  el(
    'div',
    { class: 'hecho' },
    el('div', { class: 't' }, hecho.args[0]),
    el('button', { title: 'Quitar este dato', onclick: () => trasSoltar(() => actuar(hecho, 'rechazar')) }, 'Quitar'),
  );

function otroDato() {
  const texto = el('input', {
      placeholder: 'El 3 de marzo me cobraron 45 €',
      'aria-label': 'Otro dato',
      onkeydown: ({ key }) => {
        if (key === 'Enter') anadir();
      },
    }),
    anadir = () => (texto.value.trim() ? darDato(texto.value) : texto.focus());
  return el('div', { class: 'otro-dato' }, texto, el('button', { onclick: anadir }, 'Añadir'));
}

export const darDato = (dicho) =>
  trasSoltar(() => cambiar({ accion: 'anadir', texto: `dato "${dicho.replaceAll('"', "'").trim()}"` }));

/** Lo que va en un hueco del texto, [número de contrato]. */
export const rellenar = (hueco, valor) => trasSoltar(() => cambiar({ accion: 'rellenar', hueco, valor }));

const trasSoltar = async (hacer) => (await soltar()) && hacer();
