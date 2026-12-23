/** Lo básico de Emacs, con la tecla Control. */

import { edicion } from '../base/estado.js';
import { poner, seleccionar } from './area.js';
import { dondeEstaElCursor, enOtraLinea } from './lineas.js';

const ORDENES = {
  a: ({ inicio }) => seleccionar(inicio),
  e: ({ fin }) => seleccionar(fin),
  f: ({ texto, posicion }) => seleccionar(Math.min(texto.length, posicion + 1)),
  b: ({ posicion }) => seleccionar(Math.max(0, posicion - 1)),
  n: () => seleccionar(enOtraLinea(1)),
  p: () => seleccionar(enOtraLinea(-1)),
  d: ({ texto, posicion }) => poner(posicion, Math.min(texto.length, posicion + 1), ''),
  k: ({ texto, posicion, fin }) => {
    const hasta = fin === posicion ? Math.min(texto.length, posicion + 1) : fin;
    edicion.portapapeles = texto.slice(posicion, hasta);
    poner(posicion, hasta, '');
  },
  y: ({ posicion }) => {
    if (edicion.portapapeles) poner(posicion, posicion, edicion.portapapeles);
  },
};

export function teclaDeEmacs(evento) {
  const { key, ctrlKey, metaKey, altKey } = evento,
    hacer = ORDENES[key];
  if (!hacer || !ctrlKey || metaKey || altKey) return;
  evento.preventDefault();
  hacer(dondeEstaElCursor());
}
