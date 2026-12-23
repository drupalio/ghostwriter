/** Los cambios de la historia que se hacen con un botón, y saltar a una escena. */

import { api } from '../base/api.js';
import { decir } from '../base/dom.js';
import { editorSucio, estado, libre } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { anunciar } from '../base/sucesos.js';
import { deEscena } from './datos.js';
import { elegirPrimero, mostrarHecho } from './ir.js';

/** Pide un cambio de los de ghostwriter/taller/cambios.py y repinta. Contesta false si no se pudo. */
export async function cambiar(cambio) {
  if (estado.ocupado) return;
  if (cambio.accion === 'deshacer' && !libre()) return;
  estado.ocupado = true;
  const orden = deEscena(estado.escena).findIndex((hecho) => hecho.linea === estado.linea);
  try {
    estado.historia = await api('cambiar', { archivo: estado.historia.archivo, ...cambio });
    anunciar('guardado');
    estado.editando = null;
    decir('');
    if (estado.editor && !editorSucio()) estado.editor = null;
    if (cambio.accion === 'aprobar') elegirSiguiente(orden + 1, orden);
    else if (cambio.accion === 'rechazar') elegirSiguiente(orden, orden);
    else conservarLoElegido();
    pintar();
    mostrarHecho();
  } catch (error) {
    decir(error.message);
    return false;
  } finally {
    estado.ocupado = false;
  }
  return true;
}

/** Después de aprobar o quitar un hecho: el siguiente por aprobar, en esta escena o en las que vienen. */
function elegirSiguiente(desde, orden) {
  const hechos = deEscena(estado.escena),
    { escenas } = estado.historia,
    porAprobar = (lista) => lista.find((hecho) => hecho.duda),
    aqui = porAprobar(hechos.slice(desde)) || porAprobar(hechos);
  if (aqui) {
    estado.linea = aqui.linea;
    return;
  }
  const i = escenas.findIndex((escena) => escena.id === estado.escena),
    otra = [...escenas.slice(i + 1), ...escenas.slice(0, i)].find((escena) => porAprobar(deEscena(escena.id)));
  if (otra) {
    estado.escena = otra.id;
    elegirPrimero();
  } else estado.linea = hechos[Math.min(orden, hechos.length - 1)]?.linea ?? null;
}

function conservarLoElegido() {
  const { escenas } = estado.historia;
  if (!escenas.some((escena) => escena.id === estado.escena)) estado.escena = escenas[0]?.id ?? null;
  if (!deEscena(estado.escena).some((hecho) => hecho.linea === estado.linea)) elegirPrimero();
}

/** Aprueba, edita o rechaza un hecho, si nadie lo ha cambiado entretanto. */
export const actuar = (hecho, accion, texto) =>
  cambiar({ accion, linea: hecho.linea, original: hecho.original, texto });
