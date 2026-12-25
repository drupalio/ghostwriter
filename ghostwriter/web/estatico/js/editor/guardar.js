/** Guardar lo que se escribe en el Editor: al dejar de escribir, con el botón o con Cmd+S. */

import { api } from '../base/api.js';
import { $, decir, decirUnRato } from '../base/dom.js';
import { editorSucio, estado } from '../base/estado.js';
import { cuenta } from '../base/genero.js';
import { pintarResumen } from '../base/pantalla.js';
import { anunciar } from '../base/sucesos.js';
import { preferencias } from './preferencias.js';

const ESPERA = 1500; // milisegundos sin escribir
let espera = null;

/**
 * El botón dice siempre en qué está: «Guardar» (hay cambios), «Guardando…» o «Guardado ✓». El resultado de la
 * comprobación va aparte, en #ed-est, para que no lo tape.
 */
export function pintarGuardar() {
  const { texto, ayuda, clase } = comoVa();
  $('ed-guardar').textContent = texto;
  $('ed-guardar').title = ayuda;
  $('ed-guardar').classList.toggle('fuerte', clase === 'fuerte');
  $('ed-guardar').classList.toggle('hecho', clase === 'hecho');
}

function comoVa() {
  if (estado.guardando) return { texto: 'Guardando…', ayuda: 'Guardando…' };
  if (!editorSucio()) return { texto: 'Guardado ✓', ayuda: 'Todo está guardado (Cmd+S)', clase: 'hecho' };
  return {
    texto: 'Guardar',
    ayuda: preferencias.auto ? 'Se guarda solo en un momento; pulsa para guardar ya (Cmd+S)' : 'Guardar (Cmd+S)',
    clase: 'fuerte',
  };
}

export function guardarLuego() {
  clearTimeout(espera);
  pintarGuardar();
  if (preferencias.auto) espera = setTimeout(guardarEditor, ESPERA);
}

/** `loPide`: quien escribe ha pulsado guardar, así que siempre recibe respuesta; el guardado automático se calla. */
export async function guardarEditor(loPide) {
  if (estado.guardando) await estado.guardando;
  const responder = (texto) => loPide && decirUnRato(texto, 2500);
  if (!editorSucio()) {
    pintarGuardar();
    if (estado.editor) responder('Ya está todo guardado.');
    return;
  }
  clearTimeout(espera);
  estado.guardando = guardar();
  pintarGuardar();
  const bien = await estado.guardando;
  estado.guardando = null;
  pintarGuardar();
  if (bien) responder(editorSucio() ? 'Guardado; lo que has escrito después se guarda en un momento.' : 'Guardado.');
}

/** Manda los textos y vuelve a leer la historia. Contesta si se han guardado. */
async function guardar() {
  const { editor } = estado, // se puede seguir escribiendo mientras: estos son los que se mandan
    { archivo, ghost, md } = editor,
    escrito = { ghost: ghost.texto, md: md && !editor.deWord ? md.texto : null };
  let guardado = false;
  try {
    await api('guardar', {
      archivo,
      ghost: escrito.ghost,
      ghost_original: ghost.original,
      md: escrito.md,
      md_original: md?.original ?? null,
    });
    ghost.original = escrito.ghost;
    if (escrito.md !== null) md.original = escrito.md;
    guardado = true;
    anunciar('guardado');
    estado.historia = await api('historia?archivo=' + encodeURIComponent(estado.historia.archivo));
    if (!cuenta()) estado.escena ??= estado.historia.escenas[0]?.id ?? null; // la primera que se escribe aquí
    $('deshacer').disabled = !estado.historia.deshacer;
    pintarResumen();
  } catch (error) {
    decir(error.message);
  }
  return guardado;
}

export function preparar() {
  $('ed-guardar').onclick = () => guardarEditor(true);
}
