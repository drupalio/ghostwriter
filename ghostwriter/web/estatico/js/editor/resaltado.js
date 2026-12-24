/**
 * Los colores del texto. Un cuadro de texto no los admite: detrás hay una capa con las mismas letras y de color, que
 * tiene que ocupar exactamente lo mismo (por eso no hay negritas ni cursivas).
 */

import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { area } from './area.js';
import { marcasAlMargen } from './medida.js';

export const escaparTexto = (texto) =>
  texto.replace(/[&<>]/g, (letra) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[letra]);

const tramo = (clase, texto) => `<span class="${clase}">${escaparTexto(texto)}</span>`;

const LINEA_DE_ANOTACIONES = /^\s*::/;

export function pintarCapa() {
  const { cual, diagnosticos } = estado.editor,
    porLinea = {};
  for (const diagnostico of diagnosticos)
    if (diagnostico.fichero === cual && !diagnostico.de_todo) (porLinea[diagnostico.linea] ??= []).push(diagnostico);
  const lineas = estado.editor[cual].texto.split('\n'),
    alMargen = cual === 'md' ? marcasAlMargen(lineas) : () => '',
    enColor = (linea, i) => {
      const suyos = porLinea[i + 1];
      if (suyos) return conDiagnosticos(linea, suyos, cual);
      return cual === 'md' ? deManuscrito(linea) : deFichas(linea);
    };
  $('ed-capa').innerHTML = lineas.map((linea, i) => alMargen(i) + enColor(linea, i)).join('\n') + '\n ';
  $('ed-capa').scrollTop = area().scrollTop;
}

function deFichas(linea) {
  if (/^\s*#/.test(linea)) return tramo('com', linea);
  const partes = linea.match(/^(\s*)(\S+)(.*)$/);
  if (!partes) return escaparTexto(linea);
  const [, sangria, palabra, resto] = partes;
  return sangria + tramo('kw', palabra) + escaparTexto(resto);
}

function deManuscrito(linea) {
  if (LINEA_DE_ANOTACIONES.test(linea)) return tramo('an', linea);
  return linea
    .split(/(\[\[.*?\]\])/)
    .map((trozo, i) => (i % 2 ? tramo('an', trozo) : deMarkdown(trozo)))
    .join('');
}

const LINEAS_ENTERAS = [
  ['md-h', /^#{1,6}\s/],
  ['md-q', /^\s*>/],
  ['md-com', /^\s*<!--.*-->\s*$/],
];

function deMarkdown(texto) {
  const entera = LINEAS_ENTERAS.find(([, forma]) => forma.test(texto));
  if (entera) return tramo(entera[0], texto);
  const [todo = '', sangria = '', marca = '', hueco = ''] = texto.match(/^(\s*)([-*+]|\d+[.)])(\s+)/) || [];
  return (
    (todo ? sangria + tramo('md-li', marca) + hueco : '') +
    texto
      .slice(todo.length)
      .split(/(`[^`]+`|!?\[[^\]]*\]\([^)]*\)|\*\*[^*]+\*\*|~~[^~]+~~|<!--.*?-->)/)
      .map((trozo, i) => (i % 2 ? conMarcas(trozo) : escaparTexto(trozo)))
      .join('')
  );
}

function conMarcas(trozo) {
  if (trozo.startsWith('`')) return tramo('md-c', trozo);
  if (/^!?\[/.test(trozo)) return tramo('md-l', trozo);
  if (trozo.startsWith('<!--')) return tramo('md-com', trozo);
  return tramo('md-m', trozo.slice(0, 2)) + escaparTexto(trozo.slice(2, -2)) + tramo('md-m', trozo.slice(-2));
}

/** Una línea con avisos: cada letra lleva las clases de los suyos, y las seguidas que coinciden van en un tramo. */
function conDiagnosticos(linea, diagnosticos, cual) {
  const avisos = Array.from({ length: linea.length }, () => new Set()),
    anotado = cual === 'md' ? zonasAnotadas(linea) : [];
  for (const { desde, hasta, clase } of diagnosticos) {
    const inicio = Math.min(desde, linea.length),
      fin = Math.min(Math.max(hasta, inicio + 1), linea.length);
    for (let i = inicio; i < fin; i++) avisos[i].add(clase);
  }
  const clasesDe = (i) =>
    [
      ...(avisos[i].size ? ['d', ...avisos[i]] : []),
      ...(anotado.some(([desde, hasta]) => i >= desde && i < hasta) ? ['an'] : []),
    ].join(' ');
  let html = '';
  for (let inicio = 0, fin; inicio < linea.length; inicio = fin) {
    const clases = clasesDe(inicio);
    fin = inicio + 1;
    while (fin < linea.length && clasesDe(fin) === clases) fin++;
    const texto = linea.slice(inicio, fin);
    html += clases ? tramo(clases, texto) : escaparTexto(texto);
  }
  return html || tramo('d ' + diagnosticos[0].clase, ' '); // una línea vacía: que se vea algo
}

function zonasAnotadas(linea) {
  if (LINEA_DE_ANOTACIONES.test(linea)) return [[0, linea.length]];
  return [...linea.matchAll(/\[\[.*?\]\]/g)].map(({ index, 0: texto }) => [index, index + texto.length]);
}
