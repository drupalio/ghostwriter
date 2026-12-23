/** «Quién es quién»: qué personajes, lugares… son los mismos en cada libro, y cómo unirlos o separarlos. */

import { preguntar } from '../base/dialogos.js';
import { el } from '../base/dom.js';
import { estado, navegacion } from '../base/estado.js';
import { irAlGrafo } from '../navegar/preguntas.js';
import { cambiarSaga } from './cambiar.js';
import { nombreDeMundo } from './libros.js';

const QUIEN = {
  personaje: {
    titulo: 'Personajes',
    otro: 'Es otra persona',
    misma: 'Es la misma persona que…',
    vuelve: 'Es la misma persona',
    uno: 'una persona',
  },
  lugar: {
    titulo: 'Lugares',
    otro: 'Es otro lugar',
    misma: 'Es el mismo lugar que…',
    vuelve: 'Es el mismo lugar',
    uno: 'un lugar',
  },
  objeto: {
    titulo: 'Objetos',
    otro: 'Es otro objeto',
    misma: 'Es el mismo objeto que…',
    vuelve: 'Es el mismo objeto',
    uno: 'un objeto',
  },
  secreto: {
    titulo: 'Secretos',
    otro: 'Es otro secreto',
    misma: 'Es el mismo secreto que…',
    vuelve: 'Es el mismo secreto',
    uno: 'un secreto',
  },
  hilo: {
    titulo: 'Preguntas de la trama',
    otro: 'Es otra pregunta',
    misma: 'Es la misma pregunta que…',
    vuelve: 'Es la misma pregunta',
    uno: 'una pregunta',
  },
};

const MUCHOS_LIBROS = 4;
const desplegadas = new Set(['personaje']); // las tablas que ha abierto quien escribe siguen abiertas al repintar

export function quienEsQuien(mundo, variosMundos) {
  const libros = estado.historia.saga.libros.filter((libro) => libro.mundo === mundo && !libro.falta);
  if (libros.length < 2) return [];
  return [
    el('h2', {}, 'Quién es quién' + (variosMundos ? ` · ${nombreDeMundo(mundo) || 'Mundo ' + mundo}` : '')),
    el(
      'p',
      { class: 'dato guia' },
      '✓ quiere decir que sale en ese libro. Si dos se llaman igual y no son lo mismo, sepáralos; si son lo mismo con otro nombre, únelos.',
    ),
    ...Object.keys(QUIEN)
      .map((tipo) => tabla(tipo, mundo, libros))
      .filter(Boolean),
  ];
}

const numerosDeLibro = (cosa) => Object.keys(cosa.libros);
const comoSeLlama = (cosa) => cosa.dice || cosa.nombre;

function tabla(tipo, mundo, libros) {
  const cosas = estado.historia.saga.quien[mundo][tipo];
  if (!cosas.length) return null;
  const enVarios = cosas.filter((cosa) => numerosDeLibro(cosa).length > 1),
    enUno = cosas.filter((cosa) => numerosDeLibro(cosa).length <= 1);
  const parte = (titulo, suyas) =>
    suyas.length
      ? [
          el('tr', { class: 'parte' }, el('th', { colspan: libros.length + 2, scope: 'colgroup' }, titulo)),
          ...suyas.map((cosa) => fila(cosa, tipo, mundo, libros)),
        ]
      : [];
  const desplegable = el(
    'details',
    { class: 'quien' + (libros.length > MUCHOS_LIBROS ? ' ancha' : ''), open: desplegadas.has(tipo) },
    el(
      'summary',
      {},
      el('b', {}, QUIEN[tipo].titulo),
      el(
        'small',
        {},
        enVarios.length ? `${enVarios.length} en más de un libro` : 'ninguno en común',
        cosas.some((cosa) => cosa.parecido) ? el('i', {}, ' · hay nombres parecidos') : null,
      ),
    ),
    el(
      'div',
      { class: 'rejilla' },
      el(
        'table',
        {},
        el(
          'thead',
          {},
          el(
            'tr',
            {},
            el('th', {}),
            ...libros.map(({ numero, titulo }) =>
              el('th', { scope: 'col', title: titulo }, `Libro ${numero}`, el('small', {}, titulo)),
            ),
            el('th', {}),
          ),
        ),
        el('tbody', {}, ...parte('En más de un libro', enVarios), ...parte('Solo en un libro', enUno)),
      ),
    ),
  );
  desplegable.dataset.clave = mundo + '·' + tipo;
  desplegable.ontoggle = () => {
    if (desplegable.open) desplegadas.add(tipo);
    else desplegadas.delete(tipo);
  };
  return desplegable;
}

const fila = (cosa, tipo, mundo, libros) =>
  el(
    'tr',
    {},
    el(
      'th',
      { scope: 'row' },
      estado.historia.saga.error
        ? el('span', {}, comoSeLlama(cosa))
        : el(
            'button',
            {
              class: 'nombre',
              title: 'Qué le pasa en cada libro',
              onclick: () => {
                navegacion.mundo = mundo;
                irAlGrafo(`${tipo}:${cosa.id}`);
              },
            },
            comoSeLlama(cosa),
          ),
      cosa.dice ? el('small', {}, cosa.nombre) : null,
      cosa.distinto ? el('small', {}, `Otro que se llama igual, solo en el libro ${cosa.distinto}`) : null,
      ...cosa.tambien.map(([numero, otro]) =>
        el('small', {}, `En el libro ${numero} se descubre que también es ${otro}`),
      ),
    ),
    ...libros.map((libro) => casilla(cosa, libro)),
    el('td', { class: 'que' }, el('div', { class: 'acciones' }, ...acciones(cosa, tipo, mundo))),
  );

