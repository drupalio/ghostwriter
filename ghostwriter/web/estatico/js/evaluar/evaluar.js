/**
 * La vista «Evaluar»: cuentas una idea y tres motores dicen si cabe en la novela, qué falla y qué suele venir.
 *
 * Aquí, la idea y las evaluaciones guardadas. El resultado se pinta en informe.js. Nada cambia la novela hasta que se
 * lleva la idea a una escena.
 */

import { api } from '../base/api.js';
import { $, decir, el } from '../base/dom.js';
import { editorSucio, estado } from '../base/estado.js';
import { pintar, soltar } from '../base/pantalla.js';
import { escuchar } from '../base/sucesos.js';
import { guardarEditor } from '../editor/guardar.js';
import { RESULTADO, pintarInforme } from './informe.js';
import { pintarPosibles } from './posibles.js';
import { escenaDe } from '../historia/datos.js';
import { seguir } from '../historia/tareas.js';
import { llevar } from '../reglas/llevar.js';

const vacia = () => ({ texto: '', escena: null, versionDe: null });

/** Lo que se está mirando. Se empieza de cero al abrir otra historia. */
let mesa = {};

const alEmpezar = (archivo) => ({
  archivo,
  idea: vacia(),
  guardadas: null, // lo que contesta /api/evaluaciones
  informe: null, // la evaluación abierta
  posibles: null, // lo que podría venir después de una escena
  enMarcha: null, // la sesión que se está evaluando
});

export function pintarEvaluar() {
  if (mesa.archivo !== estado.historia.archivo) {
    mesa = alEmpezar(estado.historia.archivo);
    cargar();
  }
  $('ev-idea').replaceChildren(...laIdea(), ...lasGuardadas());
  $('ev-informe').replaceChildren(...loQueSeVe());
}

function loQueSeVe() {
  if (mesa.enMarcha) return [el('p', { class: 'ev-vacio' }, 'Evaluando… Puedes seguir escribiendo mientras tanto.')];
  if (mesa.posibles)
    return pintarPosibles(mesa.posibles, {
      evaluar: evaluarPosible,
      pedirFrases: () => api('arranques?' + deEstaHistoria({ escena: mesa.posibles.escena })),
      escena: escenaDe(mesa.posibles.escena),
    });
  if (mesa.informe) return pintarInforme(mesa.informe, { confirmar, cambiarIdea, aceptar, descartar });
  return [
    el(
      'div',
      { class: 'ev-vacio' },
      el('p', {}, 'Cuenta a la izquierda algo que se te haya ocurrido y mira si cabe en tu novela.'),
      el('p', {}, 'Aquí saldrá qué choca con lo que ya has escrito, qué falta por decidir y qué otros caminos hay.'),
      el('p', {}, 'No se cambia nada: tú decides si llevas la idea a una escena.'),
    ),
  ];
}

// La idea

function laIdea() {
  const { escenas } = estado.historia,
    { idea } = mesa,
    ultima = escenas.at(-1)?.id;
  if (!escenas.length) return [el('p', {}, 'Escribe antes alguna escena: una idea se evalúa contra lo que ya hay.')];
  const texto = el('textarea', {
      id: 'ev-texto',
      rows: 5,
      placeholder: `Por ejemplo: ${ejemplo()}`,
      oninput: (evento) => (idea.texto = evento.target.value),
      onkeydown: (evento) => {
        if (evento.key === 'Enter' && (evento.metaKey || evento.ctrlKey)) evaluarIdea();
      },
    }),
    donde = el(
      'select',
      { onchange: (evento) => (idea.escena = evento.target.value) },
      ...escenas.map(({ id, titulo }) => el('option', { value: id }, `${id}. ${titulo}`)),
    );
  texto.value = idea.texto;
  donde.value = idea.escena ?? ultima;
  const ocupado = !!mesa.enMarcha;
  return [
    el('h2', {}, idea.versionDe ? 'Otra versión de la idea' : '¿Y si…?'),
    el('label', {}, 'Cuenta la idea, o pega un trozo ya escrito', texto),
    el('label', {}, 'Pasaría después de', donde),
    el(
      'div',
      { class: 'acciones' },
      el('button', { class: 'fuerte', disabled: ocupado, onclick: evaluarIdea }, 'Evaluar la idea'),
      el(
        'button',
        {
          disabled: ocupado,
          title: 'Los pasos que suelen venir en este punto y que caben',
          onclick: () => verPosibles(donde.value),
        },
        '¿Qué podría venir?',
      ),
    ),
    el(
      'p',
      { class: 'ev-escrito' },
      'O evalúa lo que ya está escrito: ',
      el(
        'button',
        { class: 'ev-enlace', disabled: ocupado, onclick: () => evaluar({ escena: donde.value }) },
        'esa escena',
      ),
      ' · ',
      el('button', { class: 'ev-enlace', disabled: ocupado, onclick: () => evaluar({}) }, 'la obra entera'),
    ),
    ...conQueSeCuenta(),
  ];
}

