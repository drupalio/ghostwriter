/**
 * Qué se ve en cada momento: una vista cada vez, y la cabecera.
 *
 * Este módulo no conoce las vistas: principal.js le dice con conectar() qué función pinta cada una. Así cualquier vista
 * puede llamar a pintar() después de un cambio.
 */

import { $, plural } from './dom.js';
import { editorSucio, estado, libre } from './estado.js';

/** Vista → lo que enseña de index.html. Su botón es «v» y su nombre. */
const PARTES = {
  editor: '#editor',
  texto: 'nav,#centro,aside',
  gente: '#gente',
  mapa: '#mapa',
  flujo: '#flujo',
  trama: '#trama',
  reglas: '#reglas',
  evaluar: '#evaluar',
  navegar: '#navegar',
  saga: '#saga',
};
/** Las que una saga no tiene: solo hay «Libros» y el grafo. */
const SOLO_DE_UN_LIBRO = ['editor', 'texto', 'gente', 'mapa', 'flujo', 'trama', 'reglas', 'evaluar'];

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
  if (historia.saga) {
    if (estado.vista !== 'navegar') estado.vista = 'saga';
  } else if (estado.vista === 'saga') estado.vista = 'editor';
  piezas.panel();
  for (const vista of SOLO_DE_UN_LIBRO) $('v' + vista).hidden = !!historia.saga;
  $('vsaga').hidden = !historia.saga;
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
  $('resumen').textContent = estado.historia.saga ? resumenDeSaga() : resumenDeLibro();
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

function resumenDeLibro() {
  const { hechos, avisos } = estado.historia,
    deClase = (clase) => avisos.filter((aviso) => aviso.clase === clase).length,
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
