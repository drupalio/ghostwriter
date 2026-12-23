/** La vista «Trama»: las preguntas de la historia, lo que sabe quien lee y los objetos, en el orden del libro. */

import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { FICHA } from '../formularios/tablas.js';
import { escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';
import { problemasDe } from '../historia/problemas.js';
import { tareaIA } from '../historia/tareas.js';
import { lasPreguntas, losObjetosPorEscenas, losSecretosDelLector } from './filas.js';

/** Los hechos de los que se ocupa esta vista. */
const DE_TRAMA = new Set([
  'abre',
  'avanza',
  'cierra',
  'lector',
  'descubre',
  'revela',
  'menciona',
  'version',
  'soliloquio',
  'aparte',
  'coge',
  'usa',
  'da',
  'deja',
  'muestra',
  'destruye',
  'presenta',
  'hilo',
  'secreto',
  'objeto',
]);

let comoTabla = false;

export function pintarTrama() {
  const verboDe = (linea) => estado.historia.hechos.find((hecho) => hecho.linea === linea)?.verbo;
  $('trama').replaceChildren(
    el(
      'div',
      { class: 'titular', style: 'justify-content:flex-start;gap:8px;flex-wrap:wrap' },
      el('h1', { style: 'margin:0 8px 0 0' }, '¿Qué promete tu historia y qué sabe quien lee?'),
      botonDeForma('Ver como lista', false),
      botonDeForma('Ver como tabla', true),
    ),
    el(
      'p',
      { class: 'dato guia' },
      'Sale de lo que anotas en las escenas. Aquí ves las preguntas que dejas sin responder, lo que el lector necesita saber antes de tiempo y los objetos que aparecen de la nada.',
    ),
    problemasDe(
      ({ clase, hechos }) =>
        ['hueco', 'abierto'].includes(clase) && hechos.some((hecho) => DE_TRAMA.has(verboDe(hecho.linea))),
      'Nada suelto: cada pregunta se responde, el lector sabe lo que necesita y cada objeto sale antes de usarse.',
    ),
    estado.historia.manuscrito
      ? el(
          'div',
          { class: 'acciones', style: 'margin:0 0 20px' },
          el('button', { onclick: () => tareaIA('trama') }, 'Buscar hilos, objetos y muertes con IA'),
          el('span', { class: 'dato' }, 'Cerca de medio minuto por escena.'),
        )
      : '',
    apartado({
      titulo: 'Las preguntas de tu historia',
      ayuda: 'Cada pregunta que el libro le plantea al lector: dónde se plantea, dónde avanza y dónde se responde.',
      ficha: 'Hilo',
      boton: 'Añadir pregunta…',
      filas: lasPreguntas(),
      vacio: 'Todavía no hay preguntas. Apunta cada una que abras: ¿quién envió la carta?, ¿volverá Luis?',
    }),
    apartado({
      titulo: 'Lo que sabe el lector',
      ayuda:
        'Cada secreto: cuándo se entera quien lee, quién se lo cuenta y qué pistas recibe antes.' +
        (comoTabla ? ' El fondo de color empieza donde se entera.' : ''),
      ficha: 'Secreto',
      boton: 'Añadir secreto…',
      filas: losSecretosDelLector(),
      vacio: 'Todavía no hay secretos.',
    }),
    apartado({
      titulo: 'Objetos',
      ayuda: 'Por qué manos pasa cada objeto importante, y cuándo se rompe o se pierde.',
      ficha: 'Objeto',
      boton: 'Añadir objeto…',
      filas: losObjetosPorEscenas(),
      vacio: 'Todavía no hay objetos.',
    }),
  );
}

const botonDeForma = (texto, tabla) =>
  el(
    'button',
    {
      'aria-pressed': comoTabla === tabla,
      onclick: () => {
        comoTabla = tabla;
        pintarTrama();
      },
    },
    texto,
  );

function apartado({ titulo, ayuda, ficha, boton, filas, vacio }) {
  let contenido = el('p', { class: 'dato' }, vacio);
  if (filas.length) contenido = comoTabla ? enTabla(filas) : enLista(filas);
  return el(
    'section',
    {},
    el(
      'div',
      { class: 'titular', style: 'justify-content:flex-start' },
      el('h1', {}, titulo),
      el('button', { onclick: () => hechoNuevo(FICHA, ficha) }, boton),
    ),
    el('p', { class: 'dato', style: 'margin-bottom:8px' }, ayuda),
    contenido,
  );
}

const lineasSinExplicar = () =>
  new Set(
    estado.historia.avisos
      .filter((aviso) => aviso.clase === 'hueco')
      .flatMap((aviso) => aviso.hechos.map((hecho) => hecho.linea)),
  );

const citaDe = (hecho) => (hecho.cita ? `«${hecho.cita}»` : '');

/** Una tarjeta por fila, con sus pasos en orden. Las que tienen algo pendiente van primero. */
function enLista(filas) {
  const { escenas } = estado.historia,
    sinExplicar = lineasSinExplicar(),
    numero = Object.fromEntries(escenas.map((escena, i) => [escena.id, i]));
  const paso = ({ hecho, texto, clase }) =>
    el(
      'li',
      { class: clase + (sinExplicar.has(hecho.linea) ? ' aviso-g' : '') },
      el(
        'button',
        { title: citaDe(hecho), onclick: () => ir(hecho.escena, hecho.linea) },
        el('small', {}, `${hecho.escena}. ${escenaDe(hecho.escena).titulo}`),
        texto,
      ),
    );
  const tarjeta = ({ nombre, nota, falta, pasos }) =>
    el(
      'div',
      { class: 'tarjeta-t' + (falta ? ' mal' : '') },
      el('div', { class: 'cab' }, el('b', {}, nombre), el('span', { class: 'estado' }, nota)),
      pasos.length
        ? el(
            'ol',
            { class: 'camino' },
            ...[...pasos].sort((uno, otro) => numero[uno.hecho.escena] - numero[otro.hecho.escena]).map(paso),
          )
        : el('p', { class: 'dato', style: 'margin:6px 0 0' }, 'Todavía no sale en ninguna escena.'),
    );
  const primeroLoQueFalta = [...filas].sort((una, otra) => !!otra.falta - !!una.falta);
  return el('div', { class: 'tarjetas-t' }, ...primeroLoQueFalta.map(tarjeta));
}

/** Una columna por escena, con el fondo de color en las que dice `tramo`. */
function enTabla(filas) {
  const { escenas } = estado.historia,
    sinExplicar = lineasSinExplicar();
  const paso = ({ hecho, texto, clase }) =>
    el(
      'button',
      {
        class: sinExplicar.has(hecho.linea) ? 'aviso-g' : clase,
        title: citaDe(hecho),
        onclick: () => ir(hecho.escena, hecho.linea),
      },
      texto,
    );
  const fila = ({ nombre, nota, falta, pasos, tramo }) =>
    el(
      'tr',
      {},
      el('th', { scope: 'row' }, nombre, el('small', { class: falta ? 'falta' : '' }, nota)),
      ...escenas.map(({ id }, i) =>
        el('td', { class: tramo?.(i) ? 'tramo' : '' }, ...pasos.filter(({ hecho }) => hecho.escena === id).map(paso)),
      ),
    );
  return el(
    'div',
    { class: 'rejilla' },
    el(
      'table',
      {},
      el(
        'thead',
        {},
        el('tr', {}, el('th'), ...escenas.map(({ id, titulo }) => el('th', { scope: 'col' }, `${id}. ${titulo}`))),
      ),
      el('tbody', {}, ...filas.map(fila)),
    ),
  );
}