function ejemplo() {
  const [alguien = 'Clara', otro] = estado.historia.personajes,
    sitio = estado.historia.lugares[0];
  return `${alguien} vuelve${sitio ? ` a ${sitio}` : ''} y ${otro ? `${otro} le cuenta la verdad` : 'descubre la verdad'}.`;
}

/** Si falta algún motor, se dice: el resultado no vale lo mismo. */
function conQueSeCuenta() {
  if (!mesa.guardadas) return [];
  const { lean, ia } = mesa.guardadas,
    faltan = [
      !ia && 'La IA de este equipo no está abierta (Ollama): la idea se lee por los nombres, y se entiende menos.',
      !lean && 'No hay validador de Lean para este equipo: las contradicciones las busca solo el núcleo.',
    ].filter(Boolean);
  return faltan.map((falta) => el('p', { class: 'ev-falta' }, falta));
}

// Las evaluaciones guardadas

function lasGuardadas() {
  const guardadas = mesa.guardadas?.evaluaciones ?? [];
  if (!guardadas.length) return [];
  return [el('h2', {}, 'Lo que ya has evaluado'), el('ul', { class: 'ev-lista' }, ...guardadas.map(unaGuardada))];
}

function unaGuardada({ sesion, texto, clase, escena, estado: resultado, decision }) {
  const nombre = texto || (clase === 'story' ? 'La obra entera' : `La escena ${escena}`),
    aMedias = resultado === 'running',
    [dice, color] = aMedias ? ['A medias', 'ojo'] : RESULTADO[resultado],
    abierta = mesa.informe?.session === sesion;
  return el(
    'li',
    { class: abierta ? 'activa' : '' },
    el(
      'button',
      { class: 'ev-abrir', title: nombre, onclick: () => (aMedias ? evaluar({ sesion }) : abrirEvaluacion(sesion)) },
      el('span', { class: 'ev-que' }, nombre),
      el('small', { class: color }, dice + (aMedias ? ': pulsa para acabarla' : '') + (DECIDIDO[decision] ?? '')),
    ),
    el(
      'button',
      { class: 'ev-quitar', 'aria-label': `Borrar: ${nombre}`, title: 'Borrar', onclick: () => borrar(sesion) },
      '×',
    ),
  );
}

const DECIDIDO = { accepted: ' · en la novela', discarded: ' · descartada' };

// Hacer

async function pedir(hacer) {
  try {
    await hacer();
  } catch (error) {
    decir(error.message);
  }
  if (estado.vista === 'evaluar') pintarEvaluar();
}

const cargar = () => pedir(async () => (mesa.guardadas = await api('evaluaciones?' + deEstaHistoria())));

const deEstaHistoria = (mas = {}) => new URLSearchParams({ archivo: mesa.archivo, ...mas });

