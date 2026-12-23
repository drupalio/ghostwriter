/** La columna de la derecha del flujo: los caminos posibles o, con una caja elegida, todo lo que la rodea. */

import { api } from '../base/api.js';
import { $, decir, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { caminosDesde, decirEscena, descartados, loQueCambiaria, mirada, temaDe, todosLosCaminos } from './datos.js';
import { irEditor } from '../historia/ir.js';
import { tareaIA } from '../historia/tareas.js';
import { llevar } from '../reglas/llevar.js';
import { descartarIdea } from '../reglas/sugerencias.js';

/** Lo que la vista deja hacer desde aquí: elegir(id) y descartar(temas). Se lo da pintarLado. */
let acciones;

/** `mejores`: los caminos que se ven de entrada. */
export function pintarLado(mejores, { elegir, descartar }) {
  acciones = { elegir, descartar };
  $('fl-pan').replaceChildren(...contenido(mejores));
}

function contenido(mejores) {
  const { elegida, datos } = mirada;
  if (!elegida) return sinElegir(mejores);
  const volver = el(
    'div',
    { class: 'acciones volver' },
    el('button', { onclick: () => acciones.elegir(elegida) }, '← Ver todos'),
  );
  if (elegida.startsWith('c:')) {
    const camino = todosLosCaminos().find(({ id }) => 'c:' + id === elegida);
    return [volver, ...(camino.clase === 'ia' ? idea(camino) : unCamino(camino))];
  }
  const nodo = datos.nodos.find(({ id }) => id === elegida);
  if (!nodo) {
    mirada.elegida = null;
    return sinElegir(mejores);
  }
  if (nodo.tipo === 'pregunta' || nodo.tipo === 'abierto') return [volver, ...pregunta(nodo.hilo)];
  return [volver, ...(nodo.tipo === 'trasfondo' ? trasfondo(nodo) : escena(nodo))];
}

// Piezas

const dato = (...texto) => el('p', { class: 'dato', style: 'margin:0' }, ...texto);

const lista = (titulo, renglones) => (renglones.length ? [el('h2', {}, titulo), el('ul', {}, ...renglones)] : []);

const listaDeTextos = (titulo, textos) =>
  lista(
    titulo,
    textos.map((texto) => el('li', {}, texto)),
  );

const renglon = (texto, nota, alPulsar, clase = null) =>
  el(
    'li',
    clase ? { class: clase } : {},
    el('button', { onclick: alPulsar }, texto),
    nota ? el('small', {}, nota) : null,
  );

function renglonDeCamino(camino, conEscena) {
  const cambia = loQueCambiaria(camino),
    nota = conEscena ? `Desde la escena ${camino.escena} · ${cambia[0].toLowerCase()}${cambia.slice(1)}` : cambia;
  return renglon(camino.texto, nota, () => acciones.elegir('c:' + camino.id), 'cam');
}

const irAEscena = (id) => () => acciones.elegir('e:' + id);

// Sin nada elegido

function sinElegir(mejores) {
  const { caminos, completa, datos } = mirada,
    vistas = Object.keys(caminos).length,
    fuera = descartados().size,
    quedaAProposito = (hilo) => datos.nodos.find(({ id }) => id === 'x:' + hilo)?.aposta,
    abiertas = datos.nodos.filter(
      ({ tipo, abierta, hilo }) => tipo === 'pregunta' && abierta && !quedaAProposito(hilo),
    );
  let losMejores = el('p', {}, 'Buscando…');
  if (mejores.length)
    losMejores = el('ul', { style: 'margin-top:12px' }, ...mejores.map((camino) => renglonDeCamino(camino, true)));
  else if (completa)
    losMejores = el(
      'p',
      {},
      'No hay ninguno todavía. Aparecen cuando anotas quién descubre un secreto, quién muere, quién da un objeto o qué reglas tiene tu mundo.',
    );
  return [
    el('h1', {}, 'Caminos posibles'),
    dato(
      'Salen de lo que ya has escrito, y Ghostwriter prueba cada uno contra el resto de la historia. Pulsa uno para ver qué cambiaría, o una escena para ver los suyos.',
    ),
    losMejores,
    ...(completa && vistas < datos.orden.length
      ? [
          el(
            'p',
            { class: 'dato' },
            `He mirado ${vistas} de ${datos.orden.length} escenas. Pulsa cualquier otra para ver sus caminos.`,
          ),
        ]
      : []),
    ...(fuera
      ? [
          el(
            'div',
            { class: 'acciones' },
            el(
              'button',
              { onclick: () => acciones.descartar([]) },
              `Recuperar ${plural(fuera, 'descartado', 'descartados')}`,
            ),
          ),
        ]
      : []),
    ...lista(
      'Preguntas sin responder',
      abiertas.map(({ id, texto, escena }) =>
        renglon(texto, `Se plantea en la escena ${escena}`, () => acciones.elegir(id)),
      ),
    ),
  ];
}

// Un camino

const deDondeSale = ({ escena }) =>
  dato(
    'Un camino posible desde la ',
    el('button', { class: 'nv-ir', onclick: irAEscena(escena) }, decirEscena(escena).replace(/^E/, 'e')),
    '.',
  );

/** Uno que propone la IA de este equipo. */
function idea(camino) {
  const { escena, plazo, texto, vieja, idea: propuesta } = camino,
    descartar = () => {
      mirada.elegida = null;
      descartarIdea({ escena, plazo, que: propuesta.que });
    };
  return [
    el('h1', {}, texto),
    deDondeSale(camino),
    ...(vieja ? [el('p', { class: 'dato' }, 'El texto ha cambiado desde que la IA lo propuso.')] : []),
    el('p', {}, `Idea de la IA de este equipo. Nace de la escena ${propuesta.escena}: «${propuesta.cita}»`),
    ...listaDeTextos(
      'Supondría que',
      propuesta.hechos.map((hecho) => hecho.frase),
    ),
    el(
      'div',
      { class: 'acciones' },
      el(
        'button',
        { class: 'fuerte', onclick: () => llevar(propuesta, estado.historia.orden.indexOf(escena)) },
        'Llevar a una escena…',
      ),
      el('button', { onclick: descartar }, 'No me interesa'),
    ),
  ];
}

/** Uno que sale de lo escrito. */
function unCamino(camino) {
  const { texto, toca, aqui, arregla, nota } = camino,
    [saga] = estado.historia.sagas || [];
  return [
    el('h1', {}, texto),
    deDondeSale(camino),
    ...lista(
      'Tendrías que cambiar',
      toca.map(({ escena, motivos }) => renglon(decirEscena(escena), motivos.join('. '), irAEscena(escena))),
    ),
    ...listaDeTextos('En esta misma escena', aqui),
    ...listaDeTextos('Arreglaría', arregla),
    ...(toca.length || aqui.length
      ? []
      : [el('p', {}, 'Encaja: nada de lo que has escrito lo contradice.' + (nota ? ' ' + nota : ''))]),
    ...(saga
      ? [
          el(
            'p',
            { class: 'dato' },
            `Solo he mirado este libro. Si lo pruebas, avisaré a los otros libros de «${saga.titulo}» que dependan de esto.`,
          ),
        ]
      : []),
    el(
      'div',
      { class: 'acciones' },
      el(
        'button',
        {
          class: 'fuerte',
          title: 'Abre una copia aparte con este cambio ya anotado',
          onclick: () => seguirCamino(camino, 'probar'),
        },
        'Probarlo en un borrador',
      ),
      el(
        'button',
        {
          title: 'Lo deja como pendiente en la escena, para pensarlo después',
          onclick: () => seguirCamino(camino, 'apuntar'),
        },
        'Apuntarlo',
      ),
      el('button', { onclick: () => acciones.descartar([...descartados(), temaDe(camino)]) }, 'No me interesa'),
    ),
    el(
      'p',
      { class: 'dato' },
      'El borrador es una copia aparte: tu historia se queda como está. Ghostwriter cambia los hechos anotados; el texto lo escribes tú.',
    ),
  ];
}

/** `accion`: «probar» (en un borrador) o «apuntar» (como pendiente). */
async function seguirCamino({ id, escena, toca }, accion) {
  try {
    const { historia, borrador } = await api('camino', { archivo: estado.historia.archivo, escena, id, accion });
    mirada.elegida = 'e:' + escena;
    estado.historia = historia;
    estado.editor = null;
    pintar();
    if (accion === 'apuntar') return decir(`Apuntado como pendiente en la escena ${escena}.`, true);
    const cuales = toca.length ? toca.map((cambio) => cambio.escena) : [escena];
    decir(
      `Estás en el borrador «${borrador}»; tu historia principal no ha cambiado. ` +
        `Ahora reescribe ${cuales.length === 1 ? 'la escena' : 'las escenas'} ${cuales.join(', ')}. ` +
        'Para volver: Más → Versiones y borradores.',
      true,
    );
  } catch (error) {
    decir(error.message);
  }
}

// Una pregunta

const PASO_DE_PREGUNTA = { abre: 'Se plantea', avanza: 'Avanza', cierra: 'Se responde' };

function pregunta(hilo) {
  const { texto, abierta, aposta } = mirada.datos.nodos.find(({ id }) => id === 'p:' + hilo),
    pasos = estado.historia.hechos.filter(({ verbo, args }) => PASO_DE_PREGUNTA[verbo] && args[0] === hilo);
  let comoAcaba = 'Tiene respuesta en el libro.';
  if (abierta) comoAcaba = aposta ? `Queda abierta a propósito: ${aposta}` : 'Nadie la responde todavía.';
  return [
    el('h1', {}, texto),
    dato(comoAcaba),
    ...lista(
      'Su recorrido',
      pasos.map(({ escena, verbo, linea }) =>
        renglon(decirEscena(escena), PASO_DE_PREGUNTA[verbo], () => irEditor(escena, linea)),
      ),
    ),
    ...lista(
      'Caminos',
      todosLosCaminos()
        .filter((camino) => camino.hilo === hilo)
        .map((camino) => renglonDeCamino(camino, true)),
    ),
  ];
}

// Una escena

const trasfondo = ({ texto }) => [
  el('h1', {}, texto),
  dato('Pasó antes o fuera de las páginas del libro.'),
  ...lista('Lleva a', adondeLleva()),
];

function escena(nodo) {
  const { escena: id, texto, capitulo, giros, luego } = nodo,
    caminos = caminosDesde(id);
  let losSuyos = dato(mirada.caminos[id] ? 'Ninguno sale de lo anotado en esta escena.' : 'Buscando…');
  if (caminos.length) losSuyos = el('ul', {}, ...caminos.map((camino) => renglonDeCamino(camino, false)));
  return [
    el('h1', {}, texto),
    dato(`Escena ${id}` + (capitulo ? ` · ${capitulo}` : '')),
    ...listaDeTextos('Aquí pasa', giros),
    ...lista('Viene de', deDondeViene()),
    ...lista('Lleva a', adondeLleva()),
    ...lista(
      'Explica algo ya contado',
      luego.map((otra) => renglon(decirEscena(otra.escena), otra.texto, irAEscena(otra.escena))),
    ),
    el('h2', {}, 'Caminos desde aquí'),
    losSuyos,
    el(
      'div',
      { class: 'acciones' },
      el('button', { class: 'fuerte', onclick: () => irEditor(id) }, 'Abrir la escena'),
      estado.historia.manuscrito
        ? el(
            'button',
            {
              title: 'La IA de este equipo lee hasta esta escena y propone cómo seguir. Tarda uno o dos minutos.',
              onclick: () => tareaIA('futuros', { escena: id }),
            },
            'Pedir ideas a la IA',
          )
        : null,
    ),
  ];
}

const LLEGA_DE_PREGUNTA = { avanza: 'Avanza', 'se responde': 'Se responde aquí', '': 'Se plantea aquí' };

const deDondeViene = () =>
  mirada.datos.flechas
    .filter(({ a }) => a === mirada.elegida)
    .map(({ de, texto, largo }) => vecina(de, de.startsWith('p') ? LLEGA_DE_PREGUNTA[texto] : largo));

const adondeLleva = () =>
  mirada.datos.flechas
    .filter(({ de, a }) => de === mirada.elegida && a !== 'fin')
    .map(({ a, largo }) => vecina(a, a.startsWith('p') ? LLEGA_DE_PREGUNTA[''] : largo));

function vecina(id, nota) {
  const nodo = mirada.datos.nodos.find((otro) => otro.id === id),
    seElige = !id.startsWith('x');
  let nombre = nodo.texto;
  if (nodo.tipo === 'trasfondo') nombre = `Antes del libro: ${nodo.texto}`;
  else if (id.startsWith('e')) nombre = decirEscena(nodo.escena);
  return renglon(nombre, nota, () => seElige && acciones.elegir(id));
}
