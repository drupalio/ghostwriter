/** Lo que pasa al escribir en el texto, al desplazarlo y al mover el cursor. */

import { $, decirUnRato } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { area, seleccionar, teclear } from './area.js';
import { buscarOtraVez, seEstaBuscando } from './buscar.js';
import { textoCambiado } from './comprobar.js';
import { contar } from './contador.js';
import { pintarPanel } from './panel.js';
import { llevarPrevia, pintarPrevia } from './previa.js';
import { colocarLoSoltado } from './soltado.js';
import { sugerir } from './sugerir.js';
import { recordarCursor } from './textos.js';

const CORCHETES = '[[';
const ESPERA = 150; // milisegundos sin escribir antes de rehacer lo que cuesta más
let espera = null;

function alEscribir(evento) {
  if (!estado.editor) return;
  if (evento.inputType === 'insertFromDrop') {
    document.body.classList.remove('arrastrando');
    colocarLoSoltado();
    decirUnRato('Anotado. Si no era ahí, Cmd+Z lo quita.', 3500);
  }
  if (evento.inputType === 'insertText' && evento.data?.endsWith('[')) cerrarCorchetes();
  estado.editor[estado.editor.cual].texto = area().value;
  textoCambiado();
  sugerir();
  clearTimeout(espera);
  espera = setTimeout(alParar, ESPERA);
}

/** Al escribir [[ aparece ]] detrás del cursor. */
function cerrarCorchetes() {
  const { value: texto, selectionStart: posicion } = area(),
    abiertos = texto.slice(posicion - 2, posicion) === CORCHETES,
    cerrados = texto.startsWith(']]', posicion);
  if (!abiertos || cerrados) return;
  if (!teclear(']]')) area().setRangeText(']]', posicion, posicion, 'end');
  seleccionar(posicion);
}

function alParar() {
  if (!estado.editor) return;
  pintarPrevia();
  contar();
  if (seEstaBuscando()) buscarOtraVez();
}

/** Las capas de detrás y la vista previa van con el texto. */
function alDesplazar() {
  for (const capa of ['ed-capa', 'ed-marcas']) $(capa).scrollTop = area().scrollTop;
  llevarPrevia();
}

function alMoverElCursor() {
  if (!estado.editor) return;
  recordarCursor();
  pintarPanel();
  sugerir();
}

export function preparar() {
  area().addEventListener('input', alEscribir);
  area().addEventListener('scroll', alDesplazar);
  area().addEventListener('click', alMoverElCursor);
  area().addEventListener('keyup', alMoverElCursor);
}
