/** Meter archivos en el manuscrito: con los botones, soltándolos o pegándolos. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, comoDireccion, decir, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { area, poner, seleccionar } from './area.js';
import { cambiarDeTexto } from './ir.js';

const TEXTO = { extension: /\.(md|markdown|txt)$/i, accept: '.md,.markdown,.txt,text/plain,text/markdown' };

const sinExtension = (nombre) => nombre.replace(/\.[^.]+$/, '');

const esImagen = (archivo) => archivo.type.startsWith('image/');

async function meterArchivos(archivos) {
  if (area().readOnly) return decir('Este texto sale de Word: cámbialo allí.');
  for (const archivo of archivos) {
    try {
      const texto = await comoTexto(archivo);
      if (texto === null) decir(`No sé meter «${archivo.name}»: solo texto (.md, .txt) o imágenes.`);
      else ponerAparte(texto);
    } catch (error) {
      decir(error.message);
    }
  }
  decir('Añadido en el cursor. Cmd+Z lo quita.', true);
}

/** Lo que se escribe por un archivo, o null si no es de los que se pueden meter. */
async function comoTexto(archivo) {
  if (esImagen(archivo)) return imagen(sinExtension(archivo.name), await subirImagen(archivo));
  if (TEXTO.extension.test(archivo.name) || archivo.type.startsWith('text/'))
    return (await archivo.text()).replace(/\r\n/g, '\n');
  return null;
}

const imagen = (describe, ruta) => `![${describe}](${ruta})`;

/** La copia a la carpeta «imagenes» y contesta su ruta. */
async function subirImagen(archivo) {
  const { ruta } = await api('imagen', { nombre: archivo.name || 'imagen.png', datos: await enBase64(archivo) });
  return ruta;
}

const enBase64 = async (archivo) => (await comoDireccion(archivo)).split(',')[1];

/** Lo escribe donde está el cursor, como párrafo propio: con una línea en blanco a cada lado. */
function ponerAparte(contenido) {
  const { value: texto, selectionStart: desde, selectionEnd: hasta } = area(),
    faltan = (saltos) => '\n'.repeat(Math.max(0, 2 - saltos)),
    antes = desde ? faltan(texto.slice(0, desde).match(/\n{0,2}$/)[0].length) : '',
    despues = hasta < texto.length ? faltan(texto.slice(hasta).match(/^\n{0,2}/)[0].length) : '';
  poner(desde, hasta, antes + contenido.replace(/^\n+|\n+$/g, '') + despues);
}

// Los botones

function irAlManuscrito() {
  if (estado.editor?.cual !== 'md') cambiarDeTexto('md');
}

function importarTexto() {
  irAlManuscrito();
  const selector = $('ed-fichero');
  selector.accept = TEXTO.accept;
  selector.value = '';
  selector.onchange = () => meterArchivos([...selector.files]);
  selector.click();
}

async function insertarImagen() {
  irAlManuscrito();
  if (area().readOnly) return decir('Este texto sale de Word: pon las imágenes allí.');
  const { selectionStart: desde, selectionEnd: hasta } = area(),
    archivo = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/gif,image/webp' }),
    direccion = el('input', { placeholder: 'https://…' }),
    describe = el('input', { placeholder: 'Qué se ve (para quien no pueda verla)' }),
    insertar = await preguntar(
      'Insertar imagen',
      'Insertar',
      el('label', {}, 'Desde tu equipo', archivo),
      el('label', {}, 'O desde una dirección web', direccion),
      el('label', {}, 'Descripción', describe),
    );
  if (!insertar) return;
  const [elegido] = archivo.files;
  try {
    const ruta = elegido ? await subirImagen(elegido) : direccion.value.trim();
    if (!ruta) return;
    area().focus();
    seleccionar(desde, hasta);
    ponerAparte(imagen(describe.value.trim() || sinExtension(elegido?.name || 'imagen'), ruta));
    decir('Imagen insertada. Cmd+Z la quita.', true);
  } catch (error) {
    decir(error.message);
  }
}

export function preparar() {
  $('ed-importar').onclick = importarTexto;
  $('ed-imagen').onclick = insertarImagen;
  area().addEventListener('dragover', (evento) => {
    if (evento.dataTransfer.types.includes('Files')) evento.preventDefault();
  });
  area().addEventListener('drop', (evento) => {
    const archivos = [...evento.dataTransfer.files];
    if (!archivos.length) return;
    evento.preventDefault();
    meterArchivos(archivos);
  });
  area().addEventListener('paste', (evento) => {
    const imagenes = [...(evento.clipboardData?.files || [])].filter(esImagen);
    if (!imagenes.length) return;
    evento.preventDefault();
    meterArchivos(imagenes);
  });
}
