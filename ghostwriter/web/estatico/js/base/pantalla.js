/**
 * Qué se ve en cada momento: una vista cada vez, y la cabecera.
 *
 * Este módulo no conoce las vistas: principal.js le dice con conectar() qué función pinta cada una. Así cualquier vista
 * puede llamar a pintar() después de un cambio.
 */

import { $, plural } from './dom.js';
import { editorSucio, estado, libre } from './estado.js';
import { conSuNombre, rotular, segunGenero } from './genero.js';

/** Vista → lo que enseña de index.html. Su botón es «v» y su nombre. */
const PARTES = {
  editor: '#editor',
  escritor: '#escritor',
  texto: 'nav,#centro,aside',
  fuentes: '#fuentes',
  gente: '#gente',
  mapa: '#mapa',
  flujo: '#flujo',
  trama: '#trama',
  reglas: '#reglas',
  evaluar: '#evaluar',
  navegar: '#navegar',
  saga: '#saga',
};
/** Las que tiene cada cosa que se abre. La primera es la que sale si la de antes no está. */
const DE_UNA_SAGA = ['saga', 'navegar'];
const DE_CADA_GENERO = {
  novela: Object.keys(PARTES).filter((vista) => !['saga', 'fuentes'].includes(vista)),
  ensayo: ['editor', 'escritor', 'texto', 'fuentes'],
  poema: ['editor', 'escritor', 'texto'],
  prosa: ['editor', 'escritor', 'texto'],
};

const susVistas = (historia) => (historia.saga ? DE_UNA_SAGA : segunGenero(DE_CADA_GENERO));

let piezas;

/**
 * Lo que esta pantalla usa de los demás módulos:
 *
 *   vistas         { nombre: función que la pinta }
 *   panel          pinta el panel de preguntas
 *   cabecera       funciones que pintan algo junto al resumen
 *   abrirSaga      abre la saga del libro
 *   guardarEditor  guarda lo escrito en el Editor
 */
export function conectar(conexiones) {
  piezas = conexiones;
}

/** Antes de salir: guarda lo escrito en el Editor. Contesta si se puede salir. */
export async function soltar() {
  if (editorSucio()) await piezas.guardarEditor();
  return libre();
}

export function pintar() {
  const { historia } = estado;
  if (!historia) return;
  const vistas = susVistas(historia);
  if (!vistas.includes(estado.vista)) estado.vista = vistas[0];
  rotular();
  piezas.panel();
  for (const vista of Object.keys(PARTES)) $('v' + vista).hidden = !vistas.includes(vista);
  pintarBotonDeSaga(historia.sagas?.[0]);
  pintarResumen();
  $('deshacer').disabled = !historia.deshacer;
  $('menu').open = false;
  for (const [vista, partes] of Object.entries(PARTES)) {
    $('v' + vista).setAttribute('aria-pressed', estado.vista === vista);
    for (const parte of document.querySelectorAll(partes)) parte.hidden = estado.vista !== vista;
  }
  if (estado.vista !== 'navegar' && location.hash.includes('&v='))
    history.replaceState(null, '', '#' + encodeURIComponent(historia.archivo));
  return piezas.vistas[estado.vista]();
}

function pintarBotonDeSaga(saga) {
  $('vsagas').hidden = !saga;
  if (!saga) return;
  $('vsagas').textContent = `Libro ${saga.libro} de «${saga.titulo}»`;
  $('vsagas').title =
    'Este libro es parte de una saga. Pulsa para verla.' +
    (saga.resuelve
      ? ` ${plural(saga.resuelve, 'aviso suyo no sale aquí, porque lo explica otro libro', 'avisos suyos no salen aquí, porque los explican otros libros')}.`
      : '');
  $('vsagas').onclick = () => piezas.abrirSaga(saga.archivo);
}

export function pintarResumen() {
  $('resumen').textContent = estado.historia.saga ? resumenDeSaga() : segunGenero(RESUMENES)(estado.historia);
  for (const pintarParte of piezas.cabecera) pintarParte();
}

function resumenDeSaga() {
  const { saga, avisos } = estado.historia,
    dentro = saga.libros.reduce((suma, libro) => suma + libro.contradicciones.length, 0);
  let resumen = plural(saga.libros.length, 'libro', 'libros') + ', ';
  if (saga.error) return resumen + 'no se pueden leer juntos';
  resumen += plural(avisos.length, 'aviso entre libros', 'avisos entre libros');
  return dentro ? `${resumen}, ${plural(dentro, 'contradicción', 'contradicciones')} dentro de un libro` : resumen;
}

/** En un ensayo: lo que no tiene su fuente y, aparte, las ideas y las respuestas del plan que aún no están en el texto. */
function resumenDeEnsayo({ avisos }) {
  const faltan = avisos.filter(({ tipo }) => tipo === 'plan').length,
    otros = avisos.length - faltan;
  return [
    otros ? plural(otros, 'aviso', 'avisos') : 'Citas y cifras con su fuente',
    faltan ? plural(faltan, 'cosa del plan por escribir', 'cosas del plan por escribir') : null,
  ]
    .filter(Boolean)
    .join(', ');
}

/** En un poemario o unas canciones: cuántos hay, con sus versos, y qué versos no cumplen su forma. */
function resumenDePoemas({ poemas, avisos }) {
  const versos = poemas.reduce((suma, poema) => suma + poema.versos.length, 0);
  return [
    plural(poemas.length, conSuNombre('escena'), conSuNombre('escenas')),
    plural(versos, 'verso', 'versos'),
    avisos.length ? plural(avisos.length, 'aviso', 'avisos') : null,
  ]
    .filter(Boolean)
    .join(', ');
}

/** En una carta o un manual: lo que no ha dicho el autor y, aparte, lo que tiene que rellenar o comprobar. */
function resumenDeProsa({ avisos }) {
  const suyos = avisos.filter(({ clase }) => clase === 'abierto').length,
    otros = avisos.length - suyos;
  return (
    [
      otros ? plural(otros, 'aviso', 'avisos') : null,
      suyos ? plural(suyos, 'cosa por completar', 'cosas por completar') : null,
    ]
      .filter(Boolean)
      .join(', ') || 'Nombres y cifras: los tuyos'
  );
}

function resumenDeNovela({ hechos, avisos }) {
  const deClase = (clase) => avisos.filter((aviso) => aviso.clase === clase).length,
    dudas = hechos.filter((hecho) => hecho.duda).length,
    entreLibros = deClase('saga');
  return [
    plural(deClase('choque'), 'contradicción', 'contradicciones'),
    entreLibros ? plural(entreLibros, 'aviso entre libros', 'avisos entre libros') : null,
    dudas ? plural(dudas, 'por aprobar', 'por aprobar') : null,
  ]
    .filter(Boolean)
    .join(', ');
}

const RESUMENES = {
  novela: resumenDeNovela,
  ensayo: resumenDeEnsayo,
  poema: resumenDePoemas,
  prosa: resumenDeProsa,
};
