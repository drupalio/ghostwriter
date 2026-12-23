/**
 * Lo que enseña la Trama, sacado de los hechos. Cada fila (una pregunta, un secreto o un objeto) es:
 *
 *   { nombre, nota, falta, pasos: [{ hecho, texto, clase }], tramo(i) }
 *
 * `falta`: tiene algo pendiente. `clase`: «fin» si ahí se acaba, «leve» si es menor. `tramo`: si en la escena que hace
 * el número i del libro la pregunta sigue viva, o quien lee ya sabe el secreto.
 */

import { plural } from '../base/dom.js';
import { estado } from '../base/estado.js';

/** Los hechos de escena con alguno de esos verbos. */
const deEscenas = (...verbos) => estado.historia.hechos.filter((hecho) => hecho.escena && verbos.includes(hecho.verbo));

/** ¿Lo ha dejado sin cerrar a propósito? */
const esAProposito = (clase, nombre) =>
  estado.historia.abiertos.some(([deQue, cual]) => deQue === clase && cual === nombre);

const numeroDe = (hecho) => estado.historia.escenas.findIndex((escena) => escena.id === hecho.escena);

// Las preguntas

const PASOS_DE_PREGUNTA = {
  abre: { texto: 'Se plantea', clase: '' },
  avanza: { texto: 'Avanza', clase: 'leve' },
  cierra: { texto: 'Se responde', clase: 'fin' },
};

export const lasPreguntas = () =>
  Object.entries(estado.historia.hilos).map(([hilo, pregunta]) => {
    const hechos = deEscenas('abre', 'avanza', 'cierra').filter((hecho) => hecho.args[0] === hilo),
      escenasDe = (verbo) => hechos.filter((hecho) => hecho.verbo === verbo).map(numeroDe),
      abre = escenasDe('abre'),
      cierra = escenasDe('cierra'),
      ultima = (numeros) => Math.max(-1, ...numeros),
      suelta = !hechos.length || (abre.length > 0 && ultima(abre) > ultima(cierra)),
      aProposito = esAProposito('hilo', hilo);
    return {
      nombre: pregunta,
      nota: decirPregunta({ sale: hechos.length, abre: abre.length, cierra: cierra.length, suelta, aProposito }),
      falta: !aProposito && (suelta || !abre.length),
      pasos: hechos.map((hecho) => ({ hecho, ...PASOS_DE_PREGUNTA[hecho.verbo] })),
      tramo: (i) => {
        const abierta = ultima(abre.filter((numero) => numero <= i)),
          cerrada = ultima(cierra.filter((numero) => numero < i));
        return abierta > -1 && (cerrada === -1 || abierta > cerrada);
      },
    };
  });

function decirPregunta({ sale, abre, cierra, suelta, aProposito }) {
  if (!sale) return aProposito ? 'Sin escenas, a propósito' : 'No sale en ninguna escena';
  if (suelta) return aProposito ? 'Queda para más adelante, a propósito' : 'Sin responder todavía';
  if (abre) return 'Respondida';
  return cierra ? 'Se responde sin haberse planteado' : 'Nadie la plantea';
}

// Lo que sabe el lector

const PISTA = 'Pista para el lector';
const DEL_LECTOR = {
  sabe: 'El lector se entera',
  pista: PISTA,
  necesita: 'El lector lo necesita',
  ignora: 'El lector aún no',
};
const DE_UN_PERSONAJE = {
  descubre: 'lo descubre',
  menciona: 'lo menciona',
  revela: 'lo cuenta',
  soliloquio: 'lo dice para sí',
  aparte: 'lo dice aparte',
};

