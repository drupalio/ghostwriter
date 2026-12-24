/** En un ensayo: citar una nota de los documentos en la frase del cursor, o decir que es del autor. */

import { decir, decirUnRato } from '../base/dom.js';
import { area, seleccionar, teclear } from './area.js';
import { sitioPara } from './soltado.js';
import { enManuscrito } from './textos.js';

const enLaFrase = (hecho) => {
  if (!enManuscrito()) return decir('Pasa a «Texto» y pon el cursor en la frase.');
  const { value: texto, selectionEnd: cursor } = area(),
    { posicion, escribe } = sitioPara(hecho, texto, cursor);
  if (!escribe.startsWith('[[')) return decir('Pon el cursor en una frase del texto.');
  area().focus();
  seleccionar(posicion);
  teclear(escribe);
  decirUnRato('Anotado al final de la frase. Si no era ahí, Cmd+Z lo quita.', 3500);
};

export const citar = (nota) => enLaFrase(`cita ${nota}`);

export const loDigoYo = () => enLaFrase('propio');
