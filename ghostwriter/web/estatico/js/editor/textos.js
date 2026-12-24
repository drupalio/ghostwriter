/**
 * Los dos textos que se editan, en `estado.editor`: el manuscrito (md) y las fichas y reglas (ghost). `cual` dice cuál
 * se ve. Si el manuscrito sale de Word, solo se lee.
 */

import { estado } from '../base/estado.js';
import { area, lineaDelCursor } from './area.js';

/** Lo que contesta /api/editor, preparado para editarse. */
export const abrirTextos = (archivo, { ghost, md, origen }) => ({
  archivo,
  ghost: { ...ghost, original: ghost.texto },
  md: md ? { ...md, original: md.texto } : null,
  deWord: !!origen,
  cual: md ? 'md' : 'ghost',
  /** Dónde estaba el cursor en cada uno. */
  cursores: { md: 0, ghost: 0 },
  // Lo que dice la última comprobación
  diagnosticos: [],
  pendientes: [],
  escenas: { md: [], ghost: [] },
  nombres: [],
  sugerencias: [],
  /** En verso, cada poema con sus versos medidos. */
  poemas: [],
  /** Los textos que se comprobaron: { ghost, md }. */
  comprobado: null,
});

/** ¿Se está escribiendo en el manuscrito, y no en las fichas ni en un texto de Word? */
export const enManuscrito = () => estado.editor.cual === 'md' && !estado.editor.deWord;

/** Lo que ha leído el programa puede ser de antes: estos son los textos tal como están ahora, para mandárselos. */
export const textosDeAhora = () => ({
  archivo: estado.editor.archivo,
  ghost: estado.editor.ghost.texto,
  md: estado.editor.md?.texto ?? null,
});

export function recordarCursor() {
  estado.editor.cursores[estado.editor.cual] = area().selectionStart;
}

/** El identificador de la escena a la que pertenece una línea, o null. */
export const escenaEn = (cual, linea) =>
  (estado.editor.escenas[cual] || []).findLast((escena) => escena.linea <= linea)?.id ?? null;

/** La escena en la que está el cursor. */
export const escenaDelCursor = () => (estado.editor ? escenaEn(estado.editor.cual, lineaDelCursor()) : null);
