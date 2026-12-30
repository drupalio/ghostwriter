/**
 * El plan de lo que reparte tus datos: una biografía, por etapas; un contrato, por cláusulas; un vídeo, por bloques. Cada dato
 * va en un solo sitio, y aquí se cambia de sitio. En un artículo o un manual, además, se lee qué explica la IA en cada parte. Lo
 * hace ghostwriter/escritor/prosa/reparto.py.
 */

import { el } from '../base/dom.js';
import { conSuNombre } from '../base/genero.js';
import { campo, confirmarDescarte, lasDudas, losProblemas, pieDeDecidir } from './decidir.js';

/** Lo que no está en ninguna parte: con qué claves del plan, y qué se dice de ello. */
const SIN_PARTE = [
  { numeros: 'sueltos', textos: 'sin_sitio', titulo: 'Aún sin sitio', dice: 'Elige dónde se cuenta cada uno.' },
  { numeros: 'fuera', textos: 'no_se_cuenta', titulo: 'No se cuenta', dice: 'La IA cree que esto es para ella.' },
];
const FUERA = 'fuera';
const CAMBIALO = 'Cada dato tuyo se cuenta en una sola escena. Cámbialo de sitio si no está donde toca.';
const LEELO = 'Esto es lo que explicará la IA. Lee qué dice cada escena y corrige lo que quieras.';

/** `cabeza(plan)`: lo que va delante de las partes. `ejemplo`: de qué se puede pedir. */
export function pintarPlanRepartido(
  { plan, problemas, dudas },
  cambios,
  { hacer, corregir },
  { cabeza = () => [], ejemplo },
) {
  const mio = cambios.plan ?? structuredClone(plan),
    guardar = () => corregir({ plan: mio }),
    hoja = el('div', { oninput: guardar });
  const mesa = {
    sitios: () => [...mio.partes.map(({ titulo }, i) => [String(i), `${i + 1}. ${titulo}`]), [FUERA, 'No se cuenta']],
    mover(desde, i, destino) {
      const hacia = destino === FUERA ? listaDe(mio, SIN_PARTE[1]) : deParte(mio.partes[+destino]);
      hacia.numeros.push(...desde.numeros.splice(i, 1));
      hacia.textos.push(...desde.textos.splice(i, 1));
      guardar();
      pintar();
    },
  };
  const pintar = () =>
    hoja.replaceChildren(
      el('h1', {}, `El plan de «${mio.titulo}»`),
      el('p', { class: 'es-nota' }, conSuNombre(mio.partes.some(({ dicen }) => dicen?.length) ? CAMBIALO : LEELO)),
      ...losProblemas(problemas),
      ...lasDudas(dudas),
      ...cabeza(mio),
      ...mio.partes.map((parte, i) => unaParte(parte, i + 1, mesa)),
      ...SIN_PARTE.map((sitio) => sinParte(mio, sitio, mesa)).filter(Boolean),
    );
  pintar();
  return [
    hoja,
    pieDeDecidir({
      aprobar: problemas.length ? 'Aprobarlo así y empezar' : 'Aprobar y empezar a escribir',
      alAprobar: () => hacer('aprobar', { aunque_choque: problemas.length > 0 }),
      ejemplo,
      alPedir: (peticion) => hacer('cambiar', { peticion }),
      otra: 'Otro plan',
      alOtra: () => hacer('rehacer'),
      alDescartar: () => confirmarDescarte(hacer, 'El plan se borra. Tu idea se queda.'),
    }),
  ];
}

const listaDe = (plan, { numeros, textos }) => ({ numeros: (plan[numeros] ??= []), textos: (plan[textos] ??= []) });
const deParte = (parte) => ({ numeros: (parte.datos ??= []), textos: (parte.dicen ??= []) });

const unaParte = (parte, numero, mesa) =>
  el(
    'section',
    { class: 'es-escena' },
    el(
      'div',
      { class: 'es-titulo' },
      el('span', {}, `${numero}.`),
      campo(parte, 'titulo', conSuNombre(`Título de la escena ${numero}`)),
    ),
    'que_cuenta' in parte ? campo(parte, 'que_cuenta', conSuNombre(`Qué dice la escena ${numero}`)) : null,
    ...cadaDato(deParte(parte), String(numero - 1), mesa),
    'falta' in parte ? loQueFalta(parte) : null,
    parte.dicen?.length || parte.falta?.length || parte.que_cuenta
      ? null
      : el('p', { class: 'es-nota' }, conSuNombre('Sin nada que contar, esta escena no se escribe.')),
  );

function sinParte(plan, sitio, mesa) {
  const lista = listaDe(plan, sitio);
  if (!lista.textos.length) return null;
  return el(
    'section',
    { class: 'es-escena' },
    el('h2', {}, sitio.titulo),
    el('p', { class: 'es-nota' }, sitio.dice),
    ...cadaDato(lista, sitio.numeros === FUERA ? FUERA : null, mesa),
  );
}

/** Cada dato, que se puede corregir, y en qué parte va. */
const cadaDato = (lista, aqui, mesa) =>
  lista.textos.map((_, i) => {
    const donde = el(
      'select',
      {
        'aria-label': 'Dónde se cuenta',
        oninput: (evento) => {
          evento.stopPropagation(); // al moverlo ya se guarda
          mesa.mover(lista, i, donde.value);
        },
      },
      ...(aqui === null ? [el('option', { value: '', selected: true }, 'Elige dónde…')] : []),
      ...mesa.sitios().map(([valor, dice]) => el('option', { value: valor, selected: valor === aqui }, dice)),
    );
    return el('div', { class: 'es-dato' }, campo(lista.textos, i, 'Lo que se cuenta'), donde);
  });

/** Lo que un contrato así suele llevar y no has dicho: sale como un hueco. Se separa con punto y coma. */
function loQueFalta(parte) {
  const ficha = { dicho: parte.falta.join('; ') },
    area = campo(ficha, 'dicho', 'Queda por decidir');
  area.addEventListener('input', () => {
    parte.falta = ficha.dicho
      .split(';')
      .map((una) => una.trim())
      .filter(Boolean);
  });
  return el('label', { class: 'es-falta' }, 'Queda por decidir', area);
}

// Lo que va delante de las partes

const conRotulo = (rotulo, ficha, clave) => el('label', {}, rotulo, campo(ficha, clave, rotulo));

export const deUnaVida = (plan) => [
  el(
    'section',
    { class: 'es-escena es-campos' },
    conRotulo('De quién es la vida', plan, 'quien'),
    conRotulo('Nació (año, o año-mes-día)', plan, 'nace'),
    conRotulo('Murió, si ha muerto', plan, 'muere'),
  ),
];

export const deUnAcuerdo = (plan) => [
  el(
    'section',
    { class: 'es-escena' },
    el('h2', {}, 'Quiénes firman'),
    el('p', { class: 'es-nota' }, 'Lo que dejes vacío sale como un hueco para rellenar.'),
    ...plan.firmantes.map((firmante) =>
      el(
        'div',
        { class: 'es-campos' },
        conRotulo('Cómo se le llama', firmante, 'papel'),
        conRotulo('Quién es y su documento', firmante, 'quien'),
      ),
    ),
  ),
];
