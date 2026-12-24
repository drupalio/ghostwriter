/**
 * Qué clase de texto es el que está abierto, y cómo llama a sus partes: «escena» en una novela, «sección» en un ensayo.
 *
 * Los mensajes se escriben hablando de escenas y conSuNombre() les pone el suyo; lo mismo hace con los del programa
 * ghostwriter/lenguaje/generos.py. En index.html, lo que lleva la clase «de-novela» o «de-ensayo» solo sale en ese
 * género, y los demás rótulos que hablan de escenas los cambia rotular().
 */

import { estado } from './estado.js';

const NOVELA = { clave: 'novela', parte: 'escena', partes: 'escenas', argumenta: false };

const genero = () => estado.historia?.genero ?? NOVELA;

/** ¿Se apoya en documentos lo que dice? */
export const argumenta = () => genero().argumenta;

/** Un mensaje nuestro (no del autor), con el nombre que este género da a sus partes. */
export function conSuNombre(mensaje) {
  const { parte, partes } = genero();
  if (parte === NOVELA.parte) return mensaje;
  return mensaje
    .replaceAll('Fichas y reglas', 'Fuentes y plan')
    .replace(/(^|[^\p{L}])([Ee])scena(s?)(?!\p{L})/gu, (_, antes, letra, varias) => {
      const suyo = varias ? partes : parte;
      return antes + (letra === 'E' ? suyo[0].toUpperCase() + suyo.slice(1) : suyo);
    });
}

// Los rótulos de index.html

const ROTULOS = 'header, #editor, #escenas';
const ATRIBUTOS = ['title', 'aria-label', 'placeholder'];
const HABLA_DE_ESCENAS = /escena/i;

/** Los que hablan de escenas, tal como están escritos: { dice, poner(texto) }. */
const rotulos = [];

function buscarRotulos(elemento) {
  for (const atributo of ATRIBUTOS) {
    const dice = elemento.getAttribute(atributo);
    if (HABLA_DE_ESCENAS.test(dice ?? ''))
      rotulos.push({ dice, poner: (texto) => elemento.setAttribute(atributo, texto) });
  }
  for (const hijo of elemento.childNodes) {
    if (hijo.nodeType === Node.ELEMENT_NODE) buscarRotulos(hijo);
    else if (HABLA_DE_ESCENAS.test(hijo.data ?? ''))
      rotulos.push({ dice: hijo.data, poner: (texto) => (hijo.data = texto) });
  }
}

export function rotular() {
  document.body.classList.toggle('argumenta', argumenta());
  for (const { dice, poner } of rotulos) poner(conSuNombre(dice));
}

export function preparar() {
  document.querySelectorAll(ROTULOS).forEach(buscarRotulos);
}
