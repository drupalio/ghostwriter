/** Lo que sostiene una sección de un ensayo: sus ideas, y qué notas de cada una cita ya. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { pintar } from '../base/pantalla.js';
import { actuar, cambiar } from '../historia/cambios.js';
import { ideasDe } from '../historia/datos.js';

export function loQueSostiene({ id }) {
  const suyas = ideasDe(id),
    otras = estado.historia.ideas.filter(({ nombre }) => !suyas.some(({ idea }) => idea?.nombre === nombre));
  return [
    el('h2', {}, 'Lo que sostiene'),
    ...suyas.map(unaIdea),
    ...(suyas.length ? [] : [el('p', { class: 'dato' }, 'Nada todavía: dile qué idea defiende.')]),
    otras.length ? elegirIdea(id, otras) : null,
  ].filter(Boolean);
}

const unaIdea = ({ hecho, idea }) =>
  el(
    'div',
    { class: 'hecho' },
    el(
      'div',
      { class: 't' },
      idea?.texto ?? hecho.frase,
      ...estado.historia.notas
        .filter(({ nombre }) => idea?.notas.includes(nombre))
        .map(({ texto, citada }) => el('em', {}, `${citada ? '✓' : '○'} «${texto}»`)),
    ),
    el('button', { onclick: () => actuar(hecho, 'rechazar') }, 'Quitar'),
  );

const elegirIdea = (escena, ideas) =>
  el(
    'select',
    {
      class: 'elegir-idea',
      'aria-label': 'Añadir una idea a esta sección',
      onchange: ({ target }) => cambiar({ accion: 'anadir', escena, texto: `debe sostiene ${target.value}` }),
    },
    el('option', { value: '' }, 'Añadir una idea…'),
    ...ideas.map(({ nombre, texto }) => el('option', { value: nombre }, texto)),
  );

/** Cuando el texto está vacío: qué se puede hacer. */
export const sinPartes = () => [
  el('h1', {}, conSuNombre('Aún no hay escenas')),
  el('p', { class: 'dato' }, 'Empieza a la izquierda, con «+», o deja que la IA te proponga un plan.'),
  el(
    'button',
    {
      class: 'fuerte',
      onclick: () => {
        estado.vista = 'escritor';
        pintar();
      },
    },
    'Escribir con IA',
  ),
];