function evaluarIdea() {
  const { texto, escena, versionDe } = mesa.idea;
  if (!texto.trim()) return $('ev-texto').focus();
  evaluar({ texto, escena: escena ?? estado.historia.escenas.at(-1).id, version_de: versionDe });
}

function evaluar(peticion) {
  return pedir(async () => {
    if (editorSucio()) await guardarEditor(); // se evalúa contra lo guardado: lo escrito cuenta
    const tarea = await api('evaluar', { archivo: mesa.archivo, ...peticion });
    Object.assign(mesa, { enMarcha: tarea.evaluacion, informe: null, posibles: null });
    seguir();
  });
}

/** La tarea ha acabado, bien o mal. */
async function alAcabar() {
  const { enMarcha } = mesa;
  if (!enMarcha) return;
  mesa.enMarcha = null;
  await cargar();
  if (mesa.guardadas?.evaluaciones.find(({ sesion }) => sesion === enMarcha)?.estado !== 'running')
    await abrirEvaluacion(enMarcha);
}

function abrirEvaluacion(sesion) {
  return pedir(async () => {
    mesa.informe = await api('evaluacion?' + deEstaHistoria({ sesion }));
    mesa.posibles = null;
    aLaVista();
  });
}

/** El resultado, desde el principio. En una pantalla estrecha está debajo de la idea. */
function aLaVista() {
  $('ev-informe').scrollTop = 0;
  if (matchMedia('(max-width: 900px)').matches) $('ev-informe').scrollIntoView();
}

function verPosibles(escena) {
  return pedir(async () => {
    mesa.posibles = { escena, ...(await api('posibles?' + deEstaHistoria({ escena }))) };
    aLaVista();
  });
}

const borrar = (sesion) =>
  pedir(async () => {
    mesa.guardadas = await api('borrar_evaluacion', { archivo: mesa.archivo, sesion });
    if (mesa.informe?.session === sesion) mesa.informe = null;
  });

// Lo que se decide con el informe delante

/** El escritor ha dicho qué hechos son de verdad: se evalúa otra vez, ya sin dudas de lectura. */
function confirmar(hechos) {
  const { session, proposal } = mesa.informe;
  evaluar({ texto: proposal.text, escena: proposal.scene, hechos, version_de: session });
}

function cambiarIdea() {
  const { session, proposal } = mesa.informe;
  mesa.idea = { texto: proposal.text, escena: proposal.scene, versionDe: session };
  pintarEvaluar();
  $('ev-texto').focus();
}

async function aceptar() {
  const { session, proposal, hechos } = mesa.informe,
    antes = estado.historia,
    corto = proposal.text.length > 70 ? proposal.text.slice(0, 70).replace(/\s\S*$/, '…') : proposal.text;
  const texto = proposal.kind === 'text' ? proposal.text : `[${proposal.text}]`; // una idea es un apunte; lo escrito, no
  await llevar({ que: corto.replace(/[.\s]+$/, ''), hechos, texto }, antes.orden.indexOf(proposal.scene));
  if (estado.historia !== antes) await decidir(session, 'accepted');
}

const descartar = () => decidir(mesa.informe.session, 'discarded');

const decidir = (sesion, decision) =>
  pedir(async () => {
    mesa.guardadas = await api('decidir', { archivo: mesa.archivo, sesion, decision });
    if (mesa.informe) mesa.informe.decision = decision;
  });

function evaluarPosible({ text, notation }) {
  const { escena, base } = mesa.posibles;
  mesa.idea = { texto: text, escena, versionDe: null };
  evaluar({ texto: text, escena, hechos: [...base, notation], ia: false }); // no hay prosa que leer
}

/** El botón de la cinta: qué podría venir después de la escena en la que se está escribiendo. */
async function continuar() {
  const { escena } = estado;
  if (!(await soltar())) return;
  estado.vista = 'evaluar';
  pintar();
  if (!escena) return;
  mesa.idea.escena = escena;
  verPosibles(escena);
}

export function preparar() {
  escuchar('evaluado', alAcabar);
  $('ed-continuar').onclick = continuar;
}
