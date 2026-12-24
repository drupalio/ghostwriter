/**
 * Las rimas para el verso del cursor: con qué palabra tiene que rimar según la forma, cuánto le falta para medir lo que
 * toca y qué palabras valen. Las busca el programa en su diccionario (ghostwriter/textos/rimas.py), sin internet.
 */

import { api } from '../base/api.js';
import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { area, finDeLinea, lineaDelCursor, poner, posicionDeLinea } from './area.js';
import { versoEn } from './medida.js';
import { enManuscrito, textosDeAhora } from './textos.js';

const RIMAS = { consonante: 'Consonante', asonante: 'Asonante' };
const EXPLICAN = {
  consonante: 'Suena todo igual desde el último acento: «luna» y «cuna».',
  asonante: 'Suenan igual las vocales: «luna» y «bruma».',
};
const ESPERA = 250; // milisegundos sin teclear

/** Lo que ha elegido quien escribe; sin elegir nada, manda la forma del poema. */
const pedido = { palabra: '', rima: null };

let pintada = null, // para qué verso son las que se ven
  peticion = 0,
  espera = null;

export async function pintarRimas() {
  if (!$('ed-p-rimas').childElementCount) $('ed-p-rimas').append(...elMarco());
  const sitio = dondeVa(lineaDelCursor()),
    esta = JSON.stringify([sitio, pedido, estado.editor.archivo, estado.editor.comprobado?.md?.length]);
  if (esta === pintada) return;
  pintada = esta;
  const esMia = ++peticion;
  try {
    const { linea, antes } = sitio ?? {},
      { palabra, rima } = pedido,
      halladas = await api('rimas', { ...textosDeAhora(), linea, antes, palabra, rima });
    if (esMia === peticion) pintarHalladas(halladas, sitio);
  } catch (error) {
    if (esMia === peticion) $('ri-lista').replaceChildren(dato(error.message));
  }
}

const dato = (...dicho) => el('p', { class: 'dato' }, ...dicho);

/** Lo que no cambia, para que el campo no pierda el cursor al teclear en él. */
function elMarco() {
  const palabra = el('input', {
    id: 'ri-palabra',
    type: 'search',
    'aria-label': 'Palabra con la que rima',
    oninput: ({ target }) => {
      pedido.palabra = target.value.trim();
      clearTimeout(espera);
      espera = setTimeout(pintarRimas, ESPERA);
    },
  });
  return [
    el('p', { id: 'ri-pide', class: 'dato' }),
    el('label', { class: 'ri-con' }, 'Rima con', palabra),
    el(
      'div',
      { class: 'docs', role: 'group', 'aria-label': 'Clase de rima' },
      ...Object.entries(RIMAS).map(([clase, nombre]) =>
        el('button', { 'data-rima': clase, title: EXPLICAN[clase], onclick: () => elegirClase(clase) }, nombre),
      ),
    ),
    el('div', { id: 'ri-lista', 'aria-live': 'polite' }),
  ];
}

function elegirClase(clase) {
  pedido.rima = clase;
  pintarRimas();
}

function pintarHalladas(halladas, sitio) {
  const { con, rima, comunes, demas, hay } = halladas;
  for (const boton of document.querySelectorAll('[data-rima]'))
    boton.setAttribute('aria-pressed', boton.dataset.rima === rima);
  $('ri-palabra').placeholder = (!pedido.palabra && con) || 'Escribe una palabra';
  $('ri-pide').textContent = sitio ? loQuePideElVerso(halladas, sitio) : 'Pon el cursor en un verso del texto.';
  if (!con) return $('ri-lista').replaceChildren(...sinPalabra(sitio));
  if (!hay) return $('ri-lista').replaceChildren(dato(`No encuentro rimas para «${con}».`));
  const enGrupos = (grupos) => grupos.map((grupo) => delMismoLargo(grupo, sitio));
  $('ri-lista').replaceChildren(
    ...(sitio ? [dato(comoSePone(halladas, sitio))] : []),
    ...enGrupos(comunes),
    ...(demas.length ? [el('details', {}, el('summary', {}, 'Más, y más raras'), ...enGrupos(demas))] : []),
  );
}

