/** La vista previa: el texto como lo leerá el lector, a la derecha, y los dos se desplazan a la vez. */

import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { segunGenero } from '../base/genero.js';
import { area } from './area.js';
import { conEstribillos } from './estribillo.js';
import { deGuion } from './guion.js';
import { aHtml, conSaltos } from './markdown.js';
import { preferencias } from './preferencias.js';

export function mostrarPrevia() {
  const seVe = preferencias.previa && estado.editor?.cual === 'md';
  $('ed-previa').hidden = !seVe;
  pintarPrevia();
}

export function pintarPrevia() {
  if ($('ed-previa').hidden) return;
  const preparado = segunGenero(COMO_SE_LEE);
  $('ed-previa').innerHTML = aHtml(preparado(estado.editor.md.texto));
  llevarPrevia();
}

const COMO_SE_LEE = {
  novela: (texto) => texto,
  guion: deGuion,
  ensayo: conLlamadas,
  poema: (texto) => enVerso(texto),
  prosa: conSaltos,
};

/** Cada verso en su línea y, en una canción, el estribillo cada vez que se canta. */
const enVerso = (texto) => conSaltos(conEstribillos(texto));

/** En un ensayo, cada cita se ve como la llamada de la nota que tendrá al pie. */
function conLlamadas(texto) {
  let van = 0;
  return texto.replace(/\[\[\s*cita\b[^\]]*\]\]/g, () => `[^${++van}]`);
}

let moviendo = false; // para que mover una no mueva la otra, y esa otra vez la primera

/** Pone `una` a la misma altura del texto que `otra`. */
function igualar(una, otra) {
  if (!preferencias.sync || $('ed-previa').hidden || moviendo) return;
  const recorrido = ({ scrollHeight, clientHeight }) => scrollHeight - clientHeight;
  moviendo = true;
  una.scrollTop = (otra.scrollTop / Math.max(1, recorrido(otra))) * recorrido(una);
  requestAnimationFrame(() => {
    moviendo = false;
  });
}

export const llevarPrevia = () => igualar($('ed-previa'), area());

export function preparar() {
  $('ed-previa').addEventListener('scroll', () => igualar(area(), $('ed-previa')));
}
