/** Las ideas de la IA para lo que viene después de una escena. */

import { api } from '../base/api.js';
import { decir, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { ir } from '../historia/ir.js';
import { tareaIA } from '../historia/tareas.js';
import { llevar } from './llevar.js';
import { reglaNueva } from './nueva.js';

export const PLAZOS = {
  corto: { titulo: 'Corto plazo', cuando: 'En la escena siguiente' },
  medio: { titulo: 'Medio plazo', cuando: 'Unas escenas después' },
  largo: { titulo: 'Largo plazo', cuando: 'Hacia el final' },
};

export function sugerencias(momento) {
  const { manuscrito, orden, futuros } = estado.historia;
  if (momento < 0 || !manuscrito) return [];
  const escena = orden[momento],
    ideas = futuros[escena],
    pedir = () => tareaIA('futuros', { escena }),
    titulo = el('h2', {}, 'Sugerencias de la IA, de más a menos previsible');
  if (!ideas)
    return [
      titulo,
      el(
        'p',
        { class: 'dato', style: 'margin:0' },
        'Ideas para seguir desde aquí, a corto, medio y largo plazo. Solo lee hasta esta escena. Tarda uno o dos minutos.',
      ),
      el('div', { class: 'acciones' }, el('button', { class: 'fuerte', onclick: pedir }, 'Sugerir qué podría pasar')),
    ];
  return [
    titulo,
    ...(ideas.vieja
      ? [el('p', { class: 'dato', style: 'margin:0' }, 'El texto ha cambiado desde que se hicieron.')]
      : []),
    ...Object.keys(PLAZOS).flatMap((plazo) => deUnPlazo(plazo, ideas.plazos[plazo] || [], escena, momento)),
    el(
      'p',
      { class: 'dato' },
      'El porcentaje compara lo previsible que ve la IA cada opción frente a las otras. Alto: lo que el lector espera. Bajo: más sorpresa. No dice cuál es mejor.',
    ),
    el('div', { class: 'acciones' }, el('button', { onclick: pedir }, 'Sugerir de nuevo')),
  ];
}

function deUnPlazo(plazo, ideas, escena, momento) {
  if (!ideas.length) return [];
  const { titulo, cuando } = PLAZOS[plazo],
    porCiento = repartirCien(ideas.map((idea) => idea.peso)),
    descartar = (idea) => descartarIdea({ escena, plazo, que: idea.que });
  return [
    el('h3', { class: 'plazo' }, titulo, el('small', {}, cuando)),
    el(
      'ul',
      { class: 'ideas' },
      ...ideas.map((idea, i) => tarjetaDeIdea(idea, porCiento[i], momento, () => descartar(idea))),
    ),
  ];
}

const tarjetaDeIdea = (idea, previsible, momento, descartar) =>
  el(
    'li',
    {},
    el('div', { class: 'idea' }, el('b', {}, previsible + ' %'), el('span', {}, idea.que)),
    el('meter', { min: 0, max: 100, value: previsible, 'aria-label': `Previsible: ${previsible} %` }),
    el(
      'small',
      {},
      'Nace de la escena ',
      el('button', { onclick: () => ir(idea.escena) }, idea.escena),
      `: «${idea.cita}»`,
    ),
    idea.hechos.length
      ? el(
          'ul',
          { class: 'supone', 'aria-label': 'Hechos que supondría' },
          ...idea.hechos.map((hecho) => el('li', {}, hecho.frase)),
        )
      : null,
    el(
      'div',
      { class: 'acciones' },
      el('button', { onclick: () => llevar(idea, momento) }, 'Llevar a una escena…'),
      el('button', { onclick: () => reglaNueva(null, idea.que) }, 'Añadir a mis reglas…'),
      el('button', { onclick: descartar }, 'Descartar'),
    ),
  );

export async function descartarIdea(idea) {
  try {
    estado.historia = await api('descartar', { archivo: estado.historia.archivo, ...idea });
    pintar();
  } catch (error) {
    decir(error.message);
  }
}

/** Porcentajes enteros que suman 100: lo que sobra al redondear se lo llevan los que más cerca estaban de subir. */
function repartirCien(pesos) {
  const enteros = pesos.map((peso) => Math.floor(peso * 100)),
    porSubir = pesos
      .map((peso, i) => ({ i, resto: peso * 100 - enteros[i] }))
      .sort((uno, otro) => otro.resto - uno.resto);
  let sobran = 100 - enteros.reduce((suma, entero) => suma + entero, 0);
  for (const { i } of porSubir) if (sobran-- > 0) enteros[i]++;
  return enteros;
}
