/**
 * Cada tipo de ficha y de hecho: qué pregunta el formulario y qué línea del lenguaje .ghost escribe.
 *
 *   pide     los campos, en orden: [nombre, ejemplo o función que da las opciones, si se puede dejar vacío]
 *   escribe  recibe lo contestado, en el mismo orden, y devuelve la línea
 *
 * Para añadir uno, escríbelo aquí. Si es un hecho, ponlo también en GRUPOS, que es el orden del desplegable.
 */

import {
  claveDePsique,
  comillas,
  conQuien,
  cualquierCosa,
  deSuceso,
  entrecomillar,
  escribirDolencia,
  escribirPsique,
  escribirVinculo,
  grados,
  lasDolencias,
  lasPsiques,
  losHilos,
  losLugares,
  losObjetos,
  losPersonajes,
  losSecretos,
  losSucesos,
  losTemas,
  porque,
  tiposDePsique,
} from './opciones.js';

const OPCIONAL = true;
const PORQUE = (ejemplo) => ['Por qué (opcional)', ejemplo, OPCIONAL];

const nombre = entrecomillar;
/** « a Marta», o nada si se dejó vacío. */
const siHay = (antes, elegido) => (elegido ? antes + nombre(elegido) : '');
/** Un hecho que solo dice de qué o de quién habla. */
const deUno = (verbo, campo, opciones) => ({
  pide: [[campo, opciones]],
  escribe: ([elegido]) => `${verbo} ${nombre(elegido)}`,
});
/** Un hecho de un personaje con otra cosa. */
const deDos = (verbo, campo, opciones) => ({
  pide: [
    ['Personaje', losPersonajes],
    [campo, opciones],
  ],
  escribe: ([quien, elegido]) => `${verbo} ${nombre(quien)} ${nombre(elegido)}`,
});

export const FICHA = {
  Personaje: {
    pide: [['Nombre'], ['Nace (opcional)', '1992-05-02, 1992-05 o 1992', OPCIONAL]],
    escribe: ([quien, nace]) => `personaje ${nombre(quien)}${nace ? ' nace ' + nace : ''}`,
  },
  Lugar: {
    pide: [['Nombre'], ['Está dentro de (opcional)', losLugares, OPCIONAL]],
    escribe: ([lugar, dentroDe]) => `lugar ${nombre(lugar)}${siHay(' en ', dentroDe)}`,
  },
  Relación: {
    pide: [
      ['Personaje', losPersonajes],
      ['Relación', 'hermana de, enemigo de, madre de'],
      ['Con', conQuien],
    ],
    escribe: ([uno, relacion, otro]) => `relacion ${nombre(uno)} "${comillas(relacion)}" ${nombre(otro)}`,
  },
  Psique: {
    pide: [
      ['Personaje', losPersonajes],
      ['Qué es', tiposDePsique],
      ['Con tus palabras', 'no pide ayuda a nadie'],
    ],
    escribe: ([quien, tipo, texto]) => `psique ${nombre(quien)} ${claveDePsique(tipo)} "${comillas(texto)}"`,
  },
  Vínculo: {
    pide: [
      ['De', losPersonajes],
      ['Hacia', losPersonajes],
      ['Afecto', grados('afecto'), OPCIONAL],
      ['Confianza', grados('confianza'), OPCIONAL],
    ],
    escribe: escribirVinculo,
  },
  Hilo: {
    pide: [
      ['Nombre corto', 'carta'],
      ['Qué promete o pregunta', '¿Quién envió la carta?'],
    ],
    escribe: ([hilo, promesa]) => `hilo ${nombre(hilo)} "${comillas(promesa)}"`,
  },
  Objeto: {
    pide: [
      ['Nombre', 'llave'],
      ['Lo tiene (opcional)', losPersonajes, OPCIONAL],
      ['O está en (opcional)', losLugares, OPCIONAL],
    ],
    escribe: ([objeto, quien, lugar]) => `objeto ${nombre(objeto)}${siHay(' de ', quien) || siHay(' en ', lugar)}`,
  },
  Secreto: {
    pide: [
      ['Nombre corto', 'naufragio'],
      ['Qué se oculta', 'El capitán hundió el barco'],
    ],
    escribe: ([secreto, verdad]) => `secreto ${nombre(secreto)} "${comillas(verdad)}"`,
  },
  Institución: {
    pide: [
      ['Nombre', 'Banco'],
      ['Qué es', 'el banco del pueblo'],
    ],
    escribe: ([institucion, que]) => `institucion ${nombre(institucion)} "${comillas(que)}"`,
  },
  Tema: {
    pide: [
      ['Nombre corto', 'culpa'],
      ['De qué trata', 'lo que se hereda sin haberlo hecho'],
    ],
    escribe: ([tema, que]) => `tema ${nombre(tema)} "${comillas(que)}"`,
  },
  'Quién cuenta el libro': deUno('narra', 'Personaje', losPersonajes),
  'Lo sabe desde el principio': deDos('sabe', 'Secreto', losSecretos),
  'Dato que no cambia solo': {
    pide: [
      ['De quién o de qué', cualquierCosa],
      ['Qué dato', 'color de los ojos'],
      ['Valor', 'negros'],
    ],
    escribe: ([de, dato, valor]) => `dato ${nombre(de)} "${comillas(dato)}" "${comillas(valor)}"`,
  },
  Viaje: {
    pide: [
      ['De', losLugares],
      ['A', losLugares],
      ['Duración mínima', '45m, 5h o 1d12h'],
    ],
    escribe: ([desde, hasta, dura]) => `viaje ${nombre(desde)} ${nombre(hasta)} ${dura}`,
  },
};

