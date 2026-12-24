/** Del manuscrito a HTML, para la vista previa y para exportar: el texto como lo ve el lector. */

/** El texto sin [[hechos]], sin líneas «::» y sin notas. */
export const sinAnotaciones = (texto) =>
  texto
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/^[ \t]*::.*$/gm, '')
    .replace(/\n[ \t]*(?=\n)/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/\[\[.*?\]\]/g, '');

/** Cada línea, en la suya: en un poema, un salto de línea es un verso nuevo. */
export const conSaltos = (texto) => texto.replace(/(\S)[ \t]*$/gm, '$1' + SALTO);

export const escaparHtml = (texto) =>
  texto.replace(/[&<>"]/g, (letra) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[letra]);

const SALTO = '  '; // dos espacios al final de una línea

// Los bloques: cada uno mira las líneas a partir de la `i` y, si empieza ahí, devuelve [su HTML, la línea siguiente]

const TITULO = /^(#{1,6})\s+(.*)$/;
const VINETA = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const SEPARADOR = /^\s*([-*_])(\s*\1){2,}\s*$/;
const RAYAS_DE_TABLA = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
const NO_ES_PARRAFO = /^(#{1,6}\s|```|\s*>|\s*([-*+]|\d+[.)])\s+)/;

const BLOQUES = [codigo, titulo, separador, cita, lista, tabla, parrafo];

/** «[^3]: lo que dice»: una nota al pie. */
const NOTA_AL_PIE = /^\[\^(\d+)\]:[ \t]+(.*)$/gm;
const LLAMADA = /<sup class="llamada">(\d+)<\/sup>/g;

export function aHtml(markdown) {
  const notas = [],
    texto = markdown.replace(NOTA_AL_PIE, (_, numero, dice) => {
      notas.push({ numero, dice });
      return '';
    }),
    html = enBloques(sinAnotaciones(texto));
  if (!notas.length) return html;
  const conEnlaces = html.replace(LLAMADA, '<sup class="llamada" id="llamada-$1"><a href="#nota-$1">$1</a></sup>'),
    alPie = notas.map(
      ({ numero, dice }) =>
        `<li id="nota-${numero}" value="${numero}">${enLinea(dice)} <a href="#llamada-${numero}">↩</a></li>`,
    );
  return `${conEnlaces}\n<section class="notas"><h2>Notas</h2><ol>${alPie.join('')}</ol></section>`;
}

function enBloques(texto) {
  const lineas = texto.split('\n'),
    html = [];
  let i = 0;
  while (i < lineas.length) {
    if (!lineas[i].trim()) {
      i++;
      continue;
    }
    for (const bloque of BLOQUES) {
      const hecho = bloque(lineas, i);
      if (!hecho) continue;
      html.push(hecho[0]);
      i = hecho[1];
      break;
    }
  }
  return html.join('\n');
}

/** Hasta qué línea se cumple `sigue`, a partir de la `i`. */
function mientras(lineas, i, sigue) {
  let fin = i;
  while (fin < lineas.length && sigue(lineas[fin])) fin++;
  return fin;
}

function codigo(lineas, i) {
  if (!lineas[i].startsWith('```')) return null;
  const fin = mientras(lineas, i + 1, (linea) => !linea.startsWith('```'));
  return [`<pre><code>${escaparHtml(lineas.slice(i + 1, fin).join('\n'))}</code></pre>`, fin + 1];
}

function titulo(lineas, i) {
  const partes = lineas[i].match(TITULO);
  if (!partes) return null;
  const etiqueta = 'h' + partes[1].length;
  return [`<${etiqueta}>${enLinea(partes[2].replace(/\s+#+$/, ''))}</${etiqueta}>`, i + 1];
}

function separador(lineas, i) {
  return SEPARADOR.test(lineas[i]) ? ['<hr>', i + 1] : null;
}

function cita(lineas, i) {
  const fin = mientras(lineas, i, (linea) => /^\s*>/.test(linea));
  if (fin === i) return null;
  const dentro = lineas.slice(i, fin).map((linea) => linea.replace(/^\s*>\s?/, ''));
  return [`<blockquote>${enBloques(dentro.join('\n'))}</blockquote>`, fin];
}

function parrafo(lineas, i) {
  const fin = mientras(lineas, i + 1, (linea) => linea.trim() && !NO_ES_PARRAFO.test(linea) && !SEPARADOR.test(linea));
  const suyas = lineas.slice(i, fin),
    enVerso = suyas.slice(0, -1).some((linea) => linea.endsWith(SALTO)),
    texto = suyas.map((linea) => enLinea(linea.trim()));
  if (enVerso) return [`<p class="versos">${texto.join('<br>\n')}</p>`, fin];
  return [`<p>${enLinea(suyas.map((linea) => linea.trim()).join(' '))}</p>`, fin];
}

/** Una lista, con sus listas de dentro: lo que está más a la derecha es de la viñeta de antes. */
function lista(lineas, i) {
  if (!VINETA.test(lineas[i])) return null;
  const abiertas = []; // { sangria, tipo }, de fuera adentro
  let html = '',
    fin = i;
  const cerrar = () => {
    html += `</li></${abiertas.pop().tipo}>`;
  };
  for (; fin < lineas.length; fin++) {
    const linea = lineas[fin],
      partes = linea.match(VINETA);
    if (!partes) {
      const sigue = linea.trim() && /^\s{2,}/.test(linea);
      if (!sigue) break;
      html += ' ' + enLinea(linea.trim());
      continue;
    }
    const [, blancos, marca, texto] = partes,
      sangria = blancos.replace(/\t/g, '    ').length;
    while (abiertas.length && sangria < abiertas.at(-1).sangria) cerrar();
    if (abiertas.length && sangria === abiertas.at(-1).sangria) html += '</li>';
    else {
      const tipo = /\d/.test(marca) ? 'ol' : 'ul';
      abiertas.push({ sangria, tipo });
      html += `<${tipo}>`;
    }
    html += '<li>' + deLista(texto);
  }
  while (abiertas.length) cerrar();
  return [html, fin];
}

/** «[ ] algo» y «[x] algo» son tareas. */
function deLista(texto) {
  const tarea = texto.match(/^\[( |x|X)\]\s+(.*)$/);
  if (!tarea) return enLinea(texto);
  return `<input type="checkbox" disabled${tarea[1] === ' ' ? '' : ' checked'}> ${enLinea(tarea[2])}`;
}

function tabla(lineas, i) {
  const rayas = lineas[i + 1];
  if (!/^\s*\|/.test(lineas[i]) || !RAYAS_DE_TABLA.test(rayas ?? '')) return null;
  const alineacion = celdas(rayas).map((raya) => {
      if (!raya.endsWith(':')) return 'left';
      return raya.startsWith(':') ? 'center' : 'right';
    }),
    fin = mientras(lineas, i + 2, (linea) => /^\s*\|/.test(linea));
  const fila = (linea, etiqueta) => {
    const suyas = celdas(linea).map(
      (celda, columna) =>
        `<${etiqueta} style="text-align:${alineacion[columna] || 'left'}">${enLinea(celda)}</${etiqueta}>`,
    );
    return `<tr>${suyas.join('')}</tr>`;
  };
  const cuerpo = lineas.slice(i + 2, fin).map((linea) => fila(linea, 'td'));
  return [`<table><thead>${fila(lineas[i], 'th')}</thead><tbody>${cuerpo.join('')}</tbody></table>`, fin];
}

const celdas = (linea) =>
  linea
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((celda) => celda.trim());

// Dentro de una línea

/** Los enlaces, solo a la web, al correo o a algo de la carpeta: nada de «javascript:». */
function direccionSegura(escapada) {
  const direccion = escapada.replace(/&amp;/g, '&').trim(),
    conEsquema = /^[a-z]+:/i.test(direccion);
  return !conEsquema || /^(https?|mailto):/i.test(direccion) ? direccion : '#';
}

function enLinea(texto) {
  const codigos = []; // se apartan para que no se toque lo que llevan dentro
  return escaparHtml(texto)
    .replace(/`([^`]+)`/g, (_, dentro) => `\u0000${codigos.push(dentro) - 1}\u0000`)
    .replace(
      /!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)/g,
      (_, describe, direccion) => `<img alt="${describe}" src="${direccionSegura(direccion)}">`,
    )
    .replace(
      /\[([^\]]+)\]\(([^)\s]+)\)/g,
      (_, dice, direccion) =>
        `<a href="${direccionSegura(direccion)}" target="_blank" rel="noopener noreferrer">${dice}</a>`,
    )
    .replace(/(\*\*\*|___)(.+?)\1/g, '<strong><em>$2</em></strong>')
    .replace(/(\*\*|__)(.+?)\1/g, '<strong>$2</strong>')
    .replace(/(^|[^\w*])\*(?!\s)(.+?)\*(?!\w)/g, '$1<em>$2</em>')
    .replace(/(^|[^\w])_(?!\s)(.+?)_(?!\w)/g, '$1<em>$2</em>')
    .replace(/~~(.+?)~~/g, '<del>$1</del>')
    .replace(/\[\^(\d+)\]/g, '<sup class="llamada">$1</sup>')
    .replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${codigos[i]}</code>`);
}
