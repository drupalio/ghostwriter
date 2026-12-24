/** El resultado de una evaluación: qué ha entendido, qué falla, qué opina y por dónde se podría ir. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { ir } from '../historia/ir.js';

/** Resultado → [cómo se dice, su color]. */
export const RESULTADO = {
  ACCEPTED: ['Adelante', 'bien'],
  ACCEPTED_WITH_WARNINGS: ['Adelante, con avisos', 'bien'],
  REQUIRES_REVISION: ['Hay que revisarla', 'ojo'],
  REJECTED: ['No cabe en la historia', 'mal'],
  INSUFFICIENT_DATA: ['Faltan datos', 'ojo'],
};

/** Naturaleza de un hallazgo → [título, qué quiere decir]. */
const NATURALEZA = {
  demonstrable: ['Lo que se puede comprobar', 'Sale de lo que has escrito, con su prueba.'],
  editorial: ['Criterio de editor', 'Opiniones: puedes no estar de acuerdo.'],
  creative_risk: ['Riesgos y costumbres', 'Se aparta de lo habitual. No es un error.'],
};

const DE_QUIEN = { analyst: 'IA local', markov: 'Markov', critic: 'estilo' },
  DUDA = { INFERRED: 'si lo he entendido bien', UNCERTAIN: 'no es seguro', UNRESOLVED: 'falta decidirlo' };

/** `hacer`: { confirmar(hechos), cambiarIdea(), aceptar(), descartar() } */
export function pintarInforme(informe, hacer) {
  const { status, reasons, proposal, disagreements, decision } = informe,
    [dice, color] = RESULTADO[status],
    esIdea = proposal.kind === 'idea' || proposal.kind === 'text';
  return [
    el('div', { class: 'ev-cabeza ' + color }, el('h1', {}, dice), ...reasons.map((razon) => el('p', {}, razon + '.'))),
    ...(decision ? [el('p', { class: 'ev-decidido' }, DECIDIDO[decision])] : []),
    ...(proposal.text ? [el('blockquote', {}, proposal.text)] : []),
    ...(esIdea ? [losBotones(hacer), ...loEntendido(informe, hacer)] : []),
    ...loQueCambia(informe.cambio),
    ...Object.keys(NATURALEZA).flatMap((naturaleza) => losHallazgos(informe, naturaleza)),
    ...losDesacuerdos(disagreements),
    ...lasAlternativas(informe.alternatives),
    ...loQueConsta(proposal.earlier),
    ...loQueNoSeMiro(informe.stages),
  ];
}

const DECIDIDO = { accepted: 'La llevaste a la novela.', discarded: 'La descartaste.' };

const losBotones = ({ aceptar, cambiarIdea, descartar }) =>
  el(
    'div',
    { class: 'acciones' },
    el('button', { class: 'fuerte', onclick: aceptar }, 'Llevarla a una escena…'),
    el('button', { onclick: cambiarIdea }, 'Cambiar la idea'),
    el('button', { onclick: descartar }, 'Descartar'),
  );

const seccion = (titulo, nota, ...contenido) => [
  el('h2', {}, titulo, nota ? el('small', {}, nota) : null),
  ...contenido,
];

/** Cómo se ha leído la idea. Si es una lectura y no algo confirmado, se puede corregir. */
function loEntendido({ proposal, hechos }, { confirmar }) {
  const entiendo = proposal.understood?.length ? [el('p', {}, `Entiendo que ${proposal.understood.join('; ')}.`)] : [];
  if (!hechos.length) return entiendo;
  if (proposal.certainty === 'CONFIRMED')
    return seccion(
      'Lo que pasa en ella',
      null,
      ...entiendo,
      el('ul', {}, ...hechos.map(({ frase }) => el('li', {}, frase))),
    );
  const casillas = hechos.map(({ texto, frase }) => ({
    texto,
    frase,
    casilla: el('input', { type: 'checkbox', checked: true }),
  }));
  return seccion(
    'Lo que he entendido',
    'Quita lo que no sea así.',
    ...entiendo,
    el('div', { class: 'casillas' }, ...casillas.map(({ frase, casilla }) => el('label', {}, casilla, frase))),
    el(
      'button',
      {
        onclick: () => {
          const ciertos = casillas.filter(({ casilla }) => casilla.checked).map(({ texto }) => texto);
          if (ciertos.length) confirmar(ciertos);
        },
      },
      'Es así: evalúala con esto',
    ),
  );
}

