/**
 * El diálogo «Nuevo texto»: qué se va a escribir, de qué tipo y con qué se empieza. Se elige a mano o se cuenta con
 * palabras corrientes y la IA lo propone (encargo.js). Una novela o un relato pueden seguir un Word de la carpeta; un
 * ensayo empieza por sus documentos; un poema, por su forma; y una carta, por lo que le cuentes a la IA.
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
    elegir: (clave) => opciones.forEach(({ boton }) => (boton.checked = boton.value === clave)),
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
    deCadaGenero = {
      novela: queSigueUnWord(words, proponerTitulo),
      relato: queSigueUnWord(words, proponerTitulo),
      ensayo: conDocumentos('tu ensayo'),
      informe: conDocumentos('tu informe'),
      poema: dePoema(formas),
      carta: conTusDatos('Un .txt o .md. Se copia tal cual.'),
      manual: conTusDatos(),
      articulo: conTusDatos(),
    },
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

function conDocumentos(queEs) {
  const documentos = el('input', { type: 'file', multiple: true, accept: ADMITE });
  return {
    campo: el(
      'div',
      {},
      el('label', {}, 'Tus documentos (puedes añadir más después)', documentos),
      nota(`Word, PDF o texto. Es lo único que se puede citar. Se copian junto a ${queEs} y no salen de este equipo.`),
    ),
    elegido: () => ({
      vista: 'fuentes',
      alCrear: () => (documentos.files.length ? anadirDocumentos(documentos.files) : null),
    }),
  };
}

const conTusDatos = (
  comoSeParte = 'Un .txt o .md. Se copia tal cual; si tiene títulos, cada uno empieza un apartado.',
) => ({
  campo: nota(
    'La IA solo da por cierto lo que le cuentes: nombres, fechas, cantidades. Donde le falte algo, deja un hueco.',
  ),
  comoSeParte,
  elegido: () => ({}),
});

function dePoema(formas) {
  const forma = elegirDeLista([
    ['', 'Verso libre'],
    ...formas.map(({ clave, nombre, dice }) => [clave, `${nombre}: ${enMinuscula(dice)}`]),
  ]);
  return {
    campo: el('div', {}, el('label', {}, 'Forma (se cambia cuando quieras)', forma)),
    comoSeParte:
      'Un .txt o .md, con cada verso en su línea. Una línea con # y un título, o con ***, empieza otro poema.',
    elegirForma: (clave) => (forma.value = clave === 'libre' ? '' : clave),
    elegido: () => ({ datos: { forma: forma.value } }),
  };
}
