/** Qué botones de la cinta se pueden usar donde está el cursor. */

import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { argumenta, conSuNombre, versifica } from '../base/genero.js';
import { area } from './area.js';
import { dondeEstaElCursor } from './lineas.js';
import { enManuscrito, escenaDelCursor } from './textos.js';

const DE_TEXTO = ['cursiva', 'dialogo', 'nota'];

const DE_ESCENA = [
  'escena',
  'capitulo',
  'cuando',
  'donde',
  'quien',
  'edad',
  'muere',
  'descubre',
  'version',
  'soliloquio',
  'propio',
  'licencia',
  'estribillo',
  'mas',
];

/** Los botones de la cinta que hacen algo con el texto; el mismo puede estar en dos pestañas. */
const losDe = (opcion) => document.querySelectorAll(`#ed-formato [data-f=${opcion}]`);

export function pintarBotones() {
  if (!estado.editor) return;
  const { md, deWord } = estado.editor,
    seEscribe = enManuscrito(),
    hayEscena = seEscribe && !!escenaDelCursor();
  for (const boton of losDe('cursiva')) boton.setAttribute('aria-pressed', seEscribe && estaEnCursiva());
  for (const opcion of DE_TEXTO) for (const boton of losDe(opcion)) boton.disabled = !seEscribe;
  for (const opcion of DE_ESCENA) for (const boton of losDe(opcion)) boton.disabled = !hayEscena;
  for (const id of ['ed-importar', 'ed-imagen']) $(id).disabled = !md || deWord;
  for (const boton of document.querySelectorAll('#ed-formato [data-como]')) boton.disabled = !md;
  $('fmt-ayuda').textContent = ayuda(hayEscena);
}

/** Hay un asterisco sin cerrar entre el principio de la línea y el cursor. */
function estaEnCursiva() {
  const { texto, posicion, inicio } = dondeEstaElCursor(),
    antes = texto.slice(inicio, posicion).replaceAll('**', '');
  return antes.split('*').length % 2 === 0;
}

function ayuda(hayEscena) {
  if (estado.editor.deWord) return 'Este texto sale de Word: anota en «Fichas y reglas».';
  if (estado.editor.cual !== 'md') return 'Pasa a «Texto» para usar estas opciones.';
  if (versifica()) return 'Al margen, las sílabas de cada verso y la letra de su rima.';
  if (argumenta()) return 'Tus notas están a la derecha: pulsa una y la frase del cursor la cita.';
  if (!hayEscena) return conSuNombre('Pon el cursor dentro de una escena.');
  return area().selectionEnd > area().selectionStart
    ? 'Lo que anotes se pega a la frase seleccionada.'
    : 'Selecciona una frase para pegarle lo que anotes.';
}
