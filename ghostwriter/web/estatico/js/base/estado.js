/**
 * Lo que la página sabe en cada momento. Todas las vistas leen de aquí; nada de esto se guarda en el disco.
 */

import { decir } from './dom.js';

export const estado = {
  /** La historia abierta, tal como la contesta /api/historia. */
  historia: null,
  /** El editor: los textos del .ghost y del manuscrito, el original y lo escrito. */
  editor: null,
  /** Qué vista se ve: editor, texto, fuentes, mapa… Las de cada cosa están en pantalla.js. */
  vista: 'editor',
  /** Identificador de la escena elegida. */
  escena: null,
  /** Línea del .ghost del hecho elegido. */
  linea: null,
  /** Línea del .ghost que se está cambiando a mano. */
  editando: null,
  /** Texto de la escena que se está reescribiendo en la vista de escenas. */
  borrador: null,
  /** Mapa y lista por fecha en vez de por orden de lectura. */
  cronologico: false,
  /** Hay un cambio en camino: no se admite otro. */
  ocupado: false,
  /** El guardado del Editor en marcha (una promesa), o null. */
  guardando: null,
  /** Personaje elegido en la vista Personajes. */
  personaje: null,
  /** Posición de la escena en la que se mira la vista Personajes (null: el final). */
  momento: null,
  /** Lo que se supone en la vista Reglas. */
  caso: null,
  /** Lo que se contó al crear cada historia, para no preguntarlo otra vez: { archivo: texto }. */
  encargos: {},
  /** Escena o ficha que se está arrastrando. */
  arrastrada: null,
};

/** El editor de texto: lo que comparten sus módulos. */
export const edicion = {
  /** Adónde llevar el cursor en cuanto se abra el texto: { fichero, linea, desde } o { escena }. */
  destino: null,
  /** Quién está en la escena del cursor. */
  presentes: [],
  /** Modo de Vim: null (apagado), normal o insert. */
  modoVim: null,
  /** Lo último cortado o copiado con los atajos de línea. */
  portapapeles: '',
};

/** La vista Grafo: qué punto se ve y por dónde se ha llegado. */
export const navegacion = {
  /** De qué historia son los datos. */
  archivo: null,
  /** Qué se ve: historia, capa, capitulo, escena, relacion, ficha, impacto, historial o revisar. */
  vista: 'historia',
  /** De qué capa, qué escena, qué ficha… */
  args: null,
  /** Lo que ha contestado el programa. */
  datos: null,
  /** Los destinos anteriores, { vista, args }, para volver. */
  pila: [],
  /** El punto al que ir en cuanto se abra la historia. */
  abrir: null,
  /** En una saga, el libro que se mira; vacío, todos. */
  mundo: '',
  /** Periodo: 1990, 1990-05 o 1990-05-21. */
  desde: '',
  hasta: '',
  /** A cuántas líneas de distancia se ven los vecinos de una ficha. */
  saltos: 1,
  /** La versión guardada con la que se compara; vacío, la última. */
  version: '',
};

/** ¿Hay algo escrito en el Editor sin guardar? */
export function editorSucio() {
  if (!estado.editor) return false;
  const { ghost, md } = estado.editor;
  return ghost.texto !== ghost.original || (!!md && md.texto !== md.original);
}

const borradorSucio = () => !!estado.borrador && estado.borrador.texto !== estado.borrador.original;

export const sucio = () => borradorSucio() || editorSucio();

/** ¿Se puede salir de aquí sin perder nada? Si no, lo dice. Si se puede, olvida el borrador. */
export function libre() {
  if (sucio()) {
    decir(
      editorSucio()
        ? 'Tienes cambios sin guardar en el Editor. Guárdalos (Cmd+S) antes de seguir.'
        : 'Tienes cambios sin guardar en el texto. Guárdalos o descártalos antes de seguir.',
    );
    return false;
  }
  estado.borrador = null;
  return true;
}

export function preparar() {
  onbeforeunload = (evento) => {
    if (sucio()) evento.preventDefault();
  };
}