function loQuePideElVerso({ letra, mide, van }, { quita }) {
  const faltan = mide - van,
    lleva = van
      ? `Lleva ${plural(van, 'sílaba', 'sílabas')}${quita ? ` sin contar «${quita}»` : ''}`
      : 'Está por empezar';
  return [
    letra ? `Rima ${letra}.` : null,
    mide ? `Va de ${mide}. ${lleva}${faltan > 0 ? `: ${faltan === 1 ? 'falta 1' : `faltan ${faltan}`}` : ''}.` : null,
  ]
    .filter(Boolean)
    .join(' ');
}

const comoSePone = ({ solo_las_que_caben: soloLasQueCaben }, { quita }) =>
  (quita ? `Pulsa una y ocupa el sitio de «${quita}».` : 'Pulsa una y se pone al final del verso.') +
  (soloLasQueCaben ? ' Solo salen las que lo dejan en su medida.' : '');

/** El verso abre una rima nueva, o va suelto: no hay con qué rimar todavía. */
function sinPalabra(sitio) {
  const ultima = sitio && (sitio.quita || ultimaPalabra(sitio.antes));
  if (!ultima) return [dato('Escribe arriba una palabra y salen las que riman con ella.')];
  return [
    dato('Este verso no tiene que rimar con ninguno de los de antes. '),
    el('button', { onclick: () => rimarCon(ultima) }, `Ver qué rima con «${ultima}»`),
  ];
}

function rimarCon(palabra) {
  pedido.palabra = palabra;
  $('ri-palabra').value = palabra;
  pintarRimas();
}

const delMismoLargo = ({ silabas, palabras }, sitio) =>
  el(
    'div',
    { class: 'ri-grupo' },
    el('h3', {}, plural(silabas, 'sílaba', 'sílabas')),
    el(
      'div',
      { class: 'fichas' },
      ...palabras.map((palabra) =>
        el('button', { class: 'ficha ri-palabra', disabled: !sitio, onclick: () => ponerRima(palabra) }, palabra),
      ),
    ),
  );

// Dónde va la palabra

const DETRAS = /\s*(?:\[\[.*?\]\]\s*)*$/; // las anotaciones del final
const ULTIMA = /(\p{L}+)(\P{L}*)$/u;

const ultimaPalabra = (texto) => texto.match(ULTIMA)?.[1] ?? '';

/**
 * El sitio de la rima en el verso de esa línea: { linea, antes, desde, hasta, quita }. Si el verso ya mide lo que toca,
 * la rima ocupa el lugar de su última palabra; si se ha quedado corto o acaba en un espacio, va detrás.
 */
function dondeVa(linea) {
  if (!enManuscrito()) return null;
  const { value: texto } = area(),
    inicio = posicionDeLinea(texto, linea),
    entera = texto.slice(inicio, finDeLinea(texto, inicio));
  if (/^\s*(#|::|>|\*\s*\*\s*\*)/.test(entera)) return null;
  const escrito = entera.replace(DETRAS, ''),
    [todo = '', ultima = ''] = escrito.match(ULTIMA) ?? [],
    verso = versoEn(linea),
    corto = verso?.va && verso.silabas < verso.va,
    seguido = /\s$/.test(entera.replace(/\[\[.*?\]\]/g, ''));
  const antesDe = (hasta) => entera.slice(0, hasta).replace(/\[\[.*?\]\]/g, '');
  if (!ultima || corto || seguido) {
    const fin = inicio + escrito.length,
      soloHuecos = !entera.slice(escrito.length).trim();
    return {
      linea,
      antes: escrito && antesDe(escrito.length) + ' ',
      desde: fin,
      hasta: soloHuecos ? inicio + entera.length : fin,
      quita: '',
    };
  }
  const desde = escrito.length - todo.length;
  return { linea, antes: antesDe(desde), desde: inicio + desde, hasta: inicio + desde + ultima.length, quita: ultima };
}

function ponerRima(palabra) {
  const { antes, desde, hasta, quita } = dondeVa(lineaDelCursor()),
    empieza = quita ? quita[0] === quita[0].toUpperCase() : !antes;
  poner(desde, hasta, (antes && !quita ? ' ' : '') + (empieza ? palabra[0].toUpperCase() + palabra.slice(1) : palabra));
}