const soliloquio = (verbo) => ({
  pide: [
    ['Quién habla', losPersonajes],
    ['Secreto que revela (opcional)', losSecretos, OPCIONAL],
  ],
  escribe: ([quien, secreto]) => `${verbo} ${nombre(quien)}${siHay(' ', secreto)}`,
});

const deTusReglas = (verbo) => ({
  pide: [['Qué', losSucesos], ['A quién (opcional)', losPersonajes, OPCIONAL], PORQUE('')],
  escribe: ([suceso, quien, motivo]) => `${verbo} ${nombre(deSuceso(suceso))}${siHay(' ', quien)}${porque(motivo)}`,
});

export const ESCENA = {
  'Cuándo pasa': {
    pide: [
      ['Fecha', '2025-11-14, 2025-11, 2025 o 11-14'],
      ['Hora (opcional)', '17:00', OPCIONAL],
    ],
    escribe: ([fecha, hora]) => `cuando ${fecha}${hora ? ' ' + hora : ''}`,
  },
  'Está presente': deUno('presentes', 'Personaje', losPersonajes),
  Lugar: deUno('en', 'Ocurre en', losLugares),
  Edad: {
    pide: [
      ['Personaje', losPersonajes],
      ['Años', '34'],
    ],
    escribe: ([quien, anios]) => `edad ${nombre(quien)} ${anios}`,
  },
  'Dice un dato que no cambia solo': FICHA['Dato que no cambia solo'],
  'Cambia un dato': {
    pide: [...FICHA['Dato que no cambia solo'].pide, PORQUE('se tiñe el pelo')],
    escribe: ([de, dato, valor, motivo]) =>
      `cambia ${nombre(de)} "${comillas(dato)}" "${comillas(valor)}"${porque(motivo)}`,
  },
  'Descubre un secreto': deDos('descubre', 'Secreto', losSecretos),
  'Cuenta un secreto': {
    pide: [
      ['Quién lo cuenta', losPersonajes],
      ['Secreto', losSecretos],
      ['A quién', losPersonajes],
    ],
    escribe: ([quien, secreto, aQuien]) => `revela ${nombre(quien)} ${nombre(secreto)} a ${nombre(aQuien)}`,
  },
  'Demuestra que ya lo sabe': deDos('menciona', 'Secreto', losSecretos),
  'Miente o cuenta otra versión': {
    pide: [
      ['Quién la cuenta', losPersonajes],
      ['Sobre qué secreto', losSecretos],
      ['Qué cuenta, que no es la verdad', 'la maquinaria la robaron'],
      ['A quién (opcional: si no, solo al lector)', losPersonajes, OPCIONAL],
    ],
    escribe: ([quien, secreto, mentira, aQuien]) =>
      `version ${nombre(quien)} ${nombre(secreto)} "${comillas(mentira)}"${siHay(' a ', aQuien)}`,
  },
  'Quién cuenta la escena': deUno('narra', 'Personaje', losPersonajes),
  'Trata un tema': deUno('trata', 'Tema', losTemas),
  'Dos nombres son la misma persona': deDos('mismo', 'Es también', losPersonajes),
  'Habla solo (soliloquio)': soliloquio('soliloquio'),
  'Lo dice aparte': soliloquio('aparte'),
  Emoción: {
    pide: [
      ['Personaje', losPersonajes],
      ['Qué siente', 'miedo'],
      ['Intensidad', () => ['1 apenas', '2 leve', '3 clara', '4 fuerte', '5 lo desborda']],
    ],
    escribe: ([quien, siente, intensidad]) => `emocion ${nombre(quien)} "${comillas(siente)}" ${intensidad[0]}`,
  },
  'Cambia un vínculo': {
    pide: [...FICHA.Vínculo.pide, PORQUE('descubre que le mintió')],
    escribe: (contestado) => escribirVinculo(contestado) + porque(contestado.at(-1)),
  },
  'Muestra algo de su psique': FICHA.Psique,
  'Supera algo de su psique': {
    pide: [['Qué', lasPsiques], PORQUE('')],
    escribe: ([psique, motivo]) => 'supera ' + escribirPsique(psique) + porque(motivo),
  },
  'Actúa contra su psique': {
    pide: [['Qué', lasPsiques], PORQUE('su hijo se ahoga')],
    escribe: ([psique, motivo]) => 'contradice ' + escribirPsique(psique) + porque(motivo),
  },
  'Cambia una relación': FICHA.Relación,
  'Abre un hilo': deUno('abre', 'Hilo', losHilos),
  'Avanza un hilo': deUno('avanza', 'Hilo', losHilos),
  'Cierra un hilo': deUno('cierra', 'Hilo', losHilos),
  'El lector se entera de un secreto': deUno('lector sabe', 'Secreto', losSecretos),
  'El lector recibe una pista': deUno('lector pista', 'Secreto', losSecretos),
  'El lector necesita saberlo para entender': deUno('lector necesita', 'Secreto', losSecretos),
  'El lector no se entera, a propósito': deUno('lector ignora', 'Secreto', losSecretos),
  'Presenta a un personaje': deUno('presenta', 'Personaje', losPersonajes),
  'Se ve un objeto': deUno('muestra', 'Objeto', losObjetos),
  'Coge un objeto': deDos('coge', 'Objeto', losObjetos),
  'Usa un objeto': deDos('usa', 'Objeto', losObjetos),
  'Da un objeto': {
    pide: [
      ['Personaje', losPersonajes],
      ['Objeto', losObjetos],
      ['A quién', losPersonajes],
    ],
    escribe: ([quien, objeto, aQuien]) => `da ${nombre(quien)} ${nombre(objeto)} a ${nombre(aQuien)}`,
  },
  'Deja un objeto': {
    pide: [
      ['Personaje', losPersonajes],
      ['Objeto', losObjetos],
      ['Dónde (opcional: aquí)', losLugares, OPCIONAL],
    ],
    escribe: ([quien, objeto, lugar]) => `deja ${nombre(quien)} ${nombre(objeto)}${siHay(' en ', lugar)}`,
  },
  'Se destruye un objeto': deUno('destruye', 'Objeto', losObjetos),
  'Sufre algo que le dura': {
    pide: [
      ['Personaje', losPersonajes],
      ['Qué', 'brazo roto'],
    ],
    escribe: ([quien, dolencia]) => `sufre ${nombre(quien)} "${comillas(dolencia)}"`,
  },
  'Se recupera': {
    pide: [['De qué', lasDolencias]],
    escribe: ([dolencia]) => 'sana ' + escribirDolencia(dolencia),
  },
  Muere: deUno('muere', 'Personaje', losPersonajes),
  'Ocurre algo de tus reglas': deTusReglas('ocurre'),
  'Se evita o deja de valer': deTusReglas('evita'),
  'Algo pendiente de resolver': {
    pide: [['Qué falta', '¿Quién envió la carta?']],
    escribe: ([falta]) => `pendiente "${comillas(falta)}"`,
  },
};

