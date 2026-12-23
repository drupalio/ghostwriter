/**
 * Moverse por los dos textos: de uno a otro, o a una línea. No sabe pintar: anuncia «otro texto» y «cursor».
 */

import { estado } from '../base/estado.js';
import { anunciar } from '../base/sucesos.js';
import { area, centrarCursor, finDeLinea, posicionDeLinea, seleccionar } from './area.js';
import { recordarCursor } from './textos.js';

export function cambiarDeTexto(cual) {
  if (!estado.editor?.[cual]) return;
  recordarCursor();
  estado.editor.cual = cual;
  anunciar('otro texto');
}

/** `sitio`: { fichero: 'md' o 'ghost', linea, desde } */
export function irAlSitio({ fichero, linea, desde = 0 }) {
  if (fichero !== estado.editor.cual) cambiarDeTexto(fichero);
  const texto = area().value,
    inicio = posicionDeLinea(texto, linea),
    posicion = Math.min(inicio + desde, finDeLinea(texto, inicio));
  area().focus();
  seleccionar(posicion);
  centrarCursor();
  anunciar('cursor');
  // al llegar de otra vista, el texto aún no se ha colocado: se centra otra vez cuando ya tiene sitio
  requestAnimationFrame(() =>
    requestAnimationFrame(() => {
      if (area().selectionStart === posicion) centrarCursor();
    }),
  );
}

export const decirSitio = ({ fichero, linea }) => (fichero === 'md' ? 'Texto' : 'Fichas') + ', línea ' + linea;
