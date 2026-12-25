/**
 * El diálogo «Nuevo texto»: qué se va a escribir, de qué tipo y con qué se empieza. Se elige a mano o se cuenta con
 * palabras corrientes y la IA lo propone (encargo.js). Una novela o un relato pueden seguir un Word de la carpeta; un
 * ensayo empieza por sus documentos; un poema, por su forma; y una carta, por lo que le cuentes a la IA. Un género nuevo
 * no obliga a tocar nada: el programa dice con qué `empieza` cada uno, y así se agrupan sus tarjetas.
 */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { ADMITE, anadirDocumentos } from '../fuentes/anadir.js';
import { abrir, archivos } from './abrir.js';
import { leerEncargo } from './encargo.js';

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

/** Los rótulos de las tarjetas, y con qué empiezan los géneros de cada uno. */
const SE_AGRUPAN = [
  { nombre: 'Para imaginar', empiezan: ['historia', 'forma'] },
  { nombre: 'Con tus documentos', empiezan: ['documentos'] },
  { nombre: 'Con lo que cuentes tú', empiezan: ['datos'] },
];

/** Las tarjetas para elegir qué se escribe y, debajo, para qué sirve la elegida. */
function elegirGenero(generos, alElegir) {
  const paraQue = nota(),
    contar = () => (paraQue.textContent = generos.find(({ clave }) => clave === elegido()).para),
    tarjetas = generos.map(({ clave, nombre, para, empieza }, i) => {
      const alCambiar = () => {
          contar();
          alElegir();
        },
        boton = el('input', { type: 'radio', name: 'genero', value: clave, checked: i === 0, onchange: alCambiar });
      return { boton, empieza, tarjeta: el('label', { title: para }, boton, nombre) };
    }),
    elegido = () => tarjetas.find(({ boton }) => boton.checked).boton.value;
  contar();
  return {
    campo: el(
      'fieldset',
      { class: 'generos' },
      el('legend', {}, 'Qué vas a escribir'),
      ...SE_AGRUPAN.map(({ nombre, empiezan }) =>
        el(
          'div',
          { role: 'group', 'aria-label': nombre },
          el('small', {}, nombre),
          ...tarjetas.filter(({ empieza }) => empiezan.includes(empieza)).map(({ tarjeta }) => tarjeta),
        ),
      ),
      paraQue,
    ),
    elegido,
    elegir: (clave) => {
      for (const { boton } of tarjetas) boton.checked = boton.value === clave;
      contar();
    },
  };
}

/** Su subgénero: con cada uno, la IA escribe de una manera. */
function elegirTipo({ clave, nombre, tipos }, alElegir) {
  const lista = elegirDeLista(
    [[clave, `${nombre}, sin más`], ...tipos.map((tipo) => [tipo.clave, `${tipo.nombre}: ${enMinuscula(tipo.para)}`])],
    alElegir,
  );
  return {
    tiene: (clase) => [...lista.options].some(({ value }) => value === clase),
    elegir: (clase) => (lista.value = clase),
    caja: el('div', {}, tipos.length ? el('label', {}, 'De qué tipo (se cambia cuando quieras)', lista) : null),
    elegido: () => lista.value,
  };
}

