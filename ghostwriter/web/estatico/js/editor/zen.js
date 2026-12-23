/** El modo zen: solo el texto, a pantalla completa. */

import { $, decir } from '../base/dom.js';
import { area } from './area.js';
import { seEstaBuscando } from './buscar.js';
import { preferencias } from './preferencias.js';

const enZen = () => document.body.classList.contains('zen');

export const alternarZen = () => ponerZen(!enZen());

function ponerZen(si) {
  document.body.classList.toggle('zen', si);
  $('ed-zen').setAttribute('aria-pressed', si);
  decir(si ? 'Modo zen: Esc para salir.' : '', si);
  area().focus();
}

function salirConEscape({ key, target }) {
  const loQuiereVim = preferencias.teclas === 'vim' && target === area();
  if (key === 'Escape' && enZen() && !$('dlg').open && !loQuiereVim && !seEstaBuscando()) ponerZen(false);
}

export function preparar() {
  $('ed-zen').onclick = alternarZen;
  document.addEventListener('keydown', salirConEscape);
}
