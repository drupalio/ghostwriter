/** El diálogo que enseña los atajos de teclado. */

import { preguntar } from '../base/dialogos.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';

const ATAJOS = {
  Editor: {
    Deshacer: '⌘ Z',
    Rehacer: '⌘ ⇧ Z',
    Guardar: '⌘ S',
    'Cortar la línea (sin selección)': '⌘ X',
    'Duplicar la línea': '⌘ D',
    Buscar: '⌘ F',
    'Buscar y reemplazar': '⌘ ⌥ F',
    'Completar un nombre': 'Tab',
  },
  Prosa: {
    Cursiva: '⌘ I',
    'Raya de diálogo': '⌥ -',
    'Nota para ti (no la ve el lector)': '⌘ /',
  },
  Vista: {
    'Modo zen': '⌘ ⇧ F',
    'Salir del modo zen': 'Esc',
  },
  Ayuda: {
    'Atajos de teclado': '?',
  },
};

function verAtajos() {
  const fila = ([hace, teclas]) => [
    el('dt', {}, hace),
    el('dd', {}, ...teclas.split(' ').map((tecla) => el('kbd', {}, tecla))),
  ];
  preguntar(
    'Atajos de teclado',
    'Cerrar',
    el(
      'dl',
      { class: 'atajos' },
      ...Object.entries(ATAJOS).flatMap(([grupo, suyos]) => [
        el('h3', {}, grupo),
        ...Object.entries(suyos).flatMap(fila),
      ]),
    ),
    el(
      'p',
      { class: 'dato', style: 'margin:10px 0 0' },
      'Ctrl en lugar de ⌘ fuera del Mac. En Ajustes puedes usar atajos de Vim o de Emacs.',
    ),
  );
}

/** «?» los enseña, si no se está escribiendo. */
function alPulsar(evento) {
  const { key, metaKey, ctrlKey, target } = evento,
    escribiendo = target.matches('input,select,textarea') || $('dlg').open;
  if (key !== '?' || metaKey || ctrlKey || escribiendo || estado.vista !== 'editor') return;
  evento.preventDefault();
  verAtajos();
}

export function preparar() {
  $('ed-atajos').onclick = verAtajos;
  document.addEventListener('keydown', alPulsar);
}
