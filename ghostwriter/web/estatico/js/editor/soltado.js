/**
 * Lo que se suelta desde la paleta no se queda en mitad de una palabra: en el manuscrito va al final de la frase o, en
 * una línea vacía o de anotaciones, como línea «:: …»; en las fichas, como línea propia.
 */

import { estado } from '../base/estado.js';
import { area, finDeLinea, inicioDeLinea, seleccionar, teclear } from './area.js';
import { textoCambiado } from './comprobar.js';
import { enManuscrito } from './textos.js';

const PUNTO_FINAL = 3; // letras: «.», «.»» o «…)»

/** El navegador acaba de meter el texto soltado y lo deja seleccionado. */
export function colocarLoSoltado() {
  const { value: texto, selectionStart: desde, selectionEnd: hasta } = area(),
    soltado = texto.slice(desde, hasta),
    hecho = (soltado.match(/^\[\[(.*)\]\]$/)?.[1] ?? soltado).trim();
  if (hecho.includes('\n')) return; // no viene de la paleta
  const sinEl = texto.slice(0, desde) + texto.slice(hasta),
    { posicion, escribe } = sitioPara(hecho, sinEl, desde),
    queda = sinEl.slice(0, posicion) + escribe + sinEl.slice(posicion);
  // fuera del suceso «input», que no deja llamar a execCommand
  setTimeout(() => {
    area().focus();
    seleccionar(desde, hasta);
    document.execCommand('delete');
    seleccionar(posicion);
    teclear(escribe);
    if (area().value !== queda) {
      area().value = queda;
      seleccionar(posicion + escribe.length);
    }
    estado.editor[estado.editor.cual].texto = area().value;
    textoCambiado();
  });
}

/** Dónde y cómo se escribe un hecho para la frase, la línea o la ficha que hay en `donde`. */
export function sitioPara(hecho, texto, donde) {
  const fin = finDeLinea(texto, donde),
    linea = texto.slice(inicioDeLinea(texto, donde), fin),
    salto = linea.trim() ? '\n' : '';
  if (!enManuscrito()) return { posicion: fin, escribe: `${salto}  ${hecho}` };
  if (!salto || /^\s*(::|#|\*\s+\*\s+\*)/.test(linea)) return { posicion: fin, escribe: `${salto}:: ${hecho}` };
  const finales = [...texto.slice(0, fin).matchAll(/[.!?…](["»”’)]*)(?=\s|$)/g)].map(({ index }) => index),
    suyo = finales.find((final) => final >= donde) ?? finales.findLast((final) => final >= fin - PUNTO_FINAL);
  return { posicion: suyo ?? fin, escribe: `[[${hecho}]]` }; // antes del punto, detrás de lo ya anotado en esa frase
}
