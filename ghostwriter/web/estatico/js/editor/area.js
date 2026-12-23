/** El cuadro donde se escribe: dónde está el cursor y cómo se cambia el texto. */

import { $ } from '../base/dom.js';

export const area = () => $('ed-area');

/**
 * Cambia lo que hay entre `desde` y `hasta` por `texto` y deja el cursor detrás.
 *
 * Con execCommand, aunque esté anticuado: es la única forma de que Cmd+Z lo deshaga.
 */
export function poner(desde, hasta, texto) {
  const cuadro = area();
  cuadro.focus();
  cuadro.setSelectionRange(desde, hasta);
  if (document.execCommand(texto ? 'insertText' : 'delete', false, texto)) return;
  cuadro.setRangeText(texto, desde, hasta, 'end');
  cuadro.dispatchEvent(new Event('input'));
}

/** Como si se tecleara, donde esté el cursor. */
export const teclear = (texto) => document.execCommand('insertText', false, texto);

export const seleccionar = (desde, hasta = desde) => area().setSelectionRange(desde, hasta);

export const inicioDeLinea = (texto, posicion) => texto.lastIndexOf('\n', posicion - 1) + 1;

export const finDeLinea = (texto, posicion) => {
  const salto = texto.indexOf('\n', posicion);
  return salto < 0 ? texto.length : salto;
};

/** La posición en la que empieza una línea, contando desde 1. */
export const posicionDeLinea = (texto, linea) =>
  texto
    .split('\n')
    .slice(0, linea - 1)
    .reduce((total, anterior) => total + anterior.length + 1, 0);

/** En qué línea está el cursor, contando desde 1. */
export const lineaDelCursor = () => area().value.slice(0, area().selectionStart).split('\n').length;

/** Se desplaza, si hace falta, para que se vea el cursor. */
export function centrarCursor() {
  const cuadro = area(),
    capa = $('ed-capa'),
    altura = alturaEn(capa, cuadro.selectionStart),
    { scrollTop: arriba, clientHeight: alto } = cuadro;
  if (altura !== null && (altura < arriba + 40 || altura > arriba + alto - 80))
    cuadro.scrollTop = Math.max(0, altura - alto / 3);
  capa.scrollTop = cuadro.scrollTop;
}

/** El cuadro no dice a qué altura está una letra: se mide en la capa de color, que tiene el mismo texto. */
function alturaEn(capa, posicion) {
  const trozos = document.createTreeWalker(capa, NodeFilter.SHOW_TEXT);
  let falta = posicion,
    ultimo = null;
  while (trozos.nextNode()) {
    ultimo = trozos.currentNode;
    if (falta < ultimo.length) return alturaDeLetra(capa, ultimo, falta);
    falta -= ultimo.length;
  }
  return ultimo?.length ? alturaDeLetra(capa, ultimo, ultimo.length - 1) : null;
}

/** Se mide la letra entera: un punto vacío al final de un trozo de texto no tiene sitio en la pantalla. */
function alturaDeLetra(capa, trozo, i) {
  const letra = document.createRange();
  letra.setStart(trozo, i);
  letra.setEnd(trozo, i + 1);
  return letra.getBoundingClientRect().top - capa.getBoundingClientRect().top + capa.scrollTop;
}
