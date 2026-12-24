/** Los cambios de la tesis, los documentos, las notas y las ideas. */

import { api } from '../base/api.js';
import { decir } from '../base/dom.js';
import { editorSucio, estado } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { anunciar } from '../base/sucesos.js';

/** Lo pide y se queda con el ensayo como ha quedado, sin repintar. Si no se puede, lanza el motivo. */
export async function mandar(accion, datos) {
  estado.historia = await api(accion, { archivo: estado.historia.archivo, ...datos });
  if (!editorSucio()) estado.editor = null;
  anunciar('guardado');
}

/** Lo pide y repinta. Contesta si se pudo; si no, dice por qué. */
export async function apuntar(accion, datos) {
  try {
    await mandar(accion, datos);
  } catch (error) {
    decir(error.message);
    return false;
  }
  decir('');
  pintar();
  return true;
}
