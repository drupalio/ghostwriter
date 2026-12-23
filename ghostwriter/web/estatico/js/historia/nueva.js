/** El diálogo «Nueva historia»: en blanco, siguiendo un Word de la carpeta o copiando un texto. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { abrir, archivos } from './abrir.js';

export function preparar() {
  $('nueva').onclick = nuevaHistoria;
}

/** «mis-cuentos/El_faro.docx» → «El faro» */
const tituloDe = (fichero) =>
  fichero
    .split('/')
    .pop()
    .replace(/\.[^.]+$/, '')
    .replace(/[-_]+/g, ' ');

async function nuevaHistoria() {
  if (!libre()) return;
  const { words } = await archivos(),
    titulo = el('input', { required: true }),
    texto = el('input', { type: 'file', accept: '.txt,.md,text/plain' }),
    word = el(
      'select',
      {},
      el('option', { value: '' }, words.length ? 'Ninguno' : 'No hay ningún Word en la carpeta'),
      ...words.map((fichero) => el('option', { value: fichero }, fichero)),
    );
  const proponerTitulo = (fichero) => {
    if (!titulo.value && fichero) titulo.value = tituloDe(fichero);
  };
  texto.onchange = () => proponerTitulo(texto.files[0]?.name);
  word.onchange = () => proponerTitulo(word.value);
  const nota = (...dicho) => el('p', { class: 'dato', style: 'margin:0' }, ...dicho),
    crear = await preguntar(
      'Nueva historia',
      'Crear',
      el('label', {}, 'Título', titulo),
      el('label', {}, 'Seguir un Word (recomendado si escribes en Word)', word),
      nota(
        'Guarda tu .docx en la carpeta de tus historias y elígelo aquí. Sigues escribiendo en Word: cada vez que vuelvas a Ghostwriter, lee los cambios y cada hecho sigue a su escena.',
      ),
      el('label', {}, 'O copiar un texto (opcional)', texto),
      nota('Un .txt o .md. Se copia y se divide por capítulos; los muy largos, en varias partes.'),
    );
  if (!crear) return;
  try {
    const { archivo } = await api('crear', {
      titulo: titulo.value,
      word: word.value || undefined,
      texto: !word.value && texto.files[0] ? await texto.files[0].text() : '',
    });
    await archivos();
    estado.vista = 'editor';
    await abrir(archivo);
  } catch (error) {
    decir(error.message);
  }
}