export const losSecretosDelLector = () =>
  Object.entries(estado.historia.secretos).map(([secreto, verdad]) => {
    const hechos = deEscenas('lector', 'version', ...Object.keys(DE_UN_PERSONAJE)).filter(
        (hecho) => hecho.args[1] === secreto,
      ),
      dondeSeCalla = new Set(hechos.filter(esIgnora).map((hecho) => hecho.escena)),
      pasos = hechos.map((hecho) => pasoDeSecreto(hecho, dondeSeCalla)),
      seEntera = Math.min(...pasos.filter((paso) => paso.clase === 'fin').map((paso) => numeroDe(paso.hecho))),
      loSabra = isFinite(seEntera),
      aProposito = esAProposito('secreto', secreto),
      pistas = pasos.filter((paso) => paso.texto === PISTA && numeroDe(paso.hecho) < seEntera).length;
    let nota = aProposito ? 'No lo sabrá, a propósito' : 'Nunca se entera';
    if (loSabra)
      nota = `El lector lo sabe desde la escena ${estado.historia.escenas[seEntera].id}, ${
        pistas ? `con ${plural(pistas, 'pista', 'pistas')} antes` : 'sin pistas antes'
      }`;
    return { nombre: verdad, nota, falta: !loSabra && !aProposito, pasos, tramo: (i) => i >= seEntera };
  });

const esIgnora = (hecho) => hecho.verbo === 'lector' && hecho.args[0] === 'ignora';

function pasoDeSecreto(hecho, dondeSeCalla) {
  const { verbo, escena, args } = hecho,
    [quien] = args;
  if (verbo === 'version') return { hecho, texto: decirVersion(hecho), clase: 'leve' };
  if (verbo === 'lector') return { hecho, texto: DEL_LECTOR[quien], clase: quien === 'sabe' ? 'fin' : 'leve' };
  // quien lee se entera a la vez que los personajes, salvo que se mencione de pasada o se le oculte a propósito
  const seLeEscapa = verbo === 'menciona' || dondeSeCalla.has(escena);
  return { hecho, texto: `${quien} ${DE_UN_PERSONAJE[verbo]}`, clase: seLeEscapa ? 'leve' : 'fin' };
}

/** «Tomás miente a Clara: «la robaron»»: miente si ya sabe la verdad; si no, lo cree así. */
function decirVersion({ linea, args }) {
  const [quien, , version] = args,
    miente = estado.historia.cuentan.find((cuento) => cuento.linea === linea)?.miente,
    aQuien = args.slice(4).join(', ');
  return `${quien} ${miente ? 'miente' : 'da otra versión'} ${aQuien ? 'a ' + aQuien : 'al lector'}: «${version}»`;
}

// Los objetos

const PASOS_DE_OBJETO = {
  muestra: () => 'Se ve',
  destruye: () => 'Se destruye',
  coge: ([quien]) => `${quien} lo coge`,
  usa: ([quien]) => `${quien} lo usa`,
  da: ([quien, , , aQuien]) => `${quien} lo da a ${aQuien}`,
  deja: ([quien]) => `${quien} lo deja`,
};
const CLASE_DE_OBJETO = { destruye: 'fin', muestra: 'leve' };
const SIN_PERSONAJE = ['muestra', 'destruye']; // en estos hechos el objeto va el primero

export const losObjetosPorEscenas = () =>
  estado.historia.objetos.map((objeto) => {
    const hechos = deEscenas(...Object.keys(PASOS_DE_OBJETO)).filter(
        ({ verbo, args }) => (SIN_PERSONAJE.includes(verbo) ? args[0] : args[1]) === objeto,
      ),
      [, comoEmpieza, dondeOQuien] = estado.historia.hechos.find(
        ({ verbo, args }) => verbo === 'objeto' && args[0] === objeto,
      ).args,
      alPrincipio = comoEmpieza
        ? `Al principio ${comoEmpieza === 'de' ? 'lo tiene' : 'está en'} ${dondeOQuien}`
        : 'Sin dueño al principio';
    return {
      nombre: objeto,
      nota: alPrincipio + (hechos.length ? '' : '. No sale en ninguna escena'),
      falta: !hechos.length,
      pasos: hechos.map((hecho) => ({
        hecho,
        texto: PASOS_DE_OBJETO[hecho.verbo](hecho.args),
        clase: CLASE_DE_OBJETO[hecho.verbo] || '',
      })),
    };
  });
