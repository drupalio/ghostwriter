/** Sacar el texto en Word o en EPUB desde el menú. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { segunGenero } from '../base/genero.js';

const nombreDeArchivo = () => estado.historia.titulo.replace(/[\\/:*?"<>|]/g, '-');

async function pedirArchivo(ruta) {
  const respuesta = await fetch(ruta);
  if (respuesta.ok) return respuesta;
  decir((await respuesta.json()).error);
  return null;
}

/** Se baja a la carpeta de Descargas. */
export function descargar(nombre, tipo, contenido) {
  const direccion = URL.createObjectURL(new Blob([contenido], { type: tipo }));
  el('a', { href: direccion, download: nombre }).click();
  setTimeout(() => URL.revokeObjectURL(direccion), 2000);
}

export async function exportarWord() {
  if (!estado.historia || !libre()) return;
  $('menu').open = false;
  const respuesta = await pedirArchivo('/api/word?archivo=' + encodeURIComponent(estado.historia.archivo));
  if (!respuesta) return;
  const contenido = await respuesta.blob();
  descargar(nombreDeArchivo() + '.docx', contenido.type, contenido);
  decir('Word listo: está en tus Descargas.', true);
}

/** El nombre del autor sale en la portada y en la ficha del libro; se recuerda para la próxima vez. */
export async function exportarEpub() {
  if (!estado.historia || !libre()) return;
  $('menu').open = false;
  const { titulo, archivo } = estado.historia;
  const autor = el('input', {
    value: localStorage.getItem('gw-autor') || '',
    placeholder: 'Tu nombre, como saldrá en la portada',
    'aria-label': 'Autor',
  });
  const exportar = await preguntar(
    'Exportar a EPUB',
    'Exportar',
    el('p', { class: 'dato' }, `«${titulo}», con portada, índice y ${segunGenero(QUE_LLEVA)}`),
    el('label', {}, 'Autor ', autor),
  );
  if (!exportar) return;
  const nombre = autor.value.trim();
  localStorage.setItem('gw-autor', nombre);
  const respuesta = await pedirArchivo(
    `/api/epub?archivo=${encodeURIComponent(archivo)}&autor=${encodeURIComponent(nombre)}`,
  );
  if (!respuesta) return;
  const fuera = +respuesta.headers.get('X-Imagenes-Fuera') || 0;
  descargar(nombreDeArchivo() + '.epub', 'application/epub+zip', await respuesta.blob());
  decir(fuera ? avisoDeImagenes(fuera) : 'EPUB listo: está en tus Descargas.', true);
}

const QUE_LLEVA = {
  novela: 'un capítulo por archivo. Sin anotaciones ni notas.',
  relato: 'el texto seguido. Sin anotaciones ni notas.',
  ensayo: 'bibliografía. Cada cita enlaza con su nota.',
  poema: 'un poema detrás de otro. Cada verso, en su línea.',
  guion:
    'cada escena con su encabezado. Para quien lo rueda o lo ensaya, mejor el Word: sale con la forma de un guion.',
  contrato: 'las cláusulas numeradas y el sitio para las firmas. Para firmarlo, mejor el Word.',
  prosa: 'el texto seguido. Los huecos entre corchetes salen tal cual.',
};

const avisoDeImagenes = (cuantas) =>
  `EPUB listo. ${cuantas === 1 ? 'Una imagen se ha quedado fuera' : cuantas + ' imágenes se han quedado fuera'}: son de internet, ya no están en la carpeta «imagenes» o no son PNG, JPEG, GIF ni WebP (las fotos HEIC del iPhone, por ejemplo). En su lugar va su texto.`;

async function abrirEnWord() {
  try {
    await api('abrir_word', { archivo: estado.historia.archivo });
  } catch (error) {
    decir(error.message);
  }
}

export function preparar() {
  $('word').onclick = exportarWord;
  $('epub').onclick = exportarEpub;
  $('abrirword').onclick = abrirEnWord;
}
