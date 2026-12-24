/** «¿Qué podría venir?»: los pasos que suelen venir en ese punto y que no contradicen nada. */

import { el } from '../base/dom.js';
import { unaAlternativa } from './informe.js';

/** `evaluar(posible)`: la convierte en una idea y la evalúa. `pedirFrases()`: las sueltas, que tardan. */
export function pintarPosibles({ alternatives, disagreements, notes }, { evaluar, pedirFrases, escena }) {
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
    losArranques(pedirFrases),
    ...notes.map((nota) => el('p', { class: 'ev-falta' }, nota + '.')),
  ];
}

/** Frases hechas con las del libro. Se avisa de lo que son: suenan a él, pero no conocen la historia. Se piden al abrir
 *  el apartado, porque el modelo local las relee una a una. */
function losArranques(pedirFrases) {
  const frases = el('div', {}, el('p', { class: 'ev-consejo' }, 'Buscando frases…'));
  const alAbrir = async ({ target }) => {
    if (!target.open || frases.dataset.pedidas) return;
    frases.dataset.pedidas = 'sí';
    const { candidates } = await pedirFrases();
    frases.replaceChildren(
      candidates.length
        ? el('ul', {}, ...candidates.map(({ text }) => el('li', {}, text)))
        : el('p', { class: 'ev-vacio' }, 'Ninguna se deja leer todavía. Con más texto escrito irán saliendo.'),
    );
  };
  return el(
    'details',
    { ontoggle: alAbrir },
    el('summary', {}, 'Frases sueltas, por si te arranca la mano'),
    el('p', { class: 'ev-consejo' }, 'Hechas con tus palabras, sin conocer la historia. No las des por buenas.'),
    frases,
  );
}
