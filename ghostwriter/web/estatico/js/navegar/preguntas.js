/** El panel «Preguntar»: contesta la IA de este equipo, mirando el grafo. Se queda abierto mientras se ven los enlaces. */

import { api } from '../base/api.js';
import { $, decir, el } from '../base/dom.js';
import { editorSucio, estado, navegacion } from '../base/estado.js';
import { pintar, soltar } from '../base/pantalla.js';
import { guardarEditor } from '../editor/guardar.js';
import { irAlPunto } from './ir.js';

const charlas = {}; // { archivo: [{ pregunta, respuesta, trozos, dudas } o { pregunta, error } o { pregunta, parada }] }
let enMarcha = null; // { archivo, pregunta, pasos, id }

const laCharla = () => (charlas[estado.historia.archivo] ??= []);

export function abrirPreguntas() {
  $('menu').open = false;
  if (!estado.historia) return decir('Abre antes una historia.');
  $('preg').hidden = false;
  pintarPreguntas();
  $('preg-q').focus();
}

const cerrarPreguntas = () => {
  $('preg').hidden = true;
};

/** Abre un punto en el Grafo desde cualquier vista. */
export async function irAlGrafo(punto) {
  if (estado.vista === 'navegar' && navegacion.archivo === estado.historia.archivo) return irAlPunto(punto);
  if (!(await soltar())) return;
  navegacion.abrir = punto;
  navegacion.archivo = null;
  estado.vista = 'navegar';
  pintar();
}

// Pintar

export function pintarPreguntas() {
  if ($('preg').hidden || !estado.historia) return;
  const charla = laCharla(),
    esDeAqui = enMarcha?.archivo === estado.historia.archivo,
    registro = $('preg-log');
  $('preg').classList.toggle('izq', estado.vista === 'navegar'); // a la derecha taparía la ficha que abren los enlaces
  $('preg-t').textContent = `Preguntar sobre «${estado.historia.titulo}»`;
  registro.replaceChildren(
    ...(charla.length || esDeAqui ? [] : ejemplos()),
    ...charla.flatMap(unaPregunta),
    ...(esDeAqui ? laQueEstaEnMarcha() : []),
  );
  registro.scrollTop = registro.scrollHeight;
  $('preg-ok').textContent = enMarcha ? 'Parar' : 'Preguntar';
  $('preg-q').disabled = !!enMarcha;
}

const parrafo = (clase, texto) => el('p', { class: clase }, texto);

function ejemplos() {
  const { saga, personajes, escenas } = estado.historia,
    enMedio = escenas[Math.floor(escenas.length / 2)];
  const preguntas = saga
    ? ['¿Qué no encaja entre los libros?', '¿Qué queda sin resolver al final?']
    : [
        personajes.length && `¿Qué le pasa a ${personajes[0]} a lo largo de la historia?`,
        enMedio && `¿Qué habría que releer si cambio la escena ${enMedio.id}?`,
        '¿Hay alguna contradicción o algo pendiente?',
      ].filter(Boolean);
  return [
    parrafo('paso', 'Por ejemplo:'),
    ...preguntas.map((pregunta) =>
      el('button', { type: 'button', class: 'ej', onclick: () => preguntarIA(pregunta) }, pregunta),
    ),
  ];
}

function unaPregunta({ pregunta, error, parada, trozos, dudas }) {
  const contesta = () => {
    if (error) return [parrafo('mal', error)];
    if (parada) return [parrafo('paso', 'Parada.')];
    return trozos.map((linea) => el('p', {}, ...linea.map(trozo)));
  };
  return [
    parrafo('q', pregunta),
    ...contesta(),
    ...(dudas?.length
      ? [
          parrafo(
            'ojo',
            `Ojo: nombra cosas que no están en tu historia (${dudas.join(', ')}). No te fíes de esa parte.`,
          ),
        ]
      : []),
  ];
}

/** Texto suelto, o el nombre de algo de la historia, que lleva a su punto del grafo. */
const trozo = (parte) =>
  typeof parte === 'string'
    ? parte
    : el(
        'button',
        { type: 'button', class: 'nv-ir', title: 'Verlo en el grafo', onclick: () => irAlGrafo(parte.ir) },
        parte.t,
      );

const laQueEstaEnMarcha = () => [
  parrafo('q', enMarcha.pregunta),
  ...enMarcha.pasos.map((paso) => parrafo('paso', paso + '…')),
  parrafo('paso', enMarcha.pasos.length ? 'Pensando la respuesta…' : 'Pensando qué mirar…'),
];

// Preguntar

const CADA_CUANTO = 700; // milisegundos entre una consulta y la siguiente

async function preguntarIA(texto) {
  const pregunta = texto.trim();
  if (!pregunta || enMarcha) return;
  const { archivo, saga } = estado.historia,
    charla = laCharla(),
    esta = { archivo, pregunta, pasos: [], id: null };
  enMarcha = esta;
  $('preg-q').value = '';
  pintarPreguntas();
  let resultado;
  try {
    if (editorSucio()) await guardarEditor(); // contesta sobre lo guardado: lo escrito cuenta
    const { id } = await api('preguntar', {
      archivo,
      pregunta,
      mundo: saga ? navegacion.mundo : '',
      pensar: $('preg-pensar').checked,
      antes: charla
        .filter((anterior) => anterior.respuesta)
        .map((anterior) => ({ pregunta: anterior.pregunta, respuesta: anterior.respuesta })),
    });
    esta.id = id;
    resultado = await esperarRespuesta(esta);
  } catch (error) {
    resultado = { error: error.message };
  }
  enMarcha = null;
  charla.push({ pregunta, ...resultado });
  pintarPreguntas();
  if (!$('preg').hidden) $('preg-q').focus();
}

async function esperarRespuesta(esta) {
  for (;;) {
    await new Promise((seguir) => setTimeout(seguir, CADA_CUANTO));
    const { id, estado: comoVa, pasos, respuesta, trozos, dudas, error } = await api('respuesta');
    if (id !== esta.id) return { error: 'La pregunta se ha perdido: vuelve a hacerla.' };
    if (comoVa === 'listo') return { respuesta, trozos, dudas };
    if (comoVa === 'error') return { error };
    if (comoVa === 'parada') return { parada: true };
    if (pasos.length !== esta.pasos.length) {
      esta.pasos = pasos;
      pintarPreguntas();
    }
  }
}

export function preparar() {
  $('m-preguntar').onclick = abrirPreguntas;
  $('preg-x').onclick = cerrarPreguntas;
  $('preg-f').onsubmit = (evento) => {
    evento.preventDefault();
    if (!enMarcha) preguntarIA($('preg-q').value);
    else if (enMarcha.id) api('parar_pregunta', { id: enMarcha.id }).catch(() => {});
  };
  $('preg-q').onkeydown = (evento) => {
    if (evento.key === 'Enter' && !evento.shiftKey) {
      evento.preventDefault();
      $('preg-f').requestSubmit();
    } else if (evento.key === 'Escape') cerrarPreguntas();
  };
}
