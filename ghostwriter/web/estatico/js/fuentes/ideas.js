/** El diálogo de una idea: qué dice y en qué notas se apoya. */

import { preguntar } from '../base/dialogos.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { apuntar } from './cambios.js';

export const ideaNueva = () => editar({ texto: '', notas: [], propia: false }, 'Nueva idea', 'Añadir');

export const abrirIdea = (idea) => editar(idea, 'Una idea del ensayo', 'Guardar');

async function editar({ nombre, texto, notas, propia }, titulo, aceptar) {
  const dice = el('textarea', {
      required: true,
      rows: 3,
      placeholder: 'La red pierde más agua de la que traería el río',
    }),
    esMia = el('input', { type: 'checkbox', checked: propia }),
    casillas = estado.historia.notas.map((nota) => ({
      nota,
      casilla: el('input', { type: 'checkbox', checked: notas.includes(nota.nombre) }),
    })),
    listaDeNotas = el(
      'fieldset',
      { class: 'casillas fu-casillas' },
      el('legend', {}, 'Se apoya en'),
      ...(casillas.length
        ? casillas.map(({ nota, casilla }) => el('label', { title: referenciaDe(nota) }, casilla, nota.texto))
        : [el('p', { class: 'dato' }, 'Aún no hay notas: abre un documento y selecciona una frase.')]),
    ),
    ajustar = () => (listaDeNotas.disabled = esMia.checked);
  dice.value = texto;
  esMia.onchange = ajustar;
  ajustar();
  const guardar = await preguntar(
    titulo,
    aceptar,
    el('label', {}, 'La idea, en una frase', dice),
    listaDeNotas,
    el('label', { class: 'casilla' }, esMia, ' La digo yo: no sale de ningún documento'),
    nombre
      ? el('button', { type: 'button', class: 'fu-quitar', onclick: () => $('dlg').close('quitar') }, 'Quitarla')
      : null,
  );
  if ($('dlg').returnValue === 'quitar') return apuntar('fuente_quitar', { idea: nombre });
  if (!guardar) return;
  apuntar('idea', {
    idea: nombre,
    texto: dice.value,
    propia: esMia.checked,
    notas: esMia.checked ? [] : casillas.filter(({ casilla }) => casilla.checked).map(({ nota }) => nota.nombre),
  });
}

const referenciaDe = ({ fuente }) => estado.historia.fuentes.find(({ nombre }) => nombre === fuente)?.referencia;
