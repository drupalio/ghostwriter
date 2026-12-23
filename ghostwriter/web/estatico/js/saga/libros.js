/** Los libros de la saga, como tarjetas que se ordenan arrastrándolas o con las flechas. */

import { preguntar } from '../base/dialogos.js';
import { $, decir, el, icono, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { abrirLibro, archivos } from '../historia/abrir.js';
import { cambiarSaga } from './cambiar.js';

const PRINCIPAL = 'principal';
const ANCHO_DE_MOVIL = 700; // por debajo, las tarjetas van una encima de otra

export const nombreDeMundo = (mundo) => (mundo === PRINCIPAL ? 'Mundo principal' : null);

let levantado = null; // la posición del libro que se está arrastrando

export const listaDeLibros = (libros, variosMundos) =>
  el(
    'ol',
    { class: 'libros' },
    ...libros.map((libro, i) => tarjetaDeLibro(libro, i, libros.length, variosMundos)),
    el('li', { class: 'libro mas' }, el('button', { onclick: anadirLibro }, '+ Añadir un libro')),
  );

function tarjetaDeLibro(libro, i, cuantos, variosMundos) {
  const sePuedeMover = cuantos > 1;
  const tarjeta = el(
    'li',
    { class: 'libro' + (libro.fallo ? ' mal' : ''), draggable: sePuedeMover ? 'true' : 'false' },
    el(
      'div',
      { class: 'lomo' },
      el('span', { class: 'num' }, String(libro.numero)),
      sePuedeMover ? icono('agarre', 'ico agarre') : null,
    ),
    el('b', {}, libro.titulo),
    el(
      'small',
      {},
      libro.fallo ? libro.fallo : `${plural(libro.escenas, 'escena', 'escenas')} · ${rutaCorta(libro.archivo)}`,
    ),
    ...avisosDelLibro(libro),
    variosMundos || libro.mundo !== PRINCIPAL
      ? el('small', { class: 'mundo' }, nombreDeMundo(libro.mundo) || `Mundo: ${libro.mundo}`)
      : null,
    botonesDeLibro(libro, i, cuantos),
    botonesLeves(libro, cuantos),
  );
  hacerArrastrable(tarjeta, libro, i);
  return tarjeta;
}

/** Sin la carpeta, si es la misma que la de la saga. */
function rutaCorta(archivo) {
  const saga = estado.historia.archivo,
    carpeta = saga.slice(0, saga.lastIndexOf('/') + 1);
  return archivo.startsWith(carpeta) ? archivo.slice(carpeta.length) : archivo;
}

const avisosDelLibro = ({ archivo, senales, contradicciones }) => [
  senales
    ? el(
        'button',
        {
          class: 'pendientes',
          title: 'Otro libro ha cambiado algo que este usa. Ábrelo para verlo.',
          onclick: () => abrirLibro(archivo),
        },
        plural(senales, 'aviso de otro libro', 'avisos de otros libros'),
      )
    : null,
  contradicciones.length
    ? el(
        'small',
        { class: 'choca', title: contradicciones.join('\n') },
        plural(contradicciones.length, 'contradicción', 'contradicciones') + ' en este libro',
      )
    : null,
];

function botonesDeLibro({ titulo, archivo, falta }, i, cuantos) {
  const flecha = (texto, adonde, hacia, disabled) =>
    el(
      'button',
      {
        class: 'mover',
        title: `Ponerlo ${adonde}`,
        'aria-label': `Poner «${titulo}» ${adonde}`,
        disabled,
        onclick: () => moverConFlecha(i, hacia),
      },
      texto,
    );
  return el(
    'div',
    { class: 'acciones' },
    el(
      'button',
      {
        class: falta ? '' : 'fuerte',
        disabled: falta,
        title: falta ? 'El archivo no está en la carpeta' : 'Abre el libro para escribir en él',
        onclick: () => abrirLibro(archivo),
      },
      'Abrir',
    ),
    flecha('←', 'antes', i - 1, i === 0),
    flecha('→', 'después', i + 1, i === cuantos - 1),
  );
}

const botonesLeves = (libro, cuantos) =>
  el(
    'div',
    { class: 'acciones leves' },
    el(
      'button',
      {
        title:
          'Para un sueño, un cuento o una versión alternativa: usa los mismos nombres, pero lo que pasa ahí no se compara con los demás libros',
        onclick: () => cambiarDeMundo(libro),
      },
      'Otro mundo…',
    ),
    el(
      'button',
      {
        title: 'Lo saca de la saga. El libro no se borra.',
        disabled: cuantos === 1,
        onclick: () =>
          cambiarSaga(
            { accion: 'quitar', numero: libro.numero },
            `«${libro.titulo}» ya no está en la saga. El libro sigue en tu carpeta; «Deshacer» lo vuelve a poner.`,
          ),
      },
      'Quitar de la saga',
    ),
  );

// Ordenar

/** Contesta si el libro ha cambiado de sitio. */
async function mover(desde, hasta) {
  const { libros } = estado.historia.saga,
    orden = libros.map((libro) => libro.numero);
  orden.splice(hasta, 0, ...orden.splice(desde, 1));
  if (orden.every((numero, i) => numero === i + 1)) return false;
  return cambiarSaga(
    { accion: 'orden', orden },
    `«${libros[desde].titulo}» es ahora el libro ${hasta + 1}. «Deshacer» lo devuelve a su sitio.`,
  );
}

/** Después de mover, el foco sigue en la flecha, para poder pulsarla otra vez. */
async function moverConFlecha(desde, hasta) {
  if (!(await mover(desde, hasta))) return;
  const flechas = document.querySelectorAll('#saga .libro')[hasta].querySelectorAll('.mover'),
    [pulsada, otra] = hasta < desde ? flechas : [...flechas].reverse();
  (pulsada.disabled ? otra : pulsada).focus();
}

function hacerArrastrable(tarjeta, libro, i) {
  const caeDetras = (evento) => {
    const { top, left, height, width } = tarjeta.getBoundingClientRect();
    return innerWidth <= ANCHO_DE_MOVIL ? evento.clientY > top + height / 2 : evento.clientX > left + width / 2;
  };
  const sinMarca = (elemento) => elemento.classList.remove('antes', 'despues'),
    esOtro = () => levantado != null && levantado !== i;
  tarjeta.ondragstart = (evento) => {
    levantado = i;
    evento.dataTransfer.setData('text/plain', libro.titulo);
    evento.dataTransfer.effectAllowed = 'move';
    tarjeta.classList.add('levantada');
  };
  tarjeta.ondragend = () => {
    levantado = null;
    tarjeta.classList.remove('levantada');
    document.querySelectorAll('#saga .libro').forEach(sinMarca);
  };
  tarjeta.ondragover = (evento) => {
    if (!esOtro()) return;
    evento.preventDefault();
    sinMarca(tarjeta);
    tarjeta.classList.add(caeDetras(evento) ? 'despues' : 'antes');
  };
  tarjeta.ondragleave = () => sinMarca(tarjeta);
  tarjeta.ondrop = (evento) => {
    evento.preventDefault();
    sinMarca(tarjeta);
    if (!esOtro()) return;
    const hueco = i + (caeDetras(evento) ? 1 : 0);
    mover(levantado, levantado < hueco ? hueco - 1 : hueco); // al quitarlo de su sitio, los de detrás bajan uno
  };
}

// Añadir y cambiar de mundo

async function anadirLibro() {
  let lista;
  try {
    lista = await archivos();
  } catch (error) {
    return decir(error.message);
  }
  const { archivo, saga } = estado.historia,
    yaEsta = new Set(saga.libros.map((libro) => libro.archivo)),
    quedan = lista.historias.filter((historia) => !yaEsta.has(historia) && !historia.includes('.propuesta.'));
  $('archivo').value = archivo;
  if (!quedan.length)
    return decir('Todas las historias de la carpeta están ya en esta saga. Con «Nueva…» creas otra.', true);
  const elegida = el('select', {}, ...quedan.map((historia) => el('option', { value: historia }, historia)));
  const anadir = await preguntar(
    'Añadir un libro',
    'Añadir',
    el('label', {}, 'Historia', elegida),
    el(
      'p',
      { class: 'dato', style: 'margin:0' },
      'Se pone el último; luego lo arrastras a su sitio. El libro no cambia.',
    ),
  );
  if (anadir)
    cambiarSaga(
      { accion: 'anadir', libro: elegida.value },
      `«${elegida.value}» es ahora el libro ${saga.libros.length + 1}.`,
    );
}

async function cambiarDeMundo({ titulo, numero, mundo: actual }) {
  const campo = el('input', { list: 'lmundos', placeholder: 'Sueño' }),
    otros = estado.historia.saga.mundos.filter((mundo) => mundo !== PRINCIPAL);
  if (actual !== PRINCIPAL) campo.value = actual;
  const guardar = await preguntar(
    `¿En qué mundo pasa «${titulo}»?`,
    'Guardar',
    el(
      'label',
      {},
      'Mundo (vacío: el principal)',
      campo,
      el('datalist', { id: 'lmundos' }, ...otros.map((mundo) => el('option', { value: mundo }))),
    ),
    el(
      'p',
      { class: 'dato', style: 'margin:0' },
      'Los libros de mundos distintos no se comparan entre sí. Sirve para un sueño, un cuento o una versión alternativa: los mismos nombres, pero otra historia.',
    ),
  );
  const mundo = campo.value.trim() || PRINCIPAL;
  if (guardar && mundo !== actual)
    cambiarSaga(
      { accion: 'mundo', numero, mundo },
      mundo === PRINCIPAL
        ? `«${titulo}» vuelve al mundo principal.`
        : `«${titulo}» pasa en el mundo «${mundo}»: ya no se compara con los de otros mundos.`,
    );
}
