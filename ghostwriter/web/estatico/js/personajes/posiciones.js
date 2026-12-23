/** Dónde ha dejado cada personaje quien escribe, para cada personaje que esté en el centro. Se guarda en el navegador. */

import { estado } from '../base/estado.js';

const clave = () => `gw-pos:${estado.historia.archivo}:${estado.personaje}`;

export function posiciones() {
  try {
    return JSON.parse(localStorage.getItem(clave()) || '{}');
  } catch {
    return {};
  }
}

export function guardarPosicion(personaje, punto) {
  localStorage.setItem(clave(), JSON.stringify({ ...posiciones(), [personaje]: punto }));
}

export function olvidarPosiciones() {
  localStorage.removeItem(clave());
}
