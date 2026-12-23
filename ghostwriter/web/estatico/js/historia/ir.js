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
  if (estado.borrador && estado.borrador.texto !== estado.borrador.original) return void libre();
  const hecho = linea && estado.historia.hechos.find((otro) => otro.linea === linea);
  estado.escena = id;
  if (estado.editor && !editorSucio()) estado.editor = null;
  estado.vista = 'editor';
  if (hecho?.texto) edicion.destino = { fichero: 'md', linea: hecho.texto[0], desde: hecho.texto[1] };
  else edicion.destino = hecho ? { fichero: 'ghost', linea, desde: 0 } : { escena: id };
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
