/** La vista «Flujo»: qué escena lleva a cuál y, en punteado, por dónde podría ir la historia. */

import { api } from '../base/api.js';
import { $, decir, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import {
  caminosDesde,
  diagramaCon,
  estrenar,
  guardarDescartados,
  mejoresCaminos,
  mirada,
  todosLosCaminos,
} from './datos.js';
import { dibujarFlujo } from './dibujo.js';
import { pintarLado } from './panel.js';
import { escenaDe } from '../historia/datos.js';

const TIEMPO_BUSCANDO = 15000; // en un libro largo no se miran todas las escenas de entrada

let conCaminos = true,
  libroEntero = false;

const seSigueMirando = (esta) => mirada === esta && estado.vista === 'flujo';

export async function pintarFlujo() {
  const { historia } = estado;
  if (mirada.historia === historia) {
    if (!mirada.datos) return; // se están pidiendo
    pintarTodo();
    buscarCaminos(mirada);
    return;
  }
  const esElMismoLibro = mirada.archivo === historia.archivo,
    esta = estrenar({
      historia,
      archivo: historia.archivo,
      elegida: esElMismoLibro ? mirada.elegida : null,
      caminos: {},
    });
  if (!esElMismoLibro) {
    $('fl-dib').replaceChildren(el('p', { class: 'dato' }, 'Dibujando el flujo…'));
    $('fl-pan').replaceChildren();
  }
  try {
    esta.datos = await api('flujo?archivo=' + encodeURIComponent(esta.archivo));
  } catch (error) {
    if (mirada !== esta) return;
    estrenar({});
    $('fl-dib').replaceChildren(el('p', { class: 'dato' }, error.message));
    return;
  }
  if (!seSigueMirando(esta)) return;
  pintarTodo();
  buscarCaminos(esta);
}

const pedirCaminos = ({ archivo }, escena) => api('caminos?' + new URLSearchParams({ archivo, escena }));

/** Escena a escena, primero donde hay un giro y al final del libro. Los que falten se piden al pulsar cada escena. */
async function buscarCaminos(esta) {
  if (esta.buscando || esta.completa) return;
  esta.buscando = true;
  const { nodos, orden } = esta.datos,
    empezo = performance.now(),
    conGiro = new Set(nodos.filter((nodo) => nodo.tipo === 'giro').map((nodo) => nodo.escena)),
    esPrimera = (escena) => conGiro.has(escena) || escena === orden.at(-1);
  for (const escena of [...orden.filter(esPrimera), ...orden.filter((otra) => !esPrimera(otra))]) {
    if (esta.caminos[escena]) continue;
    if (!seSigueMirando(esta)) {
      esta.buscando = false;
      return;
    }
    if (performance.now() - empezo > TIEMPO_BUSCANDO) break;
    try {
      esta.caminos[escena] = await pedirCaminos(esta, escena);
    } catch {
      break;
    }
    if (mirada === esta && $('fl-va'))
      $('fl-va').textContent = `Buscando caminos… ${Object.keys(esta.caminos).length} de ${orden.length} escenas`;
  }
  esta.buscando = false;
  esta.completa = true;
  if (seSigueMirando(esta)) pintarTodo();
}

// Elegir y descartar

const cajaDe = (id) => document.querySelector(`.fl[data-id="${CSS.escape(id)}"]`);

/** Elige una caja, o la suelta si ya lo estaba. El dibujo cambia: se mueve para que la caja no salte de sitio. */
function elegir(id) {
  const lienzo = $('fl-dib'),
    alturaDeAntes = cajaDe(id)?.getBoundingClientRect().top;
  mirada.elegida = mirada.elegida === id ? null : id;
  pintarTodo();
  const caja = cajaDe(id);
  if (caja) {
    const sitio = caja.getBoundingClientRect(),
      marco = lienzo.getBoundingClientRect();
    lienzo.scrollTop += sitio.top - (alturaDeAntes ?? marco.top + marco.height / 3);
    if (sitio.left < marco.left || sitio.right > marco.right)
      lienzo.scrollLeft += sitio.left - marco.left - marco.width / 2 + sitio.width / 2;
    caja.focus({ preventScroll: true });
  }
  if (mirada.elegida?.startsWith('e:')) traerSusCaminos(mirada, mirada.elegida.slice(2));
}

async function traerSusCaminos(esta, escena) {
  if (!escenaDe(escena) || esta.caminos[escena]) return;
  try {
    esta.caminos[escena] = await pedirCaminos(esta, escena);
    if (seSigueMirando(esta) && esta.elegida === 'e:' + escena) pintarTodo();
  } catch (error) {
    decir(error.message);
  }
}

function descartar(temas) {
  guardarDescartados(temas);
  mirada.elegida = null;
  pintarTodo();
}

// Pintar

function pintarTodo() {
  const lienzo = $('fl-dib'),
    { scrollTop, scrollLeft } = lienzo;
  if (!mirada.datos.orden.length) {
    lienzo.replaceChildren(
      presentacion(),
      el('p', { class: 'dato' }, 'Cuando tengas escenas, aquí verás cómo se encadenan.'),
    );
    $('fl-pan').replaceChildren();
    return;
  }
  const mejores = mejoresCaminos(),
    diagrama = diagramaCon(caminosALaVista(mejores)),
    dibujo = dibujarFlujo(diagrama, { elegida: mirada.elegida, entero: libroEntero, elegir });
  lienzo.replaceChildren(presentacion(), clave(), opciones(), dibujo);
  if (libroEntero) {
    lienzo.scrollTop = 0;
    const alto = lienzo.getBoundingClientRect().bottom - dibujo.getBoundingClientRect().top - 16;
    dibujo.style.height = Math.max(320, alto) + 'px';
  } else {
    lienzo.scrollTop = scrollTop;
    lienzo.scrollLeft = scrollLeft;
  }
  pintarLado(mejores, { elegir, descartar });
}

/** Los mejores, más los de la caja elegida. Si el camino elegido ya no existe, lo suelta. */
function caminosALaVista(mejores) {
  const { elegida } = mirada,
    vistos = conCaminos ? [...mejores] : [];
  let suyos = [];
  if (elegida?.startsWith('e:')) suyos = caminosDesde(elegida.slice(2)).slice(0, 4);
  if (elegida?.startsWith('c:')) {
    suyos = todosLosCaminos().filter((camino) => 'c:' + camino.id === elegida);
    if (!suyos.length) mirada.elegida = null;
  }
  for (const camino of suyos) if (!vistos.some(({ id }) => id === camino.id)) vistos.push(camino);
  return vistos;
}

const presentacion = () =>
  el(
    'div',
    {},
    el('div', { class: 'titular' }, el('h1', {}, '¿Qué lleva a qué?')),
    el(
      'p',
      { class: 'dato guia' },
      'Cada flecha dice por qué una escena lleva a otra: lo que alguien descubre y luego usa, un objeto que cambia de manos, una regla que se cumple. En punteado, los caminos que la historia podría tomar.',
    ),
  );

function clave() {
  const muestra = (clase, texto) => el('span', {}, el('i', { class: clase }), texto);
  return el(
    'p',
    { class: 'clave' },
    muestra('cj', 'Escena'),
    muestra('cj giro', 'Escena con un giro'),
    muestra('cj pregunta', 'Pregunta que mueve la trama'),
    muestra('cj camino', 'Camino posible'),
    muestra('sw escrito', 'Lo escrito'),
    muestra('sw posible', 'Lo que podría pasar'),
  );
}

function opciones() {
  const casilla = (texto, checked, alCambiar) =>
    el(
      'label',
      {},
      el('input', { type: 'checkbox', checked, onchange: (evento) => alCambiar(evento.target.checked) }),
      texto,
    );
  return el(
    'div',
    { class: 'barra' },
    casilla('Ver los caminos posibles', conCaminos, (marcada) => {
      conCaminos = marcada;
      if (!marcada && mirada.elegida?.startsWith('c:')) mirada.elegida = null;
      pintarTodo();
    }),
    casilla('Ver el libro entero', libroEntero, (marcada) => {
      libroEntero = marcada;
      $('fl-dib').scrollTop = 0;
      pintarTodo();
    }),
    el('span', { id: 'fl-va', class: 'dato', role: 'status' }, mirada.completa ? '' : 'Buscando caminos…'),
  );
}
