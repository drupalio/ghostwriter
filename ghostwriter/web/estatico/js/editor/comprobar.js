/** El núcleo comprueba lo escrito mientras se escribe, sin guardarlo. Al terminar anuncia «comprobado». */

import { api } from '../base/api.js';
import { $, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { anunciar } from '../base/sucesos.js';
import { guardarLuego, pintarGuardar } from './guardar.js';
import { pintarCapa } from './resaltado.js';
import { textosDeAhora } from './textos.js';

const ESPERA = 350; // milisegundos sin escribir
let espera = null;

/** Cuántas comprobaciones van: si hay una más nueva, lo que contesten las anteriores ya no sirve. */
export let comprobaciones = 0;

/** Lo que hay que hacer siempre que cambia el texto, lo cambie quien lo cambie. */
export function textoCambiado() {
  guardarLuego();
  pintarCapa();
  comprobarLuego();
}

export function comprobarLuego() {
  clearTimeout(espera);
  espera = setTimeout(comprobar, ESPERA);
}

async function comprobar() {
  if (!estado.editor) return;
  pintarGuardar();
  const esta = ++comprobaciones,
    textos = textosDeAhora();
  $('ed-est').textContent = 'Comprobando…';
  try {
    const { diagnosticos, pendiente, escenas, nombres, sugerencias, poemas } = await api('comprobar', textos);
    if (esta !== comprobaciones || !estado.editor) return;
    Object.assign(estado.editor, {
      diagnosticos,
      pendientes: pendiente,
      escenas,
      nombres: nombres || estado.editor.nombres,
      sugerencias: sugerencias || [],
      poemas: poemas || [],
      comprobado: { ghost: textos.ghost, md: textos.md },
    });
    $('ed-est').textContent = resultado(diagnosticos);
    anunciar('comprobado');
  } catch (error) {
    if (esta === comprobaciones) $('ed-est').textContent = error.message;
  }
}

function resultado(diagnosticos) {
  if (diagnosticos.some(({ clase }) => clase === 'error')) return 'No se puede leer: mira el error';
  const avisos = diagnosticos.filter(({ principal, clase }) => principal !== false && clase !== 'intencional');
  return avisos.length ? plural(avisos.length, 'aviso', 'avisos') : 'Todo cuadra';
}
