/** Órdenes sobre la línea del cursor: cortar, duplicar y convertir en nota. Y lo que Vim y Emacs necesitan saber de ella. */

import { edicion, estado } from '../base/estado.js';
import { area, finDeLinea, inicioDeLinea, poner, seleccionar } from './area.js';

/** Todo lo que hace falta para mover el cursor: { texto, posicion, inicio, fin }, los dos últimos de su línea. */
export function dondeEstaElCursor() {
  const { value: texto, selectionStart: posicion } = area();
  return { texto, posicion, inicio: inicioDeLinea(texto, posicion), fin: finDeLinea(texto, posicion) };
}

/** Hasta dónde llega la línea con su salto. */
const conSalto = ({ texto, fin }) => Math.min(texto.length, fin + 1);

export function copiarLinea() {
  const cursor = dondeEstaElCursor();
  edicion.portapapeles = cursor.texto.slice(cursor.inicio, conSalto(cursor));
}

export function quitarLinea() {
  const cursor = dondeEstaElCursor();
  copiarLinea();
  poner(cursor.inicio, conSalto(cursor), '');
}

/** Como quitarLinea(), y además se puede pegar en otro programa. */
export function cortarLinea() {
  quitarLinea();
  navigator.clipboard?.writeText(edicion.portapapeles).catch(() => {});
}

/** Duplica lo seleccionado o, si no hay nada, la línea entera; el cursor queda en la copia. */
export function duplicarLinea() {
  const { texto, posicion, inicio, fin } = dondeEstaElCursor(),
    hasta = area().selectionEnd;
  if (posicion !== hasta) {
    poner(hasta, hasta, texto.slice(posicion, hasta));
    return seleccionar(hasta, hasta + (hasta - posicion));
  }
  poner(fin, fin, '\n' + texto.slice(inicio, fin));
  seleccionar(fin + 1 + posicion - inicio);
}

/** Convierte las líneas elegidas en una nota que no ve el lector, o al revés. */
export function comentar() {
  const { value: texto, selectionStart: desde, selectionEnd: hasta } = area(),
    inicio = inicioDeLinea(texto, desde),
    fin = finDeLinea(texto, hasta > desde ? hasta - 1 : desde),
    lineas = texto.slice(inicio, fin),
    cambiadas = estado.editor.cual === 'md' ? notaDeManuscrito(lineas) : notaDeFichas(lineas);
  poner(inicio, fin, cambiadas);
  seleccionar(inicio, inicio + cambiadas.length);
}

const notaDeManuscrito = (texto) =>
  /^<!--\s?[\s\S]*?\s?-->$/.test(texto) ? texto.replace(/^<!--\s?/, '').replace(/\s?-->$/, '') : `<!-- ${texto} -->`;

function notaDeFichas(texto) {
  const lineas = texto.split('\n'),
    yaLoSon = lineas.every((linea) => !linea.trim() || /^\s*#/.test(linea));
  return lineas
    .map((linea) => {
      if (!linea.trim()) return linea;
      return yaLoSon ? linea.replace(/^(\s*)#\s?/, '$1') : linea.replace(/^(\s*)/, '$1# ');
    })
    .join('\n');
}

/** La posición en la misma columna de la línea de arriba (sentido -1) o de abajo (1). */
export function enOtraLinea(sentido) {
  const { texto, posicion, inicio, fin } = dondeEstaElCursor(),
    columna = posicion - inicio;
  if (sentido < 0) {
    if (!inicio) return 0;
    return Math.min(inicioDeLinea(texto, inicio - 1) + columna, inicio - 1);
  }
  if (fin >= texto.length) return posicion;
  return Math.min(fin + 1 + columna, finDeLinea(texto, fin + 1));
}
