/** Los ajustes del Editor. Se recuerdan en este equipo. */

const CLAVE = 'gw-ajustes';

const DE_FABRICA = {
  /** Guardar solo al dejar de escribir. */
  auto: true,
  /** Qué cuenta el pie. */
  palabras: true,
  caracteres: true,
  noche: matchMedia('(prefers-color-scheme: dark)').matches,
  /** La vista previa y el texto se desplazan a la vez. */
  sync: true,
  /** Cuántos espacios mete el tabulador. */
  tab: 4,
  /** normal, vim o emacs. */
  teclas: 'normal',
  /** Se ve la vista previa. */
  previa: false,
  /** La pestaña abierta de la cinta, y si está plegada. */
  cinta: 'inicio',
  plegada: false,
};

export const preferencias = { ...DE_FABRICA, ...lasGuardadas() };

function lasGuardadas() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE) || '{}');
  } catch {
    return {};
  }
}

export function recordar(cambios) {
  Object.assign(preferencias, cambios);
  localStorage.setItem(CLAVE, JSON.stringify(preferencias));
}
