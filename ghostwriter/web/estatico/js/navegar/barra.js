/** Las partes fijas del Grafo: la barra de arriba con el buscador, el lienzo y el panel. Se crean una sola vez. */

import { api } from '../base/api.js';
import { $, decir, el, elSvg } from '../base/dom.js';
import { estado, navegacion } from '../base/estado.js';
import { exportarGrafo } from './filtros.js';
import { irAlPunto, repintar, volver } from './ir.js';
import { acercar, acercarConLaRueda, encajar, recolocar } from './lienzo.js';
import { abrirPreguntas } from './preguntas.js';

const FORMATOS = [
  { formato: 'mermaid', nombre: 'Mermaid', para: 'para Markdown, GitHub u Obsidian' },
  { formato: 'dot', nombre: 'DOT', para: 'para Graphviz' },
  { formato: 'graphml', nombre: 'GraphML', para: 'para yEd, Gephi o Cytoscape' },
  { formato: 'jsonld', nombre: 'JSON-LD', para: 'datos enlazados' },
  { formato: 'texto', nombre: 'Texto', para: 'lo que dice el panel' },
];

export function montarGrafo() {
  if ($('navegar').firstChild) return;
  $('navegar').append(barra(), lienzo(), el('div', { id: 'nv-panel', class: 'nv-panel' }));
  $('nv-svg').addEventListener('wheel', acercarConLaRueda, { passive: false });
  document.addEventListener('click', (evento) => {
    if (!evento.target.closest('.nv-buscar')) $('nv-res').hidden = true;
  });
}

const barra = () =>
  el(
    'div',
    { class: 'nv-barra' },
    el('button', { id: 'nv-atras', title: 'Volver a lo anterior', onclick: volver }, '←'),
    el('span', { id: 'nv-migas', class: 'nv-migas' }),
    el('span', { class: 'hueco' }),
    buscador(),
    el(
      'label',
      { class: 'nv-per', title: 'Lo que puede pasar en ese periodo. Lo que no se puede fechar se queda.' },
      'Del ',
      fecha('desde', '1990'),
      ' al ',
      fecha('hasta', '2025-12'),
    ),
    el(
      'button',
      {
        id: 'nv-preg',
        title: 'Pregunta con tus palabras y contesta la IA de este equipo, mirando este grafo',
        onclick: abrirPreguntas,
      },
      'Preguntar…',
    ),
    el(
      'button',
      {
        id: 'nv-cambio',
        title:
          'Lo que cambió desde la última versión guardada: qué hechos, qué escenas releer y qué contradicciones aparecen',
        onclick: () => {
          navegacion.version = '';
          irAlPunto('revisar');
        },
      },
      'Qué cambió',
    ),
    el(
      'details',
      { class: 'menu nv-menu', id: 'nv-capas' },
      el('summary', { id: 'nv-capas-t' }, 'Capas'),
      el('div', { class: 'lista', id: 'nv-capas-l' }),
    ),
    el(
      'details',
      { class: 'menu nv-menu' },
      el('summary', {}, 'Exportar'),
      el('div', { class: 'lista' }, ...FORMATOS.map(botonDeFormato)),
    ),
  );

const botonDeFormato = ({ formato, nombre, para }) =>
  el(
    'button',
    {
      onclick: (evento) => {
        evento.target.closest('details').open = false;
        exportarGrafo(formato);
      },
    },
    nombre,
    el('small', {}, ' · ' + para),
  );

/** `extremo`: desde o hasta. */
const fecha = (extremo, placeholder) =>
  el('input', {
    id: 'nv-' + extremo,
    placeholder,
    size: 9,
    title: 'AAAA, AAAA-MM o AAAA-MM-DD',
    onchange: (evento) => {
      navegacion[extremo] = evento.target.value.trim();
      repintar();
    },
  });

const lienzo = () =>
  el(
    'div',
    { class: 'nv-lienzo' },
    elSvg('svg', { id: 'nv-svg', role: 'img', 'aria-label': 'Grafo de la historia' }),
    el(
      'div',
      { class: 'nv-zoom' },
      el('button', { title: 'Acercar', onclick: () => acercar(0.8) }, '+'),
      el('button', { title: 'Alejar', onclick: () => acercar(1.25) }, '−'),
      el('button', { title: 'Encajar', onclick: encajar }, '⤢'),
      el('button', { title: 'Volver a colocar los puntos', onclick: recolocar }, '↻'),
    ),
    el('div', { id: 'nv-leyenda', class: 'nv-leyenda' }),
    el('p', { id: 'nv-vacio', class: 'nv-vacio', hidden: true }, 'Nada que dibujar con estos filtros.'),
  );

// El buscador

const ESPERA = 180; // milisegundos sin escribir antes de buscar
let espera = null;

const buscador = () =>
  el(
    'span',
    { class: 'nv-buscar' },
    el('input', {
      id: 'nv-q',
      type: 'search',
      placeholder: 'Buscar personaje, lugar, secreto…  ( / )',
      autocomplete: 'off',
      'aria-label': 'Buscar en el grafo',
      oninput: () => {
        clearTimeout(espera);
        espera = setTimeout(buscar, ESPERA);
      },
      onkeydown: teclaDelBuscador,
    }),
    el('div', { id: 'nv-res', class: 'nv-res', hidden: true }),
  );

function teclaDelBuscador(evento) {
  const primero = () => $('nv-res').querySelector('button');
  if (evento.key === 'Escape') {
    $('nv-res').hidden = true;
    evento.target.blur();
  } else if (evento.key === 'Enter') {
    primero()?.click();
  } else if (evento.key === 'ArrowDown') {
    primero()?.focus();
    evento.preventDefault();
  }
}

async function buscar() {
  const buscado = $('nv-q').value.trim(),
    resultados = $('nv-res');
  if (!buscado) {
    resultados.hidden = true;
    return;
  }
  const { archivo, saga } = estado.historia;
  let encontrados;
  try {
    encontrados = await api(
      'grafo_buscar?' + new URLSearchParams({ archivo, q: buscado, mundo: saga ? navegacion.mundo : '' }),
    );
  } catch (error) {
    return decir(error.message);
  }
  const boton = ({ id, tipo, nombre }) =>
    el(
      'button',
      {
        onclick: () => {
          resultados.hidden = true;
          $('nv-q').value = '';
          irAlPunto(id);
        },
      },
      el('small', {}, tipo),
      nombre,
    );
  resultados.replaceChildren(
    ...(encontrados.length
      ? encontrados.map(boton)
      : [el('p', { class: 'dato', style: 'margin:6px' }, 'Nada con ese nombre.')]),
  );
  resultados.hidden = false;
}
