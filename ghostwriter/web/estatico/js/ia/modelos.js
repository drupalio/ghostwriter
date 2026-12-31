/** «La IA de este equipo»: si está Ollama, y descargar los modelos que faltan. Se abre también al pedir algo a la IA que falta. */

import { api } from '../base/api.js';
import { $, el } from '../base/dom.js';
import { escuchar } from '../base/sucesos.js';

const OLLAMA = 'https://ollama.com/download';
const CADA_CUANTO = 1500;

const enGigas = (bytes) => (bytes / 1e9).toLocaleString('es', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

let aviso = '';

async function abrir() {
  $('menu').open = false;
  if ($('dia').open) return;
  aviso = '';
  $('dia-c').replaceChildren(el('h1', {}, 'La IA de este equipo'));
  $('dia').showModal();
  mirar();
}

/** Mientras la ventana esté abierta, se mira cómo va: así se entera sola de que Ollama ya está, o de que ha acabado. */
async function mirar() {
  if (!$('dia').open) return;
  try {
    pintar(await api('modelos'));
  } catch (error) {
    aviso = error.message;
  }
  setTimeout(mirar, CADA_CUANTO);
}

async function hacer(accion, datos = {}) {
  aviso = '';
  try {
    await api(accion, datos);
  } catch (error) {
    aviso = error.message;
  }
  pintar(await api('modelos'));
}

function pintar({ ollama, memoria, modelos, descarga }) {
  const listo = ollama === 'listo',
    enfocado = document.activeElement?.dataset?.que;
  const contenido = [
    el('h1', {}, 'La IA de este equipo'),
    el('p', {}, 'Lee, revisa y escribe contigo sin que tu texto salga de aquí. Sin ella, todo lo demás funciona igual.'),
    el('h2', {}, '1. El programa que la hace funcionar'),
    deOllama(ollama),
    el('h2', {}, '2. Los modelos'),
    listo ? null : el('p', { class: 'ia-nota' }, 'Se descargan cuando Ollama esté abierto.'),
    el('ul', { class: 'ver-lista' }, ...modelos.map((modelo) => fila(modelo, descarga, listo, memoria))),
    el('p', { class: 'ia-nota', role: 'status' }, aviso || descarga?.error || ''),
  ];
  $('dia-c').replaceChildren(...contenido.filter(Boolean));
  if (enfocado) $('dia-c').querySelector(`[data-que="${enfocado}"]`)?.focus();
}

function deOllama(como) {
  if (como === 'listo') return el('p', {}, '✓ Ollama está abierto.');
  if (como === 'cerrado')
    return el(
      'p',
      { class: 'ver-fila' },
      el('span', { class: 't' }, 'Ollama está instalado, pero cerrado.'),
      el('button', { class: 'fuerte', 'data-que': 'abrir', onclick: () => hacer('abrir_ollama') }, 'Abrir Ollama'),
    );
  return el(
    'p',
    {},
    'Falta Ollama, que es gratis. Instálalo desde ',
    el('a', { href: OLLAMA, target: '_blank', rel: 'noopener noreferrer', 'data-que': 'instalar' }, 'su página'),
    ' y ábrelo: esta ventana se dará cuenta sola.',
  );
}

function fila(es, descarga, listo, memoria) {
  const bajando = descarga?.modelo === es.modelo && !descarga.error;
  return el(
    'li',
    {},
    el(
      'div',
      { class: 't' },
      el('b', {}, es.nombre),
      ' ',
      el('small', {}, es.para),
      es.cabe || es.esta
        ? null
        : el('small', { class: 'ia-justo' }, ` Pide ${es.pide} GB de memoria y este equipo tiene ${memoria}: irá a tirones.`),
      bajando ? avance(descarga) : null,
    ),
    boton(es, bajando, !listo || !!(descarga && !descarga.error)),
  );
}

function avance({ bajado, total }) {
  return el(
    'div',
    { class: 'ia-avance' },
    el('progress', { value: bajado, max: total, 'aria-label': 'Descargado' }),
    el('small', {}, `${enGigas(bajado)} de ${enGigas(total)} GB`),
  );
}

function boton({ modelo, nombre, ocupa, esta }, bajando, noSePuede) {
  if (esta) return el('span', {}, '✓ Descargado');
  if (bajando) return el('button', { 'data-que': 'parar', onclick: () => hacer('parar_descarga') }, 'Parar');
  return el(
    'button',
    {
      disabled: noSePuede,
      'data-que': nombre,
      'aria-label': `Descargar ${nombre}`,
      onclick: () => hacer('descargar_modelo', { modelo }),
    },
    `Descargar (${enGigas(ocupa * 1e9)} GB)`,
  );
}

export function preparar() {
  $('m-ia').onclick = abrir;
  escuchar('falta la ia', abrir);
}