function loQueCambia(cambio) {
  if (!cambio || !(cambio.solved.length + cambio.new.length)) return [];
  const lista = (clase, titulo, dichos) =>
    dichos.map((dicho) => el('li', { class: clase }, el('b', {}, titulo), dicho));
  return seccion(
    'Frente a la versión anterior',
    null,
    el(
      'ul',
      { class: 'ev-cambio' },
      ...lista('bien', 'Resuelto: ', cambio.solved),
      ...lista('ojo', 'Nuevo: ', cambio.new),
    ),
  );
}

function losHallazgos({ findings }, naturaleza) {
  const suyos = findings.filter((hallazgo) => hallazgo.nature === naturaleza),
    [titulo, nota] = NATURALEZA[naturaleza];
  if (!suyos.length) return [];
  return seccion(titulo, nota, ...suyos.map((hallazgo) => unHallazgo(hallazgo)));
}

function unHallazgo({ description, nature, severity, source, certainty, evidence, recommendation }) {
  const demostrado = evidence.some((prueba) => prueba.kind === 'proof'),
    coletilla = [DE_QUIEN[source], nature === 'demonstrable' && DUDA[certainty], demostrado && 'demostrado con Lean']
      .filter(Boolean)
      .join(' · '),
    pruebas = evidence.filter((prueba) => prueba.kind !== 'proof');
  return el(
    'article',
    { class: 'ev-hallazgo ' + severity },
    el('p', {}, description, coletilla ? el('small', {}, coletilla) : null),
    pruebas.length ? el('ul', {}, ...pruebas.map((prueba) => el('li', {}, unaPrueba(prueba)))) : null,
    recommendation ? el('p', { class: 'ev-consejo' }, recommendation) : null,
  );
}

/** Una prueba lleva a su sitio en la novela, si lo tiene. Los hechos se dicen en español. */
function unaPrueba({ kind, text, scene, line, frase }) {
  if (kind === 'quote') return scene ? enlace(scene, null, `Escena ${scene}: «${text}»`) : `«${text}»`;
  if (kind !== 'fact') return text;
  if (!line) return `En la idea: ${frase}`;
  return enlace(scene, line, (scene ? `Escena ${scene}: ` : 'Fichas: ') + frase);
}

const enlace = (escena, linea, texto) =>
  el('button', { class: 'ev-enlace', onclick: () => ir(escena ?? estado.escena, linea) }, texto);

function losDesacuerdos(desacuerdos) {
  if (!desacuerdos.length) return [];
  return seccion(
    'Donde no están de acuerdo',
    'Los motores no ven lo mismo.',
    el(
      'ul',
      {},
      ...desacuerdos.map(({ description, resolution }) => el('li', {}, `${description}. `, el('b', {}, resolution))),
    ),
  );
}

function lasAlternativas(alternativas) {
  if (!alternativas.length) return [];
  return seccion(
    'Otras posibilidades',
    'Ya probadas: ninguna contradice lo escrito.',
    el('ul', {}, ...alternativas.map(unaAlternativa)),
  );
}

export function unaAlternativa({ text, probability, notes }) {
  const ojo = notes.filter((nota) => nota.startsWith('Ojo'));
  return el(
    'li',
    {},
    text,
    probability ? el('small', {}, ` ${comoDeHabitual(probability)}`) : null,
    ...ojo.map((nota) => el('small', { class: 'ojo' }, nota)),
  );
}

/** La probabilidad de Markov, en palabras: un número parecería una nota. */
function comoDeHabitual(probabilidad) {
  if (probabilidad >= 0.2) return 'muy habitual aquí';
  return probabilidad >= 0.05 ? 'habitual aquí' : 'menos habitual';
}

function loQueConsta(antes = []) {
  if (!antes.length) return [];
  return [
    el(
      'details',
      {},
      el('summary', {}, 'Lo que ya constaba en la novela'),
      el('ul', {}, ...antes.map((prueba) => el('li', {}, unaPrueba(prueba)))),
    ),
  ];
}

function loQueNoSeMiro(etapas) {
  const notas = etapas.map(({ note }) => note).filter(Boolean);
  return notas.length
    ? seccion('Lo que no se ha podido mirar', null, el('ul', {}, ...notas.map((nota) => el('li', {}, nota))))
    : [];
}
