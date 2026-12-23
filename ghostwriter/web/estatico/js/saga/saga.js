/** La vista de una saga: sus libros en orden, lo que no encaja entre ellos y quién es quién. */

import { preguntar } from '../base/dialogos.js';
import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { abrirLibro } from '../historia/abrir.js';
import { cambiarSaga } from './cambiar.js';
import { listaDeLibros } from './libros.js';
import { quienEsQuien } from './quien.js';

export function pintarSaga() {
  const { titulo, avisos, saga } = estado.historia,
    variosMundos = saga.mundos.length > 1;
  $('saga').replaceChildren(
    el(
      'div',
      { class: 'titular', style: 'justify-content:flex-start' },
      el('h1', {}, titulo),
      el('button', { onclick: cambiarTitulo }, 'Cambiar título…'),
    ),
    el(
      'p',
      { class: 'dato guia' },
      'Una saga lee tus libros seguidos, como una sola historia: el segundo empieza con lo que dejó el primero. Lo que se llama igual en dos libros es lo mismo, mientras no digas otra cosa aquí abajo.',
    ),
    el('h2', {}, 'Los libros, en el orden en que se leen'),
    listaDeLibros(saga.libros, variosMundos),
    saga.error ? noSePuedenLeer(saga.error) : entreLibros(avisos, saga.libros),
    ...(saga.dudas.length ? [preguntasDeIdentidad(saga.dudas)] : []),
    ...saga.mundos.flatMap((mundo) => quienEsQuien(mundo, variosMundos)),
  );
}

const noSePuedenLeer = (error) =>
  el(
    'div',
    { class: 'problemas hay' },
    el('h2', {}, 'Ahora mismo no se pueden leer juntos'),
    el('p', {}, error[0].toUpperCase() + error.slice(1) + '.'),
    el('p', {}, 'Arregla ese libro o quítalo de la saga; los demás no cambian.'),
  );

// Lo que no encaja

const tituloDe = (numero) => estado.historia.saga.libros[numero - 1].titulo;

function entreLibros(avisos, libros) {
  if (avisos.length)
    return el(
      'div',
      { class: 'problemas hay' },
      el('h2', {}, plural(avisos.length, 'cosa que no encaja', 'cosas que no encajan') + ' entre los libros'),
      el('ul', { class: 'entre' }, ...avisos.map(filaDeAviso)),
    );
  return el(
    'div',
    { class: 'problemas' },
    el(
      'p',
      {},
      libros.length > 1
        ? 'Los libros encajan: nada de uno contradice a otro.'
        : 'Añade otro libro para comprobar que encajan.',
    ),
  );
}

function filaDeAviso({ clase, motivo, por, pista, hechos }) {
  const sitios = new Map(); // un botón por sitio, aunque haya varios hechos en él
  for (const hecho of hechos) {
    const sitio = `${hecho.escena ? `Escena ${hecho.escena}` : 'Fichas'} del libro ${hecho.libro}`;
    if (!sitios.has(sitio)) sitios.set(sitio, hecho);
  }
  return el(
    'li',
    { class: clase === 'choque' ? 'choque' : '' },
    el('p', {}, motivo),
    por.length
      ? el(
          'p',
          { class: 'pista' },
          `Empezó con un cambio en ${por.length === 1 ? 'el libro' : 'los libros'} ${por.join(' y ')}.`,
        )
      : null,
    pista ? el('p', { class: 'pista' }, pista + '.') : null,
    el(
      'div',
      { class: 'acciones' },
      ...[...sitios].map(([sitio, { libro, archivo, escena, linea }]) =>
        el(
          'button',
          { title: `Abre «${tituloDe(libro)}» ahí`, onclick: () => abrirLibro(archivo, escena, linea) },
          sitio,
        ),
      ),
    ),
  );
}

// Dos que se llaman igual y quizá no son la misma persona: es una pregunta, no un fallo

const preguntasDeIdentidad = (dudas) =>
  el(
    'div',
    { class: 'problemas hay', id: 'sg-dudas' },
    el(
      'h2',
      {},
      dudas.length === 1
        ? `¿${dudas[0].nombre} es la misma persona en todos los libros?`
        : '¿Son la misma persona en todos los libros?',
    ),
    el('ul', { class: 'entre' }, ...dudas.map(filaDeDuda)),
  );

function filaDeDuda({ nombre, numero, motivo, archivo, escena }) {
  const contestar = (accion, dicho) => () => cambiarSaga({ accion, nombre, numero }, dicho);
  return el(
    'li',
    {},
    el('p', {}, motivo + '.'),
    el(
      'div',
      { class: 'acciones' },
      el(
        'button',
        {
          onclick: contestar(
            'distinto',
            `«${nombre}» del libro ${numero} cuenta ahora como otra persona. «Deshacer» lo devuelve.`,
          ),
        },
        'Son dos personas',
      ),
      el(
        'button',
        { onclick: contestar('seguro', `Anotado: «${nombre}» es la misma persona en el libro ${numero}.`) },
        'Es la misma',
      ),
      el(
        'button',
        { title: `Abre «${tituloDe(numero)}» ahí`, onclick: () => abrirLibro(archivo, escena) },
        escena ? `Escena ${escena} del libro ${numero}` : `Abrir el libro ${numero}`,
      ),
    ),
  );
}

async function cambiarTitulo() {
  const campo = el('input', { required: true }),
    { titulo } = estado.historia;
  campo.value = titulo;
  const guardar = await preguntar('Título de la saga', 'Guardar', el('label', {}, 'Título', campo)),
    nuevo = campo.value.trim();
  if (guardar && nuevo && nuevo !== titulo) cambiarSaga({ accion: 'titulo', titulo: campo.value }, 'Título cambiado.');
}
