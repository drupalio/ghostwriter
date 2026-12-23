/** La paleta: un personaje, lugar u objeto se arrastra a una frase del texto y queda anotado ahí. */

import { $, el, icono } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { pintar, soltar } from '../base/pantalla.js';
import { enManuscrito } from './textos.js';
import { entrecomillar } from '../formularios/opciones.js';

const TIPOS_DE_FICHA = {
  persona: { palabra: 'presentes', dice: 'está en la escena' },
  lugar: { palabra: 'en', dice: 'la escena pasa ahí' },
  objeto: { palabra: 'muestra', dice: 'se ve en la escena' },
};

let pintada = null; // con qué datos, para no rehacerla con cada tecla

export function pintarPaleta() {
  if (!estado.editor || !estado.historia) return;
  const { personajes, lugares, objetos } = estado.historia,
    { cual, deWord } = estado.editor,
    esta = [cual, deWord, personajes, lugares, objetos].join('|');
  if (esta === pintada) return;
  pintada = esta;
  $('ed-paleta').replaceChildren(
    el('h2', {}, 'Arrastra al texto'),
    el('p', { class: 'dato', style: 'margin:0 0 4px' }, dondeSoltar()),
    ...grupo('Personajes', 'persona', personajes, 'Ninguno todavía: «Nueva ficha…».'),
    ...grupo('Lugares', 'lugar', lugares, 'Ninguno todavía.'),
    ...(objetos.length ? grupo('Objetos', 'objeto', objetos) : []),
  );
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
