/**
 * Qué clase de texto es el que está abierto, y cómo llama a sus partes: «escena» en una novela, «sección» en un ensayo,
 * «poema» en un poemario, «apartado» en un manual.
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
  familia: ['novela', 'por-partes'],
  parte: 'escena',
  partes: 'escenas',
  masculino: null,
  cuenta: true,
  argumenta: false,
  defiende: false,
  versifica: false,
  por_minuto: null,
};

const genero = () => estado.historia?.genero ?? NOVELA;

/** ¿Cuenta una historia, con personajes y lugares? */
export const cuenta = () => genero().cuenta;

/** ¿Se apoya en documentos lo que dice? */
export const argumenta = () => genero().argumenta;

/** ¿Defiende una tesis? */
export const defiende = () => genero().defiende;

/** ¿Está en verso? */
export const versifica = () => genero().versifica;

/** Lo que dura, si es para decirlo ante gente o para verlo. */
export function enVozAlta(palabras) {
  const { por_minuto: porMinuto } = genero();
  if (!porMinuto || !palabras) return null;
  const minutos = Math.round(palabras / porMinuto);
  return `${minutos < 1 ? 'menos de un minuto' : minutos === 1 ? 'un minuto' : `unos ${minutos} minutos`}${cuenta() ? '' : ' en voz alta'}`;
}

/** ¿Se parte en escenas, secciones, apartados? Una carta va de una pieza. */
export const porPartes = () => genero().familia.includes('por-partes');

/** Lo que toque de una tabla con una entrada para cada género: segunGenero({ novela, relato, ensayo, poema, prosa }). «prosa»
 * es todo lo que sale de los datos del autor: una carta, un manual, una noticia. */
export const segunGenero = (tabla) => tabla[genero().familia.find((clave) => clave in tabla)];

/** Cómo se llama el botón del archivo .ghost. */
const FICHAS = {
  novela: 'Fichas y reglas',
  ensayo: 'Fuentes y plan',
  poema: 'Formas y plan',
  prosa: 'Datos y plan',
};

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
