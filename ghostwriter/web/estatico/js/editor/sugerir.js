/** La ayuda debajo del texto mientras se escribe una anotación, y lo que completa el tabulador. */

import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { segunGenero } from '../base/genero.js';
import { teclear } from './area.js';
import { dondeEstaElCursor } from './lineas.js';

const PARA_ANOTAR = 'Para anotar, escribe [[ pegado a una frase, o una línea que empiece por ::';

/** Lo básico: con estas diez palabras se comprueba casi todo lo que suele fallar en una novela. */
const BASICO = [
  { palabra: 'personaje', dice: 'alguien de la historia', ejemplo: 'personaje Clara nace 1989-04-03', esFicha: true },
  { palabra: 'lugar', dice: 'un sitio', ejemplo: 'lugar Estación en Valdemora', esFicha: true },
  {
    palabra: 'viaje',
    dice: 'lo mínimo que se tarda entre dos sitios',
    ejemplo: 'viaje Valdemora Madrid 2h30m',
    esFicha: true,
  },
  {
    palabra: 'secreto',
    dice: 'algo que se sabe o no',
    ejemplo: 'secreto venta "Inés vendió la maquinaria"',
    esFicha: true,
  },
  { palabra: 'cuando', dice: 'cuándo pasa la escena', ejemplo: 'cuando 2025-12-03 18:00' },
  { palabra: 'en', dice: 'dónde pasa', ejemplo: 'en Estación' },
  { palabra: 'presentes', dice: 'quién está', ejemplo: 'presentes Clara, Inés' },
  { palabra: 'edad', dice: 'la edad que dice el texto', ejemplo: 'edad Clara 36' },
  { palabra: 'muere', dice: 'alguien muere aquí', ejemplo: 'muere Julia' },
  { palabra: 'descubre', dice: 'alguien se entera de un secreto', ejemplo: 'descubre Clara venta' },
];

/** Lo de un ensayo. */
const DE_ENSAYO = [
  { palabra: 'tesis', dice: 'lo que defiendes', ejemplo: 'tesis "Reparar sale más barato"', esFicha: true },
  {
    palabra: 'fuente',
    dice: 'un documento',
    ejemplo: 'fuente plan "fuentes/plan.pdf" "Plan del agua, 2019"',
    esFicha: true,
  },
  {
    palabra: 'nota',
    dice: 'una frase copiada tal cual',
    ejemplo: 'nota plan-1 de plan "Se pierde el 31 %" segun "el técnico"',
    esFicha: true,
  },
  { palabra: 'idea', dice: 'algo que afirmas', ejemplo: 'idea fugas "La red pierde agua" con plan-1', esFicha: true },
  {
    palabra: 'objecion',
    dice: 'lo que te pueden responder',
    ejemplo: 'objecion plazo a tesis "Se tardaría décadas" con plan-2',
    esFicha: true,
  },
  { palabra: 'contesta', dice: 'aquí respondes a una objeción', ejemplo: 'contesta plazo' },
  { palabra: 'cita', dice: 'de qué nota sale la frase', ejemplo: 'cita plan-1' },
  { palabra: 'propio', dice: 'lo dices tú, sin fuente', ejemplo: 'propio' },
];

/** Lo de un poema. */
const DE_POEMA = [
  { palabra: 'forma', dice: 'la que tiene que cumplir el poema', ejemplo: 'forma soneto', esFicha: true },
  { palabra: 'licencia', dice: 'este verso se sale de la forma a propósito', ejemplo: 'licencia' },
];

/** Lo de una carta, una noticia o un anuncio. */
const DE_PROSA = [
  { palabra: 'dato', dice: 'algo cierto que el texto puede decir', ejemplo: 'dato "Me llamo Ana Ruiz"', esFicha: true },
];

/** Lo que tienen, además, un guion, una biografía y un contrato. */
const DE_GUION = [
  {
    palabra: 'encabezado',
    dice: 'dónde y cuándo pasa, como se rueda',
    ejemplo: 'encabezado "INT. COCINA – NOCHE"',
    esFicha: true,
  },
];
const DE_BIOGRAFIA = [
  {
    palabra: 'vida',
    dice: 'de quién es, y sus fechas',
    ejemplo: 'vida "Carmen Ruiz" nace 1931 muere 2009',
    esFicha: true,
  },
];
const DE_CONTRATO = [
  {
    palabra: 'firmante',
    dice: 'quien firma',
    ejemplo: 'firmante Arrendador "Ana Ruiz, con DNI 12345678Z"',
    esFicha: true,
  },
];

/** Lo que vale en cualquier texto. */
const DE_TODOS = [{ palabra: 'pide', dice: 'cómo quieres el texto', ejemplo: 'pide tono "irónico"', esFicha: true }];

