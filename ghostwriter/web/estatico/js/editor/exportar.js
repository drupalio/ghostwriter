/**
 * «Exportar como»: el manuscrito en otros formatos, sin anotaciones ni notas para ti (data-como en index.html). Lo que
 * lleva un ensayo (notas al pie, bibliografía) y un poemario (el título de cada poema) lo pone el programa.
 */

import { api } from '../base/api.js';
import { comoDireccion, decir, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { cuenta } from '../base/genero.js';
import { aHtml, escaparHtml, sinAnotaciones } from './markdown.js';
import { descargar, exportarEpub, exportarWord } from '../historia/exportar.js';

const FORMATOS = {
  pdf: imprimir,
  word: exportarWord,
  epub: exportarEpub,
  md: async () => descargar(nombre() + '.md', 'text/markdown', sinAnotaciones(await loQueSePublica())),
  html: async () => descargar(nombre() + '.html', 'text/html', await pagina('')),
  estilo: async () => descargar(nombre() + '.html', 'text/html', await pagina(ESTILO)),
};

/** El texto como está ahora en el editor, guardado o no. */
async function loQueSePublica() {
  const { texto: md } = estado.editor.md;
  return cuenta() ? md : (await api('publicable', { archivo: estado.historia.archivo, md })).texto;
}

const nombre = () => (estado.editor.md.nombre || estado.historia.archivo).replace(/\.[^.]+$/, '');

/** La página maquetada como un libro. */
const ESTILO = `<style>
body { max-width: 680px; margin: 48px auto; padding: 0 24px; font: 18px/1.75 'Iowan Old Style', Georgia, serif; color: #1b2829 }
h1, h2, h3 { font-family: system-ui, sans-serif; line-height: 1.25 }
h2 { margin-top: 2.2em }
img { max-width: 100% }
blockquote { margin: 0 0 1em; padding-left: 16px; border-left: 3px solid #d3dcdc; color: #566668 }
code { font: 15px ui-monospace, Menlo, monospace; background: #eef2f2; padding: 1px 4px; border-radius: 4px }
pre code { display: block; padding: 10px; overflow: auto }
table { border-collapse: collapse }
td, th { border: 1px solid #d3dcdc; padding: 4px 8px }
hr { border: 0; text-align: center; margin: 2em 0 }
hr::after { content: '* * *'; color: #566668 }
.versos { margin: 0 0 1.4em; break-inside: avoid }
.notas { margin-top: 3em; border-top: 1px solid #d3dcdc; font-size: 15px }
.llamada a, .notas a { color: inherit; text-decoration: none }
@media print { body { margin: 0 auto } }
</style>`;

async function pagina(estilo) {
  const titulo = escaparHtml(estado.historia.titulo || nombre()),
    cuerpo = await conImagenesDentro(aHtml(await loQueSePublica()));
  return `<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${titulo}</title>${estilo}</head><body>
${cuerpo}
</body></html>`;
}

/** Las imágenes de la carpeta van dentro de la página, para que se vean en cualquier sitio. */
async function conImagenesDentro(html) {
  const rutas = new Set([...html.matchAll(/src="(\/?imagenes\/[^"]+)"/g)].map(([, ruta]) => ruta));
  let completo = html;
  for (const ruta of rutas) {
    try {
      const respuesta = await fetch('/' + ruta.replace(/^\//, '')),
        contenido = await comoDireccion(await respuesta.blob());
      completo = completo.replaceAll(`src="${ruta}"`, () => `src="${contenido}"`);
    } catch {
      // se queda con su ruta: se verá si la página está junto a la carpeta
    }
  }
  return completo;
}

/** En PDF lo guarda el propio navegador, desde la ventana de imprimir. */
async function imprimir() {
  const marco = el('iframe', { style: 'position:fixed;width:0;height:0;border:0;right:0;bottom:0' }),
    contenido = await pagina(ESTILO);
  document.body.append(marco);
  marco.srcdoc = contenido;
  marco.onload = () => {
    marco.contentWindow.focus();
    marco.contentWindow.print();
    setTimeout(() => marco.remove(), 60000);
  };
  decir('En la ventana de imprimir, elige «Guardar como PDF».', true);
}

export function preparar() {
  for (const boton of document.querySelectorAll('#ed-formato [data-como]'))
    boton.onclick = async () => {
      if (!estado.editor?.md) return decir('No hay texto que exportar.');
      try {
        await FORMATOS[boton.dataset.como]();
      } catch (error) {
        decir(error.message);
      }
    };
}
