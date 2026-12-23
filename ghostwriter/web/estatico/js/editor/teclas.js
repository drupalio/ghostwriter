/** Los atajos de teclado del texto. Los de Vim y Emacs, si se han elegido en Ajustes, van antes. */

import { estado } from '../base/estado.js';
import { area, teclear } from './area.js';
import { abrirBuscar, cerrarBuscar, seEstaBuscando } from './buscar.js';
import { teclaDeEmacs } from './emacs.js';
import { usar } from './formato.js';
import { guardarEditor } from './guardar.js';
import { comentar, cortarLinea, duplicarLinea } from './lineas.js';
import { preferencias } from './preferencias.js';
import { completarPalabra } from './sugerir.js';
import { teclaDeVim } from './vim.js';
import { alternarZen } from './zen.js';

const MODOS = { vim: teclaDeVim, emacs: teclaDeEmacs };

const esMac = navigator.platform.startsWith('Mac');

function alPulsar(evento) {
  if (evento.key === 'Tab' && !evento.shiftKey && completarPalabra()) return evento.preventDefault();
  if ((evento.metaKey || evento.ctrlKey) && evento.key === 's') {
    evento.preventDefault();
    return void guardarEditor(true);
  }
  if (!estado.editor) return;
  MODOS[preferencias.teclas]?.(evento);
  if (evento.defaultPrevented) return;
  const hacer = atajoDe(evento);
  if (!hacer) return;
  evento.preventDefault();
  hacer();
}

/** Lo que hace esa combinación, o undefined si no es ningún atajo. */
function atajoDe(evento) {
  const { key, code, shiftKey, altKey, metaKey, ctrlKey } = evento,
    pulsado = { key, code, shiftKey, altKey, tecla: key.toLowerCase(), orden: metaKey || (ctrlKey && !esMac) };
  return atajoDeVista(pulsado) || (area().readOnly ? undefined : atajoDeTexto(pulsado) || atajoDeProsa(pulsado));
}

function atajoDeVista({ key, code, tecla, orden, shiftKey, altKey }) {
  if (key === 'Escape' && seEstaBuscando()) return cerrarBuscar;
  if (!orden) return;
  if (shiftKey && tecla === 'f') return alternarZen;
  if (tecla === 'h' || (altKey && (tecla === 'f' || code === 'KeyF'))) return () => abrirBuscar(true); // y reemplazar
  if (tecla === 'f') return () => abrirBuscar(false);
}

function atajoDeTexto({ key, code, tecla, orden, shiftKey }) {
  const { selectionStart: desde, selectionEnd: hasta } = area();
  if (orden && !shiftKey && tecla === 'x' && desde === hasta) return cortarLinea;
  if (orden && !shiftKey && tecla === 'd') return duplicarLinea;
  if (orden && (key === '/' || code === 'Slash')) return comentar;
  if (key === 'Tab' && !shiftKey && !orden) return () => teclear(' '.repeat(preferencias.tab));
}

/** Solo en el manuscrito. En un Mac, Alt+- escribe una raya corta: por eso se mira también lo escrito. */
function atajoDeProsa({ key, code, tecla, orden, shiftKey, altKey }) {
  if (estado.editor.cual !== 'md') return;
  if (orden && !shiftKey && !altKey && tecla === 'i') return () => usar('cursiva');
  if (altKey && !orden && (code === 'Minus' || key === '–' || key === '—')) return () => usar('dialogo');
}

export function preparar() {
  area().addEventListener('keydown', alPulsar);
}
