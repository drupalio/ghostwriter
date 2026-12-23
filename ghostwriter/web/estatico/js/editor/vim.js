/** Lo básico de Vim: moverse, escribir, y cortar, copiar y pegar líneas. */

import { decir } from '../base/dom.js';
import { edicion } from '../base/estado.js';
import { area, centrarCursor, inicioDeLinea, poner, seleccionar } from './area.js';
import { contar } from './contador.js';
import { copiarLinea, dondeEstaElCursor, enOtraLinea, quitarLinea } from './lineas.js';

let pendiente = ''; // la primera tecla de dd, yy o gg

export function teclaDeVim(evento) {
  if (area().readOnly || !edicion.modoVim) return;
  const { key: tecla, metaKey, ctrlKey } = evento;
  if (edicion.modoVim === 'insert') {
    if (tecla !== 'Escape') return;
    evento.preventDefault();
    const { inicio, posicion } = dondeEstaElCursor();
    ponerModo('normal');
    seleccionar(Math.max(inicio, posicion - 1));
    return;
  }
  if (metaKey || (ctrlKey && tecla !== 'r') || (tecla.length > 1 && tecla !== 'Escape')) return;
  evento.preventDefault();
  const dobles = pendiente + tecla;
  pendiente = '';
  if (DOBLES[dobles]) return DOBLES[dobles]();
  if (EMPIEZAN_DOBLE.includes(tecla)) pendiente = tecla;
  else if (tecla === 'r') ctrlKey && document.execCommand('redo');
  else SENCILLAS[tecla]?.(dondeEstaElCursor());
  if (SE_VAN_LEJOS.includes(tecla)) centrarCursor();
}

function ponerModo(modo) {
  edicion.modoVim = modo;
  contar(); // el modo se ve en el pie
}

function escribirEn(posicion) {
  ponerModo('insert');
  seleccionar(posicion);
}

const EMPIEZAN_DOBLE = ['d', 'y', 'g'];

const SE_VAN_LEJOS = ['j', 'k', 'G'];

const DOBLES = {
  dd: quitarLinea,
  yy: () => {
    copiarLinea();
    decir('Línea copiada.', true);
  },
  gg: () => {
    seleccionar(0);
    centrarCursor();
  },
};

const SENCILLAS = {
  // Moverse
  h: ({ posicion, inicio }) => seleccionar(Math.max(inicio, posicion - 1)),
  l: ({ posicion, fin }) => seleccionar(Math.min(fin, posicion + 1)),
  j: () => seleccionar(enOtraLinea(1)),
  k: () => seleccionar(enOtraLinea(-1)),
  0: ({ inicio }) => seleccionar(inicio),
  $: ({ fin }) => seleccionar(fin),
  '^': ({ texto, inicio }) => seleccionar(inicio + texto.slice(inicio).match(/^\s*/)[0].length),
  w: ({ texto, posicion }) => {
    const hueco = texto.slice(posicion).search(/\s\S/);
    seleccionar(hueco < 0 ? texto.length : posicion + hueco + 1);
  },
  b: ({ texto, posicion }) => seleccionar(texto.slice(0, posicion).replace(/\S*\s*$/, '').length),
  G: ({ texto }) => seleccionar(inicioDeLinea(texto, texto.length)),
  // Cambiar
  x: ({ posicion, fin }) => posicion < fin && poner(posicion, posicion + 1, ''),
  p: ({ posicion, fin }) => pegar(posicion + 1, (linea) => poner(fin, fin, '\n' + linea.slice(0, -1))),
  P: ({ posicion, inicio }) => pegar(posicion, (linea) => poner(inicio, inicio, linea)),
  u: () => document.execCommand('undo'),
  // Escribir
  i: ({ posicion }) => escribirEn(posicion),
  a: ({ posicion, fin }) => escribirEn(Math.min(fin, posicion + 1)),
  I: ({ inicio }) => escribirEn(inicio),
  A: ({ fin }) => escribirEn(fin),
  o: ({ fin }) => {
    poner(fin, fin, '\n');
    escribirEn(fin + 1);
  },
  O: ({ inicio }) => {
    poner(inicio, inicio, '\n');
    escribirEn(inicio);
  },
};

/** Lo copiado puede ser una línea entera, que va aparte, o un trozo, que va donde está el cursor. */
function pegar(posicion, ponerLinea) {
  const copiado = edicion.portapapeles;
  if (!copiado) return;
  if (copiado.endsWith('\n')) ponerLinea(copiado);
  else poner(posicion, posicion, copiado);
}
