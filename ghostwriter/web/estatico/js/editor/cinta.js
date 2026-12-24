/** La cinta de opciones: sus pestañas, plegarla y los iconos. Lo que hace cada botón está en su módulo. */

import { $, el, icono } from '../base/dom.js';
import { fichaNueva } from './anotar.js';
import { abrirBuscar } from './buscar.js';
import { guardarEditor } from './guardar.js';
import { verEnElPanel } from './modos.js';
import { preferencias, recordar } from './preferencias.js';

const pestanas = () => document.querySelectorAll('#cinta-tabs button');

function mostrarPestana(cual) {
  recordar({ cinta: cual });
  for (const pestana of pestanas()) pestana.setAttribute('aria-selected', pestana.dataset.p === cual);
  for (const panel of document.querySelectorAll('.panelc')) panel.hidden = panel.dataset.p !== cual;
}

function plegar(si) {
  recordar({ plegada: si });
  $('editor').classList.toggle('plegada', si);
  $('cinta-plegar').setAttribute('aria-label', si ? 'Mostrar la cinta' : 'Ocultar la cinta');
}

const alternar = () => plegar(!preferencias.plegada);

/** data-i de un botón: el nombre de un icono o, tras «g:», unas letras que hacen de icono. */
function iconoDe(nombre) {
  if (!nombre.startsWith('g:')) return icono(nombre);
  return el('span', { class: 'gl' + (nombre === 'g:I' ? ' cur' : '') }, nombre.slice(2));
}

/** Los botones que hacen lo mismo que otra parte de la página (data-acc). */
const REPETIDOS = {
  reemplazar: () => abrirBuscar(true),
  guardar: () => guardarEditor(true),
  ficha: fichaNueva,
  fuentes: () => $('vfuentes').click(),
  analisis: () => verEnElPanel('analisis'),
  rimas: () => verEnElPanel('rimas'),
};

export function preparar() {
  for (const boton of document.querySelectorAll('#ed-formato [data-i]')) boton.prepend(iconoDe(boton.dataset.i));
  for (const boton of document.querySelectorAll('#ed-formato [data-acc]')) boton.onclick = REPETIDOS[boton.dataset.acc];
  for (const pestana of pestanas()) {
    pestana.onclick = () => {
      mostrarPestana(pestana.dataset.p);
      if (preferencias.plegada) plegar(false);
    };
    pestana.ondblclick = alternar;
  }
  $('cinta-plegar').onclick = alternar;
  mostrarPestana(preferencias.cinta);
  plegar(!!preferencias.plegada);
}
