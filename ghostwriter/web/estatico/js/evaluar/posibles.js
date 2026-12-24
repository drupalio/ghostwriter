/** «¿Qué podría venir?»: los pasos que suelen venir en ese punto y que no contradicen nada. */

import { el } from '../base/dom.js';
import { unaAlternativa } from './informe.js';

/** `evaluar(posible)`: la convierte en una idea y la evalúa. */
export function pintarPosibles({ alternatives, disagreements, notes, arranques }, { evaluar, escena }) {
  const lista = alternatives.map((posible) => {
    const fila = unaAlternativa(posible);
    fila.append(el('button', { class: 'ev-probar', onclick: () => evaluar(posible) }, 'Evaluar'));
    return fila;
  });
  return [
    el('h1', {}, 'Qué podría venir'),
    el(
      'p',
      {},
      `Después de «${escena.titulo}», lo que suele pasar en historias como la tuya. Es una costumbre, no un consejo: `,
      'sirve para arrancar o para hacer justo lo contrario.',
    ),
    lista.length
      ? el('ul', { class: 'ev-posibles' }, ...lista)
      : el('p', { class: 'ev-vacio' }, 'Nada de lo que suele venir cabe aquí sin contradecir algo.'),
    ...disagreements.map(({ description, resolution }) =>
      el('p', { class: 'ev-falta' }, `${description}. ${resolution}`),
    ),
    ...losArranques(arranques),
    ...notes.map((nota) => el('p', { class: 'ev-falta' }, nota + '.')),
  ];
}

/** Frases hechas con las del libro. Se avisa de lo que son: suenan a él, pero no saben lo que dicen. */
function losArranques(arranques) {
  if (!arranques.length) return [];
  return [
    el(
      'details',
      {},
      el('summary', {}, 'Frases sueltas, por si te arranca la mano'),
      el('p', { class: 'ev-consejo' }, 'Hechas con tus palabras, sin entender la historia. A veces no tienen sentido.'),
      el('ul', {}, ...arranques.map((frase) => el('li', {}, frase))),
    ),
  ];
}