function casilla(cosa, { numero, titulo }) {
  const nombres = cosa.libros[numero];
  let contenido = '—';
  if (nombres)
    contenido = nombres.every((nombre) => nombre === cosa.nombre)
      ? el('span', { title: `Sale en «${titulo}»` }, '✓')
      : nombres.join(', ');
  return el('td', { class: nombres ? 'si' : '', 'data-libro': `Libro ${numero}` }, contenido);
}

// Unir y separar

function acciones(cosa, tipo, mundo) {
  const palabras = QUIEN[tipo];
  if (cosa.distinto)
    return [
      el(
        'button',
        {
          onclick: () =>
            cambiarSaga(
              { accion: 'igual', nombre: cosa.nombre, numero: cosa.distinto },
              `«${cosa.nombre}» vuelve a ser lo mismo en todos los libros.`,
            ),
        },
        palabras.vuelve,
      ),
    ];
  const enOtrosLibros = estado.historia.saga.quien[mundo][tipo].filter(
      (otra) => otra !== cosa && !otra.distinto && !numerosDeLibro(otra).some((numero) => cosa.libros[numero]),
    ),
    parecida = cosa.parecido && enOtrosLibros.find((otra) => otra.nombre === cosa.parecido),
    separables = loQueSePuedeSeparar(cosa);
  return [
    parecida
      ? el(
          'button',
          {
            class: 'quiza',
            title: 'Se llaman parecido, pero para la saga son distintos',
            onclick: () => unir(cosa, parecida, tipo, mundo),
          },
          `¿Es «${parecida.nombre}»?`,
        )
      : null,
    separables.length
      ? el(
          'button',
          { onclick: () => separar(separables, tipo, mundo) },
          palabras.otro + (separables.length > 1 ? '…' : ''),
        )
      : null,
    enOtrosLibros.length
      ? el('button', { onclick: () => elegirConCualUnir(cosa, enOtrosLibros, tipo, mundo) }, palabras.misma)
      : null,
  ].filter(Boolean);
}

/** Un nombre vale para todo lo que se llama así: un objeto «carta» y un secreto «carta» cambian a la vez. */
function tambienCambia(nombres, tipo, mundo) {
  const deEseMundo = estado.historia.saga.quien[mundo],
    otros = Object.keys(QUIEN).filter(
      (otro) => otro !== tipo && deEseMundo[otro].some((cosa) => nombres.includes(cosa.id)),
    );
  if (!otros.length) return '';
  return ` Con el mismo nombre hay también ${otros.map((otro) => QUIEN[otro].uno).join(' y ')}: cambia igual.`;
}

const primerLibro = (cosa) => Math.min(...numerosDeLibro(cosa).map(Number));

/** Se queda con el nombre de la que sale antes. */
function unir(una, otra, tipo, mundo) {
  const [primera, segunda] = primerLibro(una) <= primerLibro(otra) ? [una, otra] : [otra, una],
    ademas = tambienCambia([primera.id, segunda.id], tipo, mundo);
  cambiarSaga(
    { accion: 'mismo', nombre: primera.id, otro: segunda.id },
    `«${primera.nombre}» y «${segunda.nombre}» cuentan ahora como lo mismo.${ademas} «Deshacer» los separa.`,
  );
}

async function elegirConCualUnir(cosa, candidatas, tipo, mundo) {
  const elegida = el(
    'select',
    {},
    ...candidatas.map((otra, i) =>
      el('option', { value: i }, `${comoSeLlama(otra)} (libro ${numerosDeLibro(otra).join(', ')})`),
    ),
  );
  if (await preguntar(comoSeLlama(cosa), 'Unir', el('label', {}, QUIEN[tipo].misma, elegida)))
    unir(cosa, candidatas[elegida.value], tipo, mundo);
}

/**
 * Los nombres que se pueden apartar de esta cosa: [{ texto, cambio }].
 * Si se unió a mano con otro nombre, se separa ese nombre; si se llama igual, se dice en qué libro es distinta.
 */
function loQueSePuedeSeparar(cosa) {
  const primero = primerLibro(cosa),
    libros = Object.entries(cosa.libros),
    vistos = new Set(),
    separables = [];
  for (const [numero, nombres] of libros)
    for (const nombre of nombres) {
      const texto = `«${nombre}», del libro ${numero}`;
      if (nombre === cosa.id) {
        if (+numero !== primero || libros.length > 2)
          separables.push({ texto, cambio: { accion: 'distinto', nombre, numero: +numero } });
      } else if (!vistos.has(nombre)) {
        vistos.add(nombre);
        separables.push({ texto, cambio: { accion: 'separar', nombre } });
      }
    }
  return separables;
}

async function separar(separables, tipo, mundo) {
  let elegido = separables[0];
  if (separables.length > 1) {
    const cual = el('select', {}, ...separables.map(({ texto }, i) => el('option', { value: i }, texto))),
      etiqueta = el('label', {}, '¿Cuál es distinto de los demás?', cual);
    if (!(await preguntar(QUIEN[tipo].otro, 'Separar', etiqueta))) return;
    elegido = separables[cual.value];
  }
  const { texto, cambio } = elegido,
    ademas = tambienCambia([cambio.nombre], tipo, mundo);
  cambiarSaga(
    cambio,
    `${texto[0].toUpperCase() + texto.slice(1)}, cuenta ahora por separado.${ademas} «Deshacer» lo devuelve.`,
  );
}
