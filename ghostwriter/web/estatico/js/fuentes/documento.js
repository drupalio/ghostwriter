/** El documento abierto: cómo se cita, lo que dice y las notas que se han copiado de él. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { apuntar } from './cambios.js';

/** Qué documento se ve, de qué ensayo, y lo que ha contestado /api/fuente. */
let abierto = { archivo: null, fuente: null, leido: null };

export const documentoAbierto = () => abierto.fuente;

export function abrirDocumento(fuente) {
  if (abierto.fuente !== fuente) $('fu-hoja').scrollTop = 0;
  abierto = { archivo: estado.historia.archivo, fuente, leido: null };
}

/** El que estaba abierto o, al llegar, el primero. */
export function elegirDocumento() {
  const { archivo, fuentes } = estado.historia,
    sigue = abierto.archivo === archivo && fuentes.some(({ nombre }) => nombre === abierto.fuente);
  if (!sigue) abrirDocumento(fuentes[0]?.nombre ?? null);
}

export async function pintarDocumento() {
  const este = abierto,
    fuente = estado.historia.fuentes.find(({ nombre }) => nombre === este.fuente);
  $('fu-copiar').hidden = true;
  if (!fuente) return $('fu-hoja').replaceChildren(...comoFunciona());
  const pinta = (...contenido) => $('fu-hoja').replaceChildren(laCabecera(fuente), ...contenido);
  if (este.leido) pinta(...lasPaginas(este.leido));
  try {
    const leido = await api('fuente?' + new URLSearchParams({ archivo: este.archivo, fuente: este.fuente }));
    if (este !== abierto || estado.vista !== 'fuentes') return; // ya se está mirando otra cosa
    este.leido = leido;
    pinta(...lasPaginas(leido));
  } catch (error) {
    if (este === abierto) pinta(el('p', { class: 'fu-mal' }, error.message));
  }
}

const comoFunciona = () => [
  el('h1', {}, 'Todo lo que digas, con su fuente'),
  el(
    'ol',
    { class: 'es-pasos' },
    el('li', {}, el('b', {}, 'Añades tus documentos. '), 'Informes, artículos, actas, apuntes: lo que quieras citar.'),
    el(
      'li',
      {},
      el('b', {}, 'Eliges qué te sirve. '),
      'Abres un documento y seleccionas una frase: queda como nota. Si no eliges ninguna, las busca la IA.',
    ),
    el(
      'li',
      {},
      el('b', {}, 'Escribes, tú o la IA. '),
      'Ghostwriter comprueba que cada cita esté tal cual en su documento y que cada dato lleve la suya.',
    ),
  ),
];

const laCabecera = ({ nombre, archivo, referencia }) => {
  const como = el('input', {
    value: referencia,
    title: 'Así sale en las notas al pie y en la bibliografía',
    onchange: () => apuntar('fuente_como', { fuente: nombre, referencia: como.value }),
  });
  return el(
    'div',
    { class: 'fu-cabecera' },
    el('label', {}, 'Cómo se cita', como),
    el('button', { title: archivo, onclick: () => quitar(nombre, referencia) }, 'Quitar…'),
  );
};

async function quitar(fuente, referencia) {
  const si = await preguntar(
    '¿Quitar este documento?',
    'Quitar',
    el('p', {}, `«${referencia}» y las notas copiadas de él dejan de estar en el ensayo.`),
    el('p', { class: 'dato' }, 'El archivo se queda en la carpeta «fuentes».'),
  );
  if (si) apuntar('fuente_quitar', { fuente });
}

const lasPaginas = ({ paginas, con_paginas: conPaginas }) => [
  el('p', { class: 'fu-nota' }, 'Selecciona una frase para copiarla como nota. Pulsa una ya copiada para quitarla.'),
  ...paginas.map((trozos, i) =>
    el(
      'section',
      { class: 'fu-pagina' },
      conPaginas ? el('small', {}, `Página ${i + 1}`) : null,
      el('div', {}, ...trozos.map(unTrozo)),
    ),
  ),
];

const unTrozo = ({ texto, nota }) =>
  nota ? el('mark', { title: 'Una de tus notas', onclick: () => verNota(nota) }, texto) : texto;

async function verNota(nombre) {
  const { texto, citada } = estado.historia.notas.find((nota) => nota.nombre === nombre),
    quitarla = await preguntar(
      'Una de tus notas',
      'Quitarla',
      el('blockquote', {}, texto),
      el('p', { class: 'dato' }, citada ? 'Ya la citas en el texto.' : 'Todavía no la citas en el texto.'),
    );
  if (quitarla) apuntar('fuente_quitar', { nota: nombre });
}

// Copiar lo seleccionado

/** Lo seleccionado, si está dentro del documento. */
function loSeleccionado() {
  const seleccion = getSelection(),
    dentro = (nodo) => nodo && $('fu-hoja').contains(nodo) && !!nodo.parentElement.closest('.fu-pagina');
  if (seleccion.isCollapsed || !dentro(seleccion.anchorNode) || !dentro(seleccion.focusNode)) return null;
  const texto = seleccion.toString().trim();
  return texto ? { texto, sitio: seleccion.getRangeAt(0).getBoundingClientRect() } : null;
}

const MARGEN = 8;

/** El botón de copiar sale debajo de lo que se acaba de seleccionar. */
function ofrecerCopiar() {
  if (estado.vista !== 'fuentes') return;
  const boton = $('fu-copiar'),
    elegido = loSeleccionado();
  boton.hidden = !elegido;
  if (!elegido) return;
  const { bottom, left } = elegido.sitio,
    { offsetWidth: ancho, offsetHeight: alto } = boton;
  boton.style.top = Math.min(bottom + MARGEN, innerHeight - alto - MARGEN) + 'px';
  boton.style.left = Math.max(MARGEN, Math.min(left, innerWidth - ancho - MARGEN)) + 'px';
}

async function copiar() {
  const elegido = loSeleccionado();
  if (!elegido) return;
  if (await apuntar('nota_nueva', { fuente: abierto.fuente, texto: elegido.texto })) getSelection().empty();
}

export function preparar() {
  document.addEventListener('selectionchange', ofrecerCopiar);
  $('fu-hoja').addEventListener('scroll', () => ($('fu-copiar').hidden = true));
  $('fu-copiar').onmousedown = (evento) => evento.preventDefault(); // que no se pierda la selección
  $('fu-copiar').onclick = copiar;
}
