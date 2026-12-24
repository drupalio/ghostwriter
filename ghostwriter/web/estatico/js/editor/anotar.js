/** Añadir hechos y fichas desde los botones y los formularios, sin escribir la sintaxis a mano. */

import { preguntar } from '../base/dialogos.js';
import { decir, decirUnRato, el } from '../base/dom.js';
import { edicion, estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { area, seleccionar, teclear } from './area.js';
import { textoCambiado } from './comprobar.js';
import { enManuscrito, escenaDelCursor } from './textos.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { entrecomillar, losPersonajes } from '../formularios/opciones.js';
import { ESCENA, FICHA } from '../formularios/tablas.js';

/**
 * Anota un hecho en la escena del cursor: pegado a la frase seleccionada, o en una línea propia al final de la escena.
 * Va al manuscrito si se puede escribir en él; si no, a las fichas.
 */
export function anotar(hecho) {
  const { selectionStart: desde, selectionEnd: hasta } = area(),
    { md, deWord, escenas } = estado.editor,
    escena = escenaDelCursor();
  if (enManuscrito() && hasta > desde) {
    area().focus();
    seleccionar(hasta);
    teclear(`[[${hecho}]]`);
    return;
  }
  const enElTexto = md && !deWord && escenas.md?.some(({ id }) => id === escena),
    cual = enElTexto ? 'md' : 'ghost',
    ultima = ultimaLineaDe(cual, escena);
  if (ultima === null)
    return decir(
      escena !== null && cual === 'ghost'
        ? conSuNombre('Esta escena no está en «Fichas y reglas».')
        : conSuNombre('Pon el cursor en una escena.'),
    );
  meterLinea(cual, ultima, enElTexto ? ':: ' + hecho : '  ' + hecho);
}

/** Añade un personaje, un lugar, un secreto…: delante de las escenas y de los comentarios que las anuncian. */
function anotarFicha(ficha) {
  const lineas = estado.editor.ghost.texto.split('\n'),
    primera = lineas.findIndex((linea) => /^\s*(capitulo|escena)\b/.test(linea));
  let sitio = primera < 0 ? lineas.length : primera;
  while (sitio > 0 && (!lineas[sitio - 1].trim() || /^\s*#/.test(lineas[sitio - 1]))) sitio--;
  meterLinea('ghost', sitio, ficha);
}

/** Detrás de qué línea acaba una escena (contando desde 1), o null si no está en ese texto. */
function ultimaLineaDe(cual, id) {
  const escenas = estado.editor.escenas[cual] || [],
    i = escenas.findIndex((escena) => escena.id === id);
  if (i < 0) return null;
  const lineas = estado.editor[cual].texto.split('\n'),
    deLaSiguiente = cual === 'md' ? /^\s*#/ : /^\s*(#|capitulo\b)/, // sus títulos y comentarios
    sobra = (linea) => !linea.trim() || deLaSiguiente.test(linea);
  let ultima = escenas[i + 1] ? escenas[i + 1].linea - 1 : lineas.length;
  while (ultima > escenas[i].linea && sobra(lineas[ultima - 1])) ultima--;
  return ultima;
}

/** Mete una línea detrás de la número `tras`. */
function meterLinea(cual, tras, linea) {
  cambiarLineas(cual, tras, 0, [linea]);
  decirUnRato(`Anotado: ${linea.trim()}`, 3000);
}

/** Detrás de la línea número `tras` quita `cuantas` y pone otras. El cursor se queda en la misma palabra. */
export function cambiarLineas(cual, tras, cuantas, nuevas) {
  const lineas = estado.editor[cual].texto.split('\n'),
    posicion = area().selectionStart,
    corte = lineas.slice(0, tras).join('\n').length,
    { length: antes } = estado.editor[cual].texto;
  lineas.splice(tras, cuantas, ...nuevas);
  estado.editor[cual].texto = lineas.join('\n');
  if (estado.editor.cual === cual) {
    area().value = estado.editor[cual].texto;
    seleccionar(posicion > corte ? posicion + area().value.length - antes : posicion);
  }
  textoCambiado();
}

// Los formularios

export const anotarHecho = (tipo) => hechoNuevo(ESCENA, tipo, [], anotar);

export const fichaNueva = () => hechoNuevo(FICHA, 'Personaje', [], anotarFicha);

export async function quienEsta() {
  const personajes = losPersonajes(),
    estan = edicion.presentes,
    faltan = personajes.filter((personaje) => !estan.includes(personaje));
  if (!faltan.length)
    return decir(personajes.length ? 'Ya están todos.' : 'Antes añade personajes con «Nueva ficha…».');
  const casillas = faltan.map((personaje) => ({ personaje, casilla: el('input', { type: 'checkbox' }) })),
    anadir = await preguntar(
      '¿Quién está en esta escena?',
      'Añadir',
      el(
        'fieldset',
        { class: 'casillas' },
        el('legend', {}, estan.length ? 'Ya están: ' + estan.join(', ') : 'Marca quién está'),
        ...casillas.map(({ personaje, casilla }) => el('label', {}, casilla, personaje)),
      ),
    );
  if (!anadir) return;
  const elegidos = casillas.filter(({ casilla }) => casilla.checked).map(({ personaje }) => entrecomillar(personaje));
  if (elegidos.length) anotar('presentes ' + elegidos.join(', '));
}
