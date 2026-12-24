/**
 * Los versos medidos, tal como los devuelve la comprobación (ghostwriter/textos/metrica.py), y sus marcas al margen:
 * cuántas sílabas tiene cada uno y con qué letra rima.
 */

import { estado } from '../base/estado.js';

/** Todos, cada uno con el poema del que es: [{ ...verso, poema }]. */
const versos = () => estado.editor.poemas.flatMap((poema) => poema.versos.map((verso) => ({ ...verso, poema })));

/** El que hay en una línea del texto, o undefined. */
export const versoEn = (linea) => versos().find((verso) => verso.linea === linea);

export const poemaMedido = (escena) => estado.editor.poemas.find((poema) => poema.escena === escena);

/**
 * Devuelve la función que pone la marca de cada línea. Entre que se teclea y se comprueba, las líneas que se han movido
 * conservan la suya, y la que se está cambiando la lleva atenuada.
 */
export function marcasAlMargen(lineas) {
  const comprobadas = (estado.editor.comprobado?.md ?? '').split('\n'),
    deLinea = new Map(versos().map((verso) => [verso.linea, verso])),
    seHanMovido = lineas.length - comprobadas.length;
  return (i) => {
    const antes = comprobadas[i] === lineas[i] || !seHanMovido ? i : i - seHanMovido,
      verso = deLinea.get(antes + 1);
    if (!verso || !lineas[i].trim()) return '';
    return marca(verso, comprobadas[antes] !== lineas[i]);
  };
}

function marca({ silabas, letra, fallos }, haCambiado) {
  const mal = (clase) => fallos.some((fallo) => fallo.clase === clase),
    clases = ['mide', mal('medida') && 'mal-medida', mal('rima') && 'mal-rima', haCambiado && 'cambia'];
  return `<i class="${clases.filter(Boolean).join(' ')}" data-mide="${silabas}" data-letra="${letra === '-' ? '' : letra}"></i>`;
}
