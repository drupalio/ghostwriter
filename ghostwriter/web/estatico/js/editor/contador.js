/** El pie del texto: cuántas palabras lleva y con qué atajos se escribe. */

import { $ } from '../base/dom.js';
import { edicion, estado } from '../base/estado.js';
import { enVozAlta } from '../base/genero.js';
import { sinAnotaciones } from './markdown.js';
import { preferencias } from './preferencias.js';

const PALABRA = /[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu;

export function contar() {
  if (!estado.editor) return;
  const { cual, md, ghost } = estado.editor,
    texto = cual === 'md' ? sinAnotaciones(md.texto) : ghost.texto,
    palabras = texto.match(PALABRA)?.length || 0;
  $('ed-cuenta').textContent = [
    preferencias.palabras && `${palabras.toLocaleString('es')} palabras`,
    cual === 'md' && enVozAlta(palabras),
    preferencias.caracteres && `${texto.length.toLocaleString('es')} caracteres`,
  ]
    .filter(Boolean)
    .join(' · ');
  $('ed-modo').textContent = modo();
}

function modo() {
  if (preferencias.teclas === 'vim') return edicion.modoVim === 'insert' ? 'Vim · INSERTAR' : 'Vim · NORMAL';
  return preferencias.teclas === 'emacs' ? 'Emacs' : 'Normal';
}
