/** Ir a un sitio de la historia: una escena o un hecho. */

import { $ } from '../base/dom.js';
import { edicion, editorSucio, estado, libre } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { deEscena } from './datos.js';

/** Va a una escena (y a un hecho, por su línea) en la vista que se esté usando para escribir. */
export function ir(id, linea) {
  if (estado.vista !== 'texto') return irEditor(id, linea);
  if (id !== estado.escena && !libre()) return;
  estado.escena = id;
  estado.editando = null;
  if (linea) estado.linea = linea;
  else elegirPrimero();
  pintar();
  $('centro').scrollTop = 0;
  if (linea) mostrarHecho();
}

/** Abre el Editor en esa escena, o en esa línea del .ghost o del texto si el hecho está anotado en él. */
export function irEditor(id, linea) {
  const hecho = linea && estado.historia.hechos.find((otro) => otro.linea === linea);
  if (hecho?.texto) irAlTexto(id, hecho.texto);
  else abrirEditor(id, hecho ? { fichero: 'ghost', linea, desde: 0 } : { escena: id });
}

/** Abre el Editor en un sitio del texto: [línea, desde qué letra]. */
export const irAlTexto = (id, [linea, desde]) => abrirEditor(id, { fichero: 'md', linea, desde });

function abrirEditor(id, destino) {
  if (estado.borrador && estado.borrador.texto !== estado.borrador.original) return void libre();
  estado.escena = id;
  if (estado.editor && !editorSucio()) estado.editor = null;
  estado.vista = 'editor';
  edicion.destino = destino;
  pintar();
}

/** Que se vea el hecho elegido. */
export function mostrarHecho() {
  document.querySelector('.hecho.activo')?.scrollIntoView({ block: 'nearest' });
}

/** Elige el primer hecho por aprobar de la escena; si no hay, el primero. */
export function elegirPrimero() {
  const hechos = deEscena(estado.escena);
  estado.linea = (hechos.find((hecho) => hecho.duda) || hechos[0])?.linea ?? null;
}
