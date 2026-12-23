/** Aplicar los ajustes del Editor, y el diálogo «Ajustes…». */

import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { edicion, estado } from '../base/estado.js';
import { contar } from './contador.js';
import { preferencias, recordar } from './preferencias.js';
import { mostrarPrevia } from './previa.js';

/** Cambia algunos ajustes, los recuerda y los aplica. Sin cambios, solo los aplica. */
function ajustar(cambios) {
  recordar(cambios);
  const { noche, tab, teclas, previa } = preferencias,
    { classList } = document.documentElement;
  classList.toggle('noche', !!noche);
  classList.toggle('dia', !noche);
  for (const id of ['ed-area', 'ed-capa', 'ed-marcas']) $(id).style.tabSize = tab;
  edicion.modoVim = teclas === 'vim' ? edicion.modoVim || 'normal' : null;
  $('ed-vistab').setAttribute('aria-pressed', !!previa);
  for (const boton of botonesDeAjuste()) boton.setAttribute('aria-pressed', !!preferencias[boton.dataset.aj]);
  if (estado.editor) mostrarPrevia();
  contar();
}

/** Los de la cinta que encienden y apagan un ajuste. */
const botonesDeAjuste = () => document.querySelectorAll('#ed-formato [data-aj]');

const fila = (texto, control) => el('label', { class: 'ajuste' }, texto, control);

const siONo = (ajuste) =>
  el('input', {
    type: 'checkbox',
    checked: !!preferencias[ajuste],
    onchange: ({ target }) => ajustar({ [ajuste]: target.checked }),
  });

/** `opciones`: { valor: 'Cómo se llama' }. `leer` convierte lo elegido en el valor del ajuste. */
function elegirUno(ajuste, opciones, leer = String) {
  const lista = el(
    'select',
    { onchange: () => ajustar({ [ajuste]: leer(lista.value) }) },
    ...Object.entries(opciones).map(([value, nombre]) => el('option', { value }, nombre)),
  );
  lista.value = preferencias[ajuste];
  return lista;
}

const abrirAjustes = () =>
  preguntar(
    'Ajustes',
    'Listo',
    fila('Guardar solo al escribir', siONo('auto')),
    fila('Contar palabras', siONo('palabras')),
    fila('Contar caracteres', siONo('caracteres')),
    fila('Modo noche', siONo('noche')),
    fila('Sincronizar el scroll de la vista previa', siONo('sync')),
    fila('Tamaño del tabulador', elegirUno('tab', { 2: '2', 4: '4', 8: '8' }, Number)),
    fila('Atajos de teclado', elegirUno('teclas', { normal: 'Normal', vim: 'Vim', emacs: 'Emacs' })),
    el('p', { class: 'dato', style: 'margin:10px 0 0' }, 'Se aplican al momento y se recuerdan en este equipo.'),
  );

function alternarPrevia() {
  ajustar({ previa: !preferencias.previa });
  if (preferencias.previa && estado.editor?.cual !== 'md')
    decir('La vista previa es del texto: pasa a la pestaña «Texto».', true);
}

export function preparar() {
  $('ed-ajustes').onclick = abrirAjustes;
  $('ed-vistab').onclick = alternarPrevia;
  for (const boton of botonesDeAjuste()) {
    const { aj: ajuste } = boton.dataset;
    boton.onclick = () => ajustar({ [ajuste]: !preferencias[ajuste] });
  }
  ajustar();
}