/** En qué orden se ofrecen los hechos de una escena. */
export const GRUPOS = {
  Presencia: [
    'Cuándo pasa',
    'Está presente',
    'Lugar',
    'Edad',
    'Presenta a un personaje',
    'Quién cuenta la escena',
    'Dos nombres son la misma persona',
    'Dice un dato que no cambia solo',
    'Cambia un dato',
  ],
  Secretos: [
    'Descubre un secreto',
    'Cuenta un secreto',
    'Demuestra que ya lo sabe',
    'Miente o cuenta otra versión',
    'Habla solo (soliloquio)',
    'Lo dice aparte',
  ],
  Lector: [
    'El lector se entera de un secreto',
    'El lector recibe una pista',
    'El lector necesita saberlo para entender',
    'El lector no se entera, a propósito',
  ],
  Hilos: ['Abre un hilo', 'Avanza un hilo', 'Cierra un hilo', 'Trata un tema', 'Algo pendiente de resolver'],
  Objetos: [
    'Se ve un objeto',
    'Coge un objeto',
    'Usa un objeto',
    'Da un objeto',
    'Deja un objeto',
    'Se destruye un objeto',
  ],
  Cuerpo: ['Sufre algo que le dura', 'Se recupera', 'Muere'],
  'Por dentro': [
    'Emoción',
    'Cambia un vínculo',
    'Muestra algo de su psique',
    'Supera algo de su psique',
    'Actúa contra su psique',
    'Cambia una relación',
  ],
  'Reglas del mundo': ['Ocurre algo de tus reglas', 'Se evita o deja de valer'],
};
