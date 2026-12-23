/** Los botones de prosa: la cursiva y la raya de diálogo. */

import { area, poner, seleccionar } from './area.js';
import { dondeEstaElCursor } from './lineas.js';

/** Pone en cursiva lo seleccionado, o se la quita. */
export function cursiva() {
  const { value: texto, selectionStart, selectionEnd } = area();
  let [desde, hasta] = [selectionStart, selectionEnd];
  while (desde < hasta && /\s/.test(texto[desde])) desde++;
  while (hasta > desde && /\s/.test(texto[hasta - 1])) hasta--;
  const elegido = texto.slice(desde, hasta),
    unAsterisco = (i, otro) => texto[i] === '*' && texto[otro] !== '*'; // dos serían negrita
  if (unAsterisco(desde - 1, desde - 2) && unAsterisco(hasta, hasta + 1)) {
    poner(hasta, hasta + 1, '');
    poner(desde - 1, desde, '');
    return seleccionar(desde - 1, hasta - 1);
  }
  if (/^\*[^*][\s\S]*\*$/.test(elegido)) {
    poner(desde, hasta, elegido.slice(1, -1));
    return seleccionar(desde, hasta - 2);
  }
  const enCursiva = elegido || 'texto en cursiva';
  poner(desde, hasta, `*${enCursiva}*`);
  seleccionar(desde + 1, desde + 1 + enCursiva.length);
}

/**
 * Una raya donde está el cursor: abre un inciso tras un espacio («bien —dijo») y lo cierra pegada a la palabra
 * («él—,»). Si la línea empieza con un guion, lo convierte en raya.
 */
export function raya() {
  const { texto, posicion, inicio, fin } = dondeEstaElCursor(),
    guion = texto.slice(inicio, fin).match(/^(\s*)(--?|–)\s*/);
  if (guion) poner(inicio + guion[1].length, inicio + guion[0].length, '—');
  else poner(posicion, area().selectionEnd, '—');
}
