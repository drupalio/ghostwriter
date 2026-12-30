/**
 * La vista «Fuentes» de un ensayo: a la izquierda, lo que se quiere demostrar, los documentos y las ideas; a la derecha,
 * el documento abierto, del que se copian las notas seleccionando frases (documento.js).
 */

import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { defiende } from '../base/genero.js';
import { anunciar } from '../base/sucesos.js';
import { anadirDocumentos, elegirDocumentos } from './anadir.js';
import { apuntar } from './cambios.js';
import { abrirDocumento, documentoAbierto, elegirDocumento, pintarDocumento } from './documento.js';
import { abrirIdea, ideaNueva } from './ideas.js';

export function pintarFuentes() {
  const { fuentes } = estado.historia;
  elegirDocumento();
  $('fu-mando').replaceChildren(...(defiende() ? laTesis() : []), ...losDocumentos(fuentes), ...lasIdeas());
  pintarDocumento();
}

// Lo que se quiere demostrar

function laTesis() {
  const { tesis } = estado.historia,
    texto = el('textarea', {
      id: 'fu-tesis',
      rows: 3,
      placeholder: 'En una frase, y que alguien pueda discutirla: «Reparar la red sale más barato que traer más agua».',
      onchange: () => apuntar('tesis', { texto: texto.value }),
    });
  texto.value = tesis ?? '';
  return [
    el('h2', {}, el('label', { for: 'fu-tesis' }, 'Qué quieres demostrar')),
    texto,
    tesis
      ? el(
          'button',
          { title: 'La IA busca qué te pueden discutir', onclick: () => anunciar('poner a prueba') },
          'Ponlo a prueba',
        )
      : el('p', { class: 'fu-nota' }, 'Si lo dejas en blanco, la IA te propone una.'),
  ];
}

// Los documentos

const losDocumentos = (fuentes) => [
  el('h2', {}, 'Tus documentos'),
  fuentes.length
    ? el('ul', { class: 'fu-lista' }, ...fuentes.map(unDocumento))
    : el(
        'p',
        { class: 'fu-nota' },
        'Lo que diga el texto tiene que salir de aquí. Arrastra tus archivos a esta pantalla o elígelos.',
      ),
  el('button', { class: fuentes.length ? '' : 'fuerte', onclick: elegirDocumentos }, 'Añadir documentos…'),
  el('p', { class: 'fu-nota' }, 'Word, PDF o texto. Se copian junto a tu texto y no salen de este equipo.'),
];

function unDocumento({ nombre, archivo, referencia, palabras, problema }) {
  const notas = estado.historia.notas.filter(({ fuente }) => fuente === nombre).length,
    tiene = `${plural(palabras, 'palabra', 'palabras')} · ${notas ? plural(notas, 'nota', 'notas') : 'sin notas'}`;
  return el(
    'li',
    {},
    el(
      'button',
      {
        class: 'fu-documento',
        'aria-pressed': documentoAbierto() === nombre,
        title: archivo,
        onclick: () => {
          abrirDocumento(nombre);
          pintarFuentes();
        },
      },
      el('b', {}, referencia),
      el('small', { class: problema ? 'mal' : '' }, problema ? 'No se puede leer' : tiene),
    ),
  );
}

// Las ideas

function lasIdeas() {
  const { ideas, notas } = estado.historia;
  return [
    el('h2', {}, 'Ideas que lo sostienen'),
    ideas.length
      ? el('ul', { class: 'fu-lista' }, ...ideas.map(unaIdea))
      : el(
          'p',
          { class: 'fu-nota' },
          'Cada una se apoya en tus notas. Puedes escribirlas tú o dejar que la IA las proponga.',
        ),
    el('button', { onclick: ideaNueva, disabled: !notas.length && !ideas.length }, 'Nueva idea…'),
  ];
}

const unaIdea = (idea) =>
  el(
    'li',
    {},
    el(
      'button',
      { class: 'fu-idea', title: 'Cambiarla o quitarla', onclick: () => abrirIdea(idea) },
      idea.texto,
      el('small', { class: idea.notas.length || idea.propia ? '' : 'mal' }, enQueSeApoya(idea)),
    ),
  );

function enQueSeApoya({ notas, propia }) {
  if (propia) return 'La dices tú';
  return notas.length ? `Se apoya en ${plural(notas.length, 'nota', 'notas')}` : 'Le falta una nota';
}

// Soltar archivos encima

const traeArchivos = ({ dataTransfer }) => [...(dataTransfer?.types ?? [])].includes('Files');

export function preparar() {
  const vista = $('fuentes');
  vista.ondragover = (evento) => {
    if (!traeArchivos(evento)) return;
    evento.preventDefault();
    vista.classList.add('soltar');
  };
  vista.ondragleave = (evento) => {
    if (!vista.contains(evento.relatedTarget)) vista.classList.remove('soltar');
  };
  vista.ondrop = (evento) => {
    vista.classList.remove('soltar');
    if (!traeArchivos(evento)) return;
    evento.preventDefault();
    anadirDocumentos(evento.dataTransfer.files);
  };
}
