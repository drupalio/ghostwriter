/** La vista «Personajes»: el grafo de quién siente qué por quién, el arco y la ficha del personaje elegido. */

import { $, el, icono } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { losPersonajes } from '../formularios/opciones.js';
import { FICHA } from '../formularios/tablas.js';
import { escenaDe } from '../historia/datos.js';
import { tareaIA } from '../historia/tareas.js';
import { arco } from './arco.js';
import { pintarFicha } from './ficha.js';
import { grafoDePersonajes } from './grafo.js';
import { olvidarPosiciones, posiciones } from './posiciones.js';

export function pintarGente() {
  const { orden, titulo, manuscrito } = estado.historia,
    personajes = losPersonajes(),
    final = orden.length - 1,
    momento = estado.momento == null ? final : Math.min(estado.momento, final);
  if (!personajes.includes(estado.personaje)) estado.personaje = personajes[0] ?? null;
  const cabecera = el(
    'div',
    { class: 'titular', style: 'justify-content:flex-start;flex-wrap:wrap' },
    el('h1', {}, titulo),
    elegirMomento(momento),
    el('button', { onclick: () => hechoNuevo(FICHA, 'Personaje') }, 'Añadir personaje…'),
    manuscrito ? el('button', { onclick: () => tareaIA('relacionar') }, 'Buscar relaciones con IA') : null,
    manuscrito ? el('button', { onclick: () => tareaIA('emociones') }, 'Buscar emociones con IA') : null,
  );
  if (!personajes.length) {
    $('grafo').replaceChildren(cabecera, el('p', { class: 'dato' }, 'Todavía no hay personajes.'));
    $('ficha').replaceChildren();
    return;
  }
  $('grafo').replaceChildren(cabecera, ayuda(), grafoDePersonajes(personajes, momento, pintarGente), arco());
  pintarFicha(personajes, momento);
}

function elegirMomento(momento) {
  const campo = el(
    'select',
    {
      'aria-label': 'Momento de la historia',
      onchange: (evento) => {
        estado.momento = +evento.target.value;
        pintarGente();
      },
    },
    el('option', { value: -1 }, 'Antes de empezar'),
    ...estado.historia.orden.map((id, i) => el('option', { value: i }, `Tras ${id}. ${escenaDe(id).titulo}`)),
  );
  campo.value = momento;
  return campo;
}

const ayuda = () =>
  el(
    'p',
    { class: 'dato', style: 'margin:0;display:flex;gap:6px;align-items:center;flex-wrap:wrap' },
    icono('unir'),
    'Arrastra un personaje sobre otro para unirlos. Pulsa uno para ponerlo en el centro. Las flechas son lo que uno siente por otro: verde con afecto, rojo sin él, discontinua si desconfía.',
    Object.keys(posiciones()).length
      ? el(
          'button',
          {
            onclick: () => {
              olvidarPosiciones();
              pintarGente();
            },
          },
          'Recolocar',
        )
      : '',
  );
