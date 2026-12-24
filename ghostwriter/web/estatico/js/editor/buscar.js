/** Buscar y reemplazar en el texto que se ve, sin distinguir mayúsculas. */

import { $, decir, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { area, centrarCursor, poner, seleccionar } from './area.js';
import { cambiarDeTexto } from './ir.js';
import { escaparTexto } from './resaltado.js';

let encontrados = [], // la posición de cada uno
  actual = -1;

export const seEstaBuscando = () => !$('ed-buscar').hidden;

const buscado = () => $('bus-q').value;

export function abrirBuscar(paraReemplazar) {
  const { value: texto, selectionStart: desde, selectionEnd: hasta } = area(),
    elegido = texto.slice(desde, hasta);
  $('ed-buscar').hidden = false;
  $('bus-rep').hidden = !paraReemplazar;
  if (elegido && !elegido.includes('\n')) $('bus-q').value = elegido;
  $('bus-q').focus();
  $('bus-q').select();
  buscarDesdeElCursor();
}

/** La busca en el manuscrito y va a la primera que haya desde el cursor. */
export function buscarPalabra(palabra) {
  if (estado.editor.cual !== 'md') cambiarDeTexto('md');
  seleccionar(area().selectionStart);
  $('bus-q').value = palabra;
  abrirBuscar(false);
  if (encontrados.length) ensenarActual();
}

export function cerrarBuscar() {
  $('ed-buscar').hidden = true;
  $('ed-marcas').innerHTML = '';
  encontrados = [];
  actual = -1;
  area().focus();
}

/** Cuando ha cambiado el texto: se queda en el que estaba. */
export function buscarOtraVez() {
  encontrar();
  if (actual >= encontrados.length) irAlPrimeroDesde(area().selectionStart);
  pintarMarcas();
}

export function buscarDesdeElCursor() {
  encontrar();
  irAlPrimeroDesde(area().selectionStart);
  pintarMarcas();
}

function encontrar() {
  const texto = area().value.toLowerCase(),
    palabra = buscado().toLowerCase();
  encontrados = [];
  if (palabra)
    for (let i = texto.indexOf(palabra); i >= 0; i = texto.indexOf(palabra, i + palabra.length)) encontrados.push(i);
}

/** Si no hay ninguno de ahí en adelante, el primero de todos. */
function irAlPrimeroDesde(posicion) {
  const siguiente = encontrados.findIndex((encontrado) => encontrado >= posicion);
  actual = siguiente < 0 && encontrados.length ? 0 : siguiente;
}

/** Los encontrados se señalan en una capa detrás del texto. */
function pintarMarcas() {
  const texto = area().value,
    { length: largo } = buscado();
  let html = '',
    hasta = 0;
  encontrados.forEach((posicion, i) => {
    const marca = i === actual ? '<mark class="actual">' : '<mark>';
    html += escaparTexto(texto.slice(hasta, posicion));
    html += `${marca}${escaparTexto(texto.slice(posicion, posicion + largo))}</mark>`;
    hasta = posicion + largo;
  });
  $('ed-marcas').innerHTML = html + escaparTexto(texto.slice(hasta)) + '\n ';
  $('ed-marcas').scrollTop = area().scrollTop;
  $('bus-n').textContent = cuantosHay(largo);
}

function cuantosHay(largo) {
  if (!largo) return '';
  return encontrados.length ? `${actual + 1} de ${encontrados.length}` : 'Sin resultados';
}

function ensenarActual() {
  const posicion = encontrados[actual];
  seleccionar(posicion, posicion + buscado().length);
  centrarCursor();
  pintarMarcas();
}

/** `cuantos`: 1, el siguiente; -1, el anterior. Al llegar al final vuelve a empezar. */
function avanzar(cuantos) {
  const { length: total } = encontrados;
  if (!total) return;
  actual = (actual + cuantos + total) % total;
  ensenarActual();
}

// Reemplazar

function reemplazarUno() {
  if (area().readOnly || actual < 0) return;
  const posicion = encontrados[actual],
    nuevo = $('bus-r').value;
  poner(posicion, posicion + buscado().length, nuevo);
  buscarOtraVez();
  if (encontrados.length) {
    irAlPrimeroDesde(posicion + nuevo.length);
    pintarMarcas();
  }
  $('bus-r').focus();
}

function reemplazarTodo() {
  const texto = area().value,
    { length: total } = encontrados;
  if (area().readOnly || !total) return;
  let cambiado = '',
    hasta = 0;
  for (const posicion of encontrados) {
    cambiado += texto.slice(hasta, posicion) + $('bus-r').value;
    hasta = posicion + buscado().length;
  }
  poner(0, texto.length, cambiado + texto.slice(hasta));
  buscarOtraVez();
  decir(`${plural(total, 'cambio', 'cambios')}. Cmd+Z los deshace.`, true);
  $('bus-r').focus();
}

export function preparar() {
  const teclas = (alPulsarIntro) => (evento) => {
    if (!['Enter', 'Escape'].includes(evento.key)) return;
    evento.preventDefault();
    if (evento.key === 'Escape') cerrarBuscar();
    else alPulsarIntro(evento);
  };
  $('bus-q').oninput = () => {
    buscarDesdeElCursor();
    if (actual >= 0) ensenarActual();
  };
  $('bus-q').onkeydown = teclas(({ shiftKey }) => avanzar(shiftKey ? -1 : 1));
  $('bus-r').onkeydown = teclas(reemplazarUno);
  $('bus-sig').onclick = () => avanzar(1);
  $('bus-ant').onclick = () => avanzar(-1);
  $('bus-cerrar').onclick = cerrarBuscar;
  $('bus-uno').onclick = reemplazarUno;
  $('bus-todo').onclick = reemplazarTodo;
  $('ed-buscarb').onclick = () => abrirBuscar(false);
}
