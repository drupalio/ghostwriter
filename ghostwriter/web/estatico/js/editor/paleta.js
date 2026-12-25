/**
 * La paleta: un personaje, lugar u objeto se arrastra a una frase del texto y queda anotado ahí. En un ensayo, lo que se
 * arrastra son las notas copiadas de los documentos, y la frase queda citándolas. En un poema se elige su forma, y en
 * una carta o un manual están los datos que ha dado el autor.
 */

import { $, el, icono } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { segunGenero } from '../base/genero.js';
import { pintar, soltar } from '../base/pantalla.js';
import { citar } from './citar.js';
import { laForma } from './forma.js';
import { enManuscrito } from './textos.js';
import { entrecomillar } from '../formularios/opciones.js';
import { susDatos, tusDatos } from '../historia/tus_datos.js';

const TIPOS_DE_FICHA = {
  persona: { palabra: 'presentes', dice: 'está en la escena' },
  lugar: { palabra: 'en', dice: 'la escena pasa ahí' },
  objeto: { palabra: 'muestra', dice: 'se ve en la escena' },
};

/** Cada una dice con qué datos se pinta y qué partes tiene: { datos, partes() }. */
const PALETAS = { novela: lasFichas, ensayo: lasNotas, poema: laForma, prosa: losDatos };

let pintada = null; // con qué datos, para no rehacerla con cada tecla

export function pintarPaleta() {
  if (!estado.editor || !estado.historia) return;
  const { datos, partes } = segunGenero(PALETAS)(),
    esta = JSON.stringify([estado.historia.archivo, estado.editor.cual, ...datos]);
  if (esta === pintada) return;
  pintada = esta;
  $('ed-paleta').replaceChildren(...partes().filter(Boolean));
}

function lasFichas() {
  const { personajes, lugares, objetos } = estado.historia;
  return {
    datos: [estado.editor.deWord, personajes, lugares, objetos],
    partes: () => [
      el('h2', {}, 'Arrastra al texto'),
      el('p', { class: 'dato', style: 'margin:0 0 4px' }, dondeSoltar()),
      ...grupo('Personajes', 'persona', personajes, 'Ninguno todavía: «Nueva ficha…».'),
      ...grupo('Lugares', 'lugar', lugares, 'Ninguno todavía.'),
      ...(objetos.length ? grupo('Objetos', 'objeto', objetos) : []),
    ],
  };
}

function dondeSoltar() {
  if (enManuscrito()) return 'Suelta una ficha sobre una frase y queda anotado en esa escena.';
  if (estado.editor.deWord) return 'Este texto sale de Word: suéltalas en «Fichas y reglas», dentro de una escena.';
  return 'Suéltalas dentro de una escena.';
}

const grupo = (titulo, tipo, nombres, siNoHay) => [
  el('h3', {}, titulo),
  nombres.length
    ? el('div', { class: 'fichas' }, ...nombres.map((nombre) => ficha(tipo, nombre)))
    : el('p', { class: 'dato', style: 'margin:0' }, siNoHay),
];

function ficha(tipo, nombre) {
  const { palabra, dice } = TIPOS_DE_FICHA[tipo],
    esPersona = tipo === 'persona',
    verla = () => verPersonaje(nombre);
  return el(
    'span',
    {
      class: 'ficha ' + tipo,
      draggable: 'true',
      role: 'button',
      tabindex: 0,
      title: `Arrástralo a una frase: ${nombre} ${dice}.` + (esPersona ? ' Pulsa para ver su ficha.' : ''),
      ondragstart: ({ dataTransfer }) => {
        const hecho = `${palabra} ${entrecomillar(nombre)}`;
        dataTransfer.setData('text/plain', enManuscrito() ? `[[${hecho}]]` : `  ${hecho}\n`);
        dataTransfer.effectAllowed = 'copy';
        document.body.classList.add('arrastrando');
      },
      ondragend: () => document.body.classList.remove('arrastrando'),
      ...(esPersona ? { onclick: verla, onkeydown: conIntro(verla) } : {}),
    },
    icono(tipo),
    nombre,
  );
}

// Las notas de un ensayo

function lasNotas() {
  const { notas, fuentes } = estado.historia;
  return {
    datos: [notas, fuentes],
    partes: () => [
      el('h2', {}, 'Tus notas'),
      el('p', { class: 'dato', style: 'margin:0 0 4px' }, notas.length ? COMO_SE_CITA : SIN_NOTAS),
      ...fuentes.flatMap(({ nombre, referencia }) => {
        const suyas = notas.filter(({ fuente }) => fuente === nombre);
        return suyas.length ? [el('h3', {}, referencia), ...suyas.map(unaNota)] : [];
      }),
    ],
  };
}

const COMO_SE_CITA = 'Pon el cursor en una frase y pulsa la nota que la respalda, o arrástrala hasta ella.';
const SIN_NOTAS = 'Todavía no hay ninguna: abre un documento en «Fuentes» y selecciona una frase.';

const unaNota = ({ nombre, texto, citada }) =>
  el(
    'button',
    {
      class: 'nota-de-fuente' + (citada ? ' citada' : ''),
      draggable: 'true',
      title: texto + (citada ? '\n(ya la citas)' : ''),
      onclick: () => citar(nombre),
      ondragstart: ({ dataTransfer }) => {
        dataTransfer.setData('text/plain', `[[cita ${nombre}]]`);
        dataTransfer.effectAllowed = 'copy';
        document.body.classList.add('arrastrando');
      },
      ondragend: () => document.body.classList.remove('arrastrando'),
    },
    texto,
  );

// Los datos de una carta o un manual

function losDatos() {
  return { datos: [susDatos()], partes: () => tusDatos() };
}

const conIntro =
  (hacer) =>
  ({ key }) => {
    if (key === 'Enter') hacer();
  };

async function verPersonaje(nombre) {
  if (!(await soltar())) return;
  estado.personaje = nombre;
  estado.vista = 'gente';
  pintar();
}