/** Qué palabras hay en cada género y qué se dice cuando no se está anotando nada. */
const DE_CADA_GENERO = {
  novela: {
    palabras: [...BASICO, ...DE_TODOS],
    enElTexto: PARA_ANOTAR,
    enLasFichas: 'Personajes, lugares, viajes y secretos',
  },
  guion: {
    palabras: [...BASICO, ...DE_GUION, ...DE_TODOS],
    enElTexto: 'Lo que se ve, en su línea. Lo que dice alguien, detrás de su nombre: MARTA: (seria) Hola',
    enLasFichas: 'Personajes, lugares, encabezados y secretos',
  },
  ensayo: {
    palabras: [...DE_ENSAYO, ...DE_TODOS],
    enElTexto: PARA_ANOTAR,
    enLasFichas: 'Tesis, fuentes, notas e ideas',
  },
  poema: {
    palabras: [...DE_POEMA, ...DE_TODOS],
    enElTexto:
      'Un verso en cada línea; una línea vacía empieza otra estrofa. A la derecha, «Rimas» busca con qué rima.',
    enLasFichas: 'Poemas y formas',
  },
  biografia: {
    palabras: [...DE_BIOGRAFIA, ...DE_PROSA, ...DE_TODOS],
    enElTexto: 'Lo que falte por saber va entre corchetes: [en qué año]',
    enLasFichas: 'De quién es la vida y qué se cuenta en cada etapa',
  },
  contrato: {
    palabras: [...DE_CONTRATO, ...DE_PROSA, ...DE_TODOS],
    enElTexto: 'Llama a cada uno por su papel. Lo que falte va entre corchetes: [número del documento]',
    enLasFichas: 'Quiénes firman y qué se acuerda',
  },
  prosa: {
    palabras: [...DE_PROSA, ...DE_TODOS],
    enElTexto: 'Lo que falte por saber va entre corchetes: [número de contrato]',
    enLasFichas: 'Tus datos y de qué trata cada parte',
  },
};

let falta = null; // lo que mete el tabulador

export function sugerir() {
  const anotacion = loQueSeAnota();
  let sugerencia = {};
  if (anotacion !== null) sugerencia = /\s|^#/.test(anotacion) ? sugerirNombre(anotacion) : sugerirPalabra(anotacion);
  falta = sugerencia.falta ?? null;
  $('ed-sug').textContent = sugerencia.ayuda || queSePuedeHacer();
}

/** Mete lo que falta, si hay algo que completar. */
export function completarPalabra() {
  if (falta === null) return false;
  teclear(falta);
  return true;
}

function queSePuedeHacer() {
  const { enElTexto, enLasFichas } = segunGenero(DE_CADA_GENERO);
  return estado.editor.cual === 'md' ? enElTexto : `${enLasFichas}. Empieza una línea con su palabra.`;
}

/** Lo que se lleva escrito de la anotación en la que está el cursor, o null si no está en ninguna. */
function loQueSeAnota() {
  const { texto, posicion, inicio } = dondeEstaElCursor(),
    antes = texto.slice(inicio, posicion);
  if (estado.editor.cual === 'ghost') return antes.trimStart();
  if (/^\s*::/.test(antes)) return antes.replace(/^\s*::\s*/, '');
  const abre = antes.lastIndexOf('[[');
  return abre > antes.lastIndexOf(']]') ? antes.slice(abre + 2) : null;
}

/** La primera palabra dice qué se anota. */
function sugerirPalabra(escrito) {
  const { palabras } = segunGenero(DE_CADA_GENERO),
    sirven = palabras.filter(({ esFicha }) => estado.editor.cual === 'ghost' || !esFicha),
    empieza = escrito.toLowerCase();
  if (!empieza) return { ayuda: 'Puedes anotar: ' + sirven.map(({ palabra }) => palabra).join(' · ') };
  const entera = sirven.find(({ palabra }) => palabra === empieza),
    aMedias = sirven.find(({ palabra }) => palabra.startsWith(empieza) && palabra !== empieza);
  if (aMedias) {
    const { palabra, dice, ejemplo } = aMedias;
    return { falta: palabra.slice(escrito.length) + ' ', ayuda: `Tab: ${palabra} (${dice}). Ejemplo: ${ejemplo}` };
  }
  return entera ? { ayuda: `${entera.palabra}: ${entera.dice}. Ejemplo: ${entera.ejemplo}` } : {};
}

/** Después, los nombres ya declarados. */
function sugerirNombre(anotacion) {
  const [escrito = ''] = anotacion.match(/[\p{L}_][\p{L}\p{N}_-]*$/u) || [];
  if (escrito.length < 2) return {};
  const nombre = estado.editor.nombres.find(
    (otro) => otro.toLowerCase().startsWith(escrito.toLowerCase()) && otro.length > escrito.length,
  );
  return nombre ? { falta: nombre.slice(escrito.length), ayuda: `Tab completa: ${nombre}` } : {};
}
