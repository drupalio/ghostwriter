/**
 * El panel de la derecha: lo que hay donde está el cursor, qué se puede anotar y los avisos de toda la historia. O, si se
 * piden, las rimas o el análisis del texto.
 */

import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre, cuenta, segunGenero, versifica } from '../base/genero.js';
import { pintarAnalisis } from './analisis.js';
import { anotarHecho, fichaNueva, quienEsta } from './anotar.js';
import { area, finDeLinea, lineaDelCursor, posicionDeLinea, seleccionar, teclear } from './area.js';
import { pintarEstadoDeEscena } from './escena.js';
import { decirSitio, irAlSitio } from './ir.js';
import { modoDelPanel, pintarModos } from './modos.js';
import { pintarPaleta } from './paleta.js';
import { pintarRimas } from './rimas.js';
import { enManuscrito, escenaEn } from './textos.js';
import { versoDelCursor } from './verso.js';

const PANELES = { aqui: pintarAqui, rimas: pintarRimas, analisis: pintarAnalisis };

export function pintarPanel() {
  if (!estado.editor) return;
  pintarModos();
  PANELES[modoDelPanel()]();
}

function pintarAqui() {
  pintarPaleta();
  const { cual, diagnosticos } = estado.editor,
    linea = lineaDelCursor(),
    escena = escenaEn(cual, linea),
    deLaLinea = diagnosticos.filter((aviso) => aviso.fichero === cual && aviso.linea === linea && !aviso.de_todo);
  $('ed-tit').textContent = escena ? conSuNombre(`Aquí · escena ${escena}`) : 'Aquí';
  $('ed-botones').replaceChildren(...(cuenta() ? [...(escena ? botonesDeEscena() : []), botonDeFicha()] : []));
  $('ed-aqui').replaceChildren(...(deLaLinea.length || escena ? deLaLinea.map(tarjetaDeAviso) : [queHacerAqui(cual)]));
  $('ed-sugiere').replaceChildren(...sugerenciaDe(escena));
  pintarAvisosDeTodo();
  if (versifica()) $('ed-estado').replaceChildren(...(cual === 'md' ? versoDelCursor(linea) : []));
  else pintarEstadoDeEscena(escena);
}

// Lo que se puede anotar

const boton = (texto, onclick, title = '') => el('button', { onclick, title }, texto);

const botonesDeEscena = () => [
  boton('Cuándo…', () => anotarHecho('Cuándo pasa')),
  boton('Dónde…', () => anotarHecho('Lugar')),
  boton('Quién está…', quienEsta),
  boton('Otro hecho…', () => anotarHecho(null), 'Muere, descubre un secreto, emoción, objeto, hilo…'),
];

const botonDeFicha = () => boton('Nueva ficha…', fichaNueva, 'Personaje, lugar, secreto, viaje, psique, vínculo…');

const EN_LAS_FICHAS = {
  novela: 'Aquí declaras personajes, lugares y reglas.',
  ensayo: 'Aquí están la tesis, las fuentes, las notas y las ideas. En «Fuentes» se cambian sin escribir la sintaxis.',
  biografia: 'Aquí está de quién es la vida, vida "Carmen Ruiz" nace 1931, y qué datos se cuentan en cada etapa.',
  contrato: 'Aquí está quiénes firman, firmante Arrendador "Ana Ruiz", y qué se acuerda en cada cláusula.',
  prosa:
    'Aquí están tus datos y de qué trata cada parte. Los datos se cambian a la izquierda, sin escribir la sintaxis.',
  cancion: 'Aquí están tus canciones y, si la quieres con medida, la forma de cada una: forma copla.',
  poema: 'Aquí están tus poemas y la forma de cada uno. Las tuyas se declaran arriba: forma mia "7a 11B 7a 7b 11B".',
};

const queHacerAqui = (cual) =>
  el('p', { class: 'dato' }, cual === 'md' ? conSuNombre('Pon el cursor en una escena.') : segunGenero(EN_LAS_FICHAS));

// Los avisos

const CLASES = { error: 'Error', choque: 'Contradicción', hueco: 'Sin explicar', intencional: 'Intencional' };

const irA = (sitio, texto) => el('button', { class: 'ir', onclick: () => irAlSitio(sitio) }, texto);

const tarjetaDeAviso = ({ clase, nombre, texto, con }) =>
  el(
    'div',
    { class: 'aviso ' + (clase === 'error' ? 'choque' : clase) },
    el('div', { class: 'c' }, nombre ?? CLASES[clase]),
    el('p', {}, texto),
    con?.length ? el('ul', {}, ...con.map((sitio) => el('li', {}, irA(sitio, 'Con ' + decirSitio(sitio))))) : null,
  );

/** Alguien sale nombrado en la escena y no consta que esté. */
function sugerenciaDe(escena) {
  const sugerencia = enManuscrito() && estado.editor.sugerencias.find((otra) => otra.escena === escena);
  if (!sugerencia) return [];
  const { texto, linea } = sugerencia,
    nombres = texto.replace(':: presentes ', '');
  return [
    el(
      'div',
      { class: 'aviso' },
      el('div', { class: 'c' }, '¿Quién está?'),
      el('p', {}, `Salen nombrados: ${nombres}. Nombrar a alguien no siempre es que esté.`),
      el('button', { onclick: () => escribirDetrasDe(linea, texto) }, `Añadir «${texto}»`),
    ),
  ];
}

function escribirDetrasDe(linea, texto) {
  const escrito = area().value;
  area().focus();
  seleccionar(finDeLinea(escrito, posicionDeLinea(escrito, linea)));
  teclear('\n' + texto);
}

/** Lo plegado de abajo: los avisos y lo que queda por demostrar en toda la historia. */
function pintarAvisosDeTodo() {
  const { diagnosticos, pendientes } = estado.editor,
    avisos = diagnosticos.filter((aviso) => aviso.principal !== false),
    demuestra = cuenta() || pendientes.length > 0, // en un poema no hay nada que demostrar
    lista = (filas, siNoHay) => (filas.length ? el('ul', {}, ...filas) : el('p', { class: 'dato' }, siNoHay));
  $('ed-tavisos').textContent = [
    cuenta() ? 'Toda la historia' : 'Todo el texto',
    plural(avisos.length, 'aviso', 'avisos'),
    ...(demuestra ? [`${pendientes.length} por demostrar`] : []),
  ].join(' · ');
  $('ed-lista').replaceChildren(
    lista(
      avisos.map((aviso) =>
        el('li', {}, irA(aviso, aviso.texto), el('small', { class: 'dato' }, ' · ' + decirSitio(aviso))),
      ),
      'Todo cuadra.',
    ),
  );
  $('ed-demostrar').hidden = !demuestra;
  $('ed-pend').replaceChildren(
    lista(
      pendientes.map((pendiente) =>
        el('li', {}, pendiente.fichero ? irA(pendiente, pendiente.texto) : pendiente.texto),
      ),
      'Nada pendiente.',
    ),
  );
}
