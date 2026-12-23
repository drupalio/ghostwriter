import { api } from '../base/api.js';
import { decir } from '../base/dom.js';
import { estado, navegacion } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { anunciar } from '../base/sucesos.js';

/** Pide un cambio de la saga y repinta. Contesta si se pudo. */
export async function cambiarSaga(cambio, dicho = '') {
  if (estado.ocupado) return false;
  estado.ocupado = true;
  try {
    estado.historia = await api('cambiar_saga', { archivo: estado.historia.archivo, ...cambio });
    anunciar('guardado');
    navegacion.archivo = null;
    decir(dicho, true);
    pintar();
    return true;
  } catch (error) {
    decir(error.message);
    return false;
  } finally {
    estado.ocupado = false;
  }
}
