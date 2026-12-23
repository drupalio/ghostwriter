/**
 * Moverse por el grafo. Un punto se nombra con su tipo y su nombre, «personaje:Clara»; lo que se ve es un destino,
 * { vista, args }: la ficha de Clara, una escena, una capa…
 *
 * No sabe pintar: navegar.js le dice con conectarPintor() cómo se hace.
 */

import { navegacion } from '../base/estado.js';

let pintor;

/** `funcion`: pinta donde esté `navegacion`, y contesta si ha podido. */
export function conectarPintor(funcion) {
  pintor = funcion;
}

export const repintar = () => pintor();

const VISTA_DEL_TIPO = {
  impacto: 'impacto',
  historial: 'historial',
  capa: 'capa',
  escena: 'escena',
  trasfondo: 'escena',
  capitulo: 'capitulo',
  relacion: 'relacion',
};
const SIN_NOMBRE = ['historia', 'revisar'];

export function destinoDe(punto) {
  if (!punto) return { vista: 'historia', args: null };
  if (SIN_NOMBRE.includes(punto)) return { vista: punto, args: null };
  const corte = punto.indexOf(':'),
    vista = VISTA_DEL_TIPO[punto.slice(0, corte)];
  return vista ? { vista, args: punto.slice(corte + 1) } : { vista: 'ficha', args: punto };
}

/** Lo contrario: el punto en el que se está, para el enlace de la página. */
export function puntoActual() {
  const { vista, args } = navegacion;
  if (SIN_NOMBRE.includes(vista)) return vista;
  return vista === 'ficha' ? args : `${vista}:${args}`;
}

export async function irAlDestino({ vista, args = null }) {
  const anterior = { vista: navegacion.vista, args: navegacion.args },
    habiaAlgo = !!navegacion.datos;
  if (habiaAlgo) navegacion.pila.push(anterior);
  Object.assign(navegacion, { vista, args });
  if (await pintor()) return;
  // no se puede abrir: se queda donde estaba
  Object.assign(navegacion, anterior);
  if (habiaAlgo) navegacion.pila.pop();
}

export const irAlPunto = (punto) => irAlDestino(destinoDe(punto));

export async function volver() {
  const anterior = navegacion.pila.pop();
  if (!anterior) return;
  Object.assign(navegacion, anterior);
  await pintor();
}
