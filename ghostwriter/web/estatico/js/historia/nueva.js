/**
 * El diálogo «Nuevo texto»: qué se va a escribir y con qué se empieza. Una novela puede seguir un Word de la carpeta o
 * copiar un texto; un ensayo empieza por sus documentos.
 */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { ADMITE, anadirDocumentos } from '../fuentes/anadir.js';
import { abrir, archivos } from './abrir.js';

export function preparar() {
  $('nueva').onclick = nuevoTexto;
}

/** «mis-cuentos/El_faro.docx» → «El faro» */
const tituloDe = (fichero) =>
  fichero
    .split('/')
    .pop()
    .replace(/\.[^.]+$/, '')
    .replace(/[-_]+/g, ' ');

const ENSAYO = 'ensayo';

/** Las tarjetas para elegir qué se escribe. */
function elegirGenero(generos, alElegir) {
  const opciones = generos.map(({ clave, nombre, para }, i) => {
    const boton = el('input', { type: 'radio', name: 'genero', value: clave, checked: i === 0, onchange: alElegir });
    return { boton, tarjeta: el('label', {}, boton, el('b', {}, nombre), el('small', {}, para)) };
  });
  return {
    campo: el(
      'fieldset',
      { class: 'generos' },
      el('legend', {}, 'Qué vas a escribir'),
      ...opciones.map((o) => o.tarjeta),
    ),
    elegido: () => opciones.find(({ boton }) => boton.checked).boton.value,
  };
}

async function nuevoTexto() {
  if (!libre()) return;
  const { words, generos } = await archivos(),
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
  const conIA = el('input', { type: 'checkbox' }),
    documentos = el('input', { type: 'file', multiple: true, accept: ADMITE }),
    nota = (...dicho) => el('p', { class: 'dato', style: 'margin:0' }, ...dicho),
    deNovela = el(
      'div',
      {},
      el('label', {}, 'Seguir un Word (recomendado si escribes en Word)', word),
      nota(
        'Guarda tu .docx en la carpeta de tus historias y elígelo aquí. Sigues escribiendo en Word: cada vez que vuelvas a Ghostwriter, lee los cambios y cada hecho sigue a su escena.',
      ),
    ),
    deEnsayo = el(
      'div',
      {},
      el('label', {}, 'Tus documentos (puedes añadir más después)', documentos),
      nota('Word, PDF o texto. Es lo único que se puede citar. Se copian junto a tu ensayo y no salen de este equipo.'),
    ),
    genero = elegirGenero(generos, () => ajustar()),
    ajustar = () => {
      const esEnsayo = genero.elegido() === ENSAYO;
      deNovela.hidden = esEnsayo;
      deEnsayo.hidden = !esEnsayo;
    };
  ajustar();
  const crear = await preguntar(
    'Nuevo texto',
    'Crear',
    genero.campo,
    el('label', {}, 'Título', titulo),
    deNovela,
    deEnsayo,
    el('label', {}, 'Empezar con un texto que ya tienes (opcional)', texto),
    nota('Un .txt o .md. Se copia y se divide por capítulos; los muy largos, en varias partes.'),
    el('label', { class: 'casilla' }, conIA, ' Escribirlo con la IA: cuento la idea y apruebo cada parte'),
  );
  if (!crear) return;
  const esEnsayo = genero.elegido() === ENSAYO,
    sigueUnWord = !esEnsayo && word.value;
  try {
    const { archivo } = await api('crear', {
      titulo: titulo.value,
      genero: genero.elegido(),
      word: sigueUnWord || undefined,
      texto: !sigueUnWord && texto.files[0] ? await texto.files[0].text() : '',
    });
    await archivos();
    estado.vista = conIA.checked ? 'escritor' : esEnsayo ? 'fuentes' : 'editor';
    await abrir(archivo);
    if (esEnsayo && documentos.files.length) await anadirDocumentos(documentos.files);
  } catch (error) {
    decir(error.message);
  }
}
