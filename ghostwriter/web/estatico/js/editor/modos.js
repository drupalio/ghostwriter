/** Qué enseña el panel de la derecha: lo que hay donde está el cursor, las rimas o el análisis del texto. */

import { $ } from '../base/dom.js';
import { versifica } from '../base/genero.js';
import { anunciar } from '../base/sucesos.js';

const AQUI = 'aqui';
const RIMAS = 'rimas'; // solo en verso

let elegido = AQUI;

const botones = () => document.querySelectorAll('#ed-modos button');

export const modoDelPanel = () => (elegido === RIMAS && !versifica() ? AQUI : elegido);

export function pintarModos() {
  for (const boton of botones()) {
    const { modo: cual } = boton.dataset,
      seVe = cual === modoDelPanel();
    boton.setAttribute('aria-selected', seVe);
    $('ed-p-' + cual).hidden = !seVe;
  }
}

export function verEnElPanel(cual) {
  elegido = cual;
  pintarModos();
  anunciar('otro panel');
}

export function preparar() {
  for (const boton of botones()) boton.onclick = () => verEnElPanel(boton.dataset.modo);
  pintarModos();
}
