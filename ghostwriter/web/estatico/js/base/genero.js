/**
 * Qué clase de texto es el que está abierto, y cómo llama a sus partes: «escena» en una novela, «sección» en un ensayo,
 * «poema» en un poemario.
 *
 * Los mensajes se escriben hablando de escenas y conSuNombre() les pone el suyo; lo mismo hace con los del programa
 * ghostwriter/lenguaje/generos.py. En index.html, lo que lleva data-solo="novela ensayo" solo sale en esos géneros, y
 * los demás rótulos que hablan de escenas los cambia rotular().
 *
 * Un género nuevo no obliga a tocar nada de aquí: se busca por su `familia`, que va de lo más particular a lo más
 * general («fabula», «relato», «literario»…, y «novela» en todo lo que tiene personajes).
 */

import { estado } from './estado.js';

const NOVELA = {
  clave: 'novela',
  familia: ['novela'],
  parte: 'escena',
  partes: 'escenas',
  masculino: null,
  cuenta: true,
  argumenta: false,
  versifica: false,
};

const genero = () => estado.historia?.genero ?? NOVELA;

/** ¿Cuenta una historia, con personajes y lugares? */
export const cuenta = () => genero().cuenta;

/** ¿Se apoya en documentos lo que dice? */
export const argumenta = () => genero().argumenta;

/** ¿Está en verso? */
export const versifica = () => genero().versifica;

/** Lo que toque de una tabla con una entrada para cada género: segunGenero({ novela, relato, ensayo, poema }). */
export const segunGenero = (tabla) => tabla[genero().familia.find((clave) => clave in tabla)];

/** Cómo se llama el botón del archivo .ghost. */
const FICHAS = { novela: 'Fichas y reglas', ensayo: 'Fuentes y plan', poema: 'Formas y plan' };

/** Un mensaje nuestro (no del autor), con el nombre que este género da a sus partes. */
export function conSuNombre(mensaje) {
  const { parte, partes, masculino } = genero();
  if (parte === NOVELA.parte) return mensaje;
  const trozos = mensaje.replaceAll(FICHAS.novela, segunGenero(FICHAS)).split(/(\p{L}+)/u); // los impares son palabras
  for (let i = 1; i < trozos.length; i += 2) {
    if (!/^escenas?$/i.test(trozos[i])) continue;
    trozos[i] = comoEste(trozos[i], trozos[i].endsWith('s') ? partes : parte);
    if (masculino) concordar(trozos, i, masculino);
  }
  return trozos.join('');
}

const comoEste = (modelo, palabra) =>
  modelo[0] === modelo[0].toUpperCase() ? palabra[0].toUpperCase() + palabra.slice(1) : palabra;

/** «la escena nueva» → «el poema nuevo», y «de la escena» → «del poema». Solo lo que va pegado a la palabra `i`. */
function concordar(trozos, i, masculino) {
  const cambia = (j, hueco) => {
    const suyo = trozos[hueco] === ' ' && masculino[trozos[j].toLowerCase()];
    if (suyo) trozos[j] = comoEste(trozos[j], suyo);
    return !!suyo;
  };
  let primera = i;
  while (cambia(primera - 2, primera - 1)) primera -= 2;
  for (let j = i + 2; cambia(j, j - 1); j += 2);
  const contrae = /^el$/i.test(trozos[primera]) && trozos[primera - 1] === ' ' && /^(de|a)$/i.test(trozos[primera - 2]);
  if (contrae) trozos.splice(primera - 1, 2, '', 'l');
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
  const { familia } = genero();
  for (const parte of document.querySelectorAll('[data-solo]'))
    parte.classList.toggle('de-otro-genero', !parte.dataset.solo.split(' ').some((clave) => familia.includes(clave)));
  for (const { dice, poner } of rotulos) poner(conSuNombre(dice));
}

export function preparar() {
  document.querySelectorAll(ROTULOS).forEach(buscarRotulos);
  rotular();
}