async function nuevoTexto() {
  if (!libre()) return;
  const { words, generos, formas } = await archivos(),
    titulo = el('input', { required: true }),
    proponerTitulo = (fichero) => {
      if (!titulo.value && fichero) titulo.value = tituloDe(fichero);
    },
    texto = el('input', {
      type: 'file',
      accept: '.txt,.md,text/plain',
      onchange: () => proponerTitulo(texto.files[0]?.name),
    }),
    conIA = el('input', { type: 'checkbox' }),
    comoSeParte = nota(),
    seEmpieza = {
      historia: () => queSigueUnWord(words, proponerTitulo),
      documentos: conDocumentos,
      forma: () => conSuForma(formas),
      datos: conTusDatos,
    },
    deCadaGenero = Object.fromEntries(generos.map((suyo) => [suyo.clave, seEmpieza[suyo.empieza](suyo)])),
    tipos = Object.fromEntries(generos.map((genero) => [genero.clave, elegirTipo(genero, () => ajustar())])),
    encargo = leerEncargo({
      nombreDeForma: (clave) => formas.find((forma) => forma.clave === clave)?.nombre ?? clave,
      alProponer: ({ clase, forma }) => {
        if (!clase) return;
        const suyo = Object.keys(tipos).find((clave) => tipos[clave].tiene(clase));
        genero.elegir(suyo);
        tipos[suyo].elegir(clase);
        deCadaGenero[suyo].elegirForma?.(forma);
        conIA.checked = true;
        ajustar();
      },
    }),
    genero = elegirGenero(generos, () => ajustar()),
    ajustar = () => {
      for (const [clave, tipo] of Object.entries(tipos))
        tipo.caja.hidden = deCadaGenero[clave].campo.hidden = clave !== genero.elegido();
      comoSeParte.textContent = deCadaGenero[genero.elegido()].comoSeParte ?? POR_CAPITULOS;
      encargo.para(tipos[genero.elegido()].elegido());
    };
  ajustar();
  const crear = await preguntar(
    'Nuevo texto',
    'Crear',
    encargo.campo,
    genero.campo,
    ...Object.values(tipos).map(({ caja }) => caja),
    el('label', {}, 'Título', titulo),
    ...Object.values(deCadaGenero).map(({ campo }) => campo),
    el('label', {}, 'Empezar con un texto que ya tienes (opcional)', texto),
    comoSeParte,
    el('label', { class: 'casilla' }, conIA, ' Escribirlo con la IA: cuento la idea y apruebo cada parte'),
  );
  if (!crear) return;
  const { datos = {}, vista = 'editor', alCrear } = deCadaGenero[genero.elegido()].elegido();
  try {
    const { archivo } = await api('crear', {
      titulo: titulo.value,
      genero: tipos[genero.elegido()].elegido(),
      texto: !datos.word && texto.files[0] ? await texto.files[0].text() : '',
      pide: encargo.pide(),
      ...datos,
    });
    await archivos();
    estado.encargos[archivo] = encargo.texto();
    estado.vista = conIA.checked ? 'escritor' : vista;
    await abrir(archivo);
    await alCrear?.();
  } catch (error) {
    decir(error.message);
  }
}

// Lo que se pregunta en cada género: { campo, comoSeParte, elegido() → { datos, vista, alCrear() } }

const POR_CAPITULOS = 'Un .txt o .md. Se copia y se divide por capítulos; los muy largos, en varias partes.';

const nota = (...dicho) => el('p', { class: 'dato', style: 'margin:0' }, ...dicho);

const elegirDeLista = (opciones, alElegir) => {
  const lista = el(
    'select',
    { onchange: () => alElegir?.(lista.value) },
    ...opciones.map(([valor, dice]) => el('option', { value: valor }, dice)),
  );
  return lista;
};

const enMinuscula = (dice) => dice[0].toLowerCase() + dice.slice(1);

function queSigueUnWord(words, proponerTitulo) {
  const word = elegirDeLista(
    [
      ['', words.length ? 'Ninguno' : 'No hay ningún Word en la carpeta'],
      ...words.map((fichero) => [fichero, fichero]),
    ],
    proponerTitulo,
  );
  return {
    campo: el(
      'div',
      {},
      el('label', {}, 'Seguir un Word (recomendado si escribes en Word)', word),
      nota(
        'Guarda tu .docx en la carpeta de tus historias y elígelo aquí. Sigues escribiendo en Word: cada vez que vuelvas a Ghostwriter, lee los cambios y cada hecho sigue a su escena.',
      ),
    ),
    elegido: () => ({ datos: { word: word.value || undefined } }),
  };
}

function conDocumentos() {
  const documentos = el('input', { type: 'file', multiple: true, accept: ADMITE });
  return {
    campo: el(
      'div',
      {},
      el('label', {}, 'Tus documentos (puedes añadir más después)', documentos),
      nota('Word, PDF o texto. Es lo único que se puede citar. Se copian junto a tu texto y no salen de este equipo.'),
    ),
    elegido: () => ({
      vista: 'fuentes',
      alCrear: () => (documentos.files.length ? anadirDocumentos(documentos.files) : null),
    }),
  };
}

const conTusDatos = ({ de_una_pieza: deUnaPieza }) => ({
  campo: nota(
    'La IA solo da por cierto lo que le cuentes: nombres, fechas, cantidades. Donde le falte algo, deja un hueco.',
  ),
  comoSeParte: `Un .txt o .md. Se copia tal cual${deUnaPieza ? '' : '; si tiene títulos, cada uno empieza un apartado'}.`,
  elegido: () => ({}),
});

function conSuForma(formas) {
  const forma = elegirDeLista([
    ['', 'Verso libre'],
    ...formas.map(({ clave, nombre, dice }) => [clave, `${nombre}: ${enMinuscula(dice)}`]),
  ]);
  return {
    campo: el('div', {}, el('label', {}, 'Forma (se cambia cuando quieras)', forma)),
    comoSeParte: 'Un .txt o .md, con cada verso en su línea. Una línea con # y un título, o con ***, empieza otro.',
    elegirForma: (clave) => (forma.value = clave === 'libre' ? '' : clave),
    elegido: () => ({ datos: { forma: forma.value } }),
  };
}
