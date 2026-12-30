/** Lo que le pueden objetar a un texto que defiende algo: en el plan, antes de escribirlo, y con el texto ya acabado. */

import { el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { campo } from './decidir.js';
import { irEditor } from '../historia/ir.js';

/** Por dónde ataca cada una. Las claves son las de ghostwriter/escritor/adversario/textos.py. */
const POR_DONDE = {
  salto: 'La prueba no llega a tanto',
  'otra explicación': 'Puede deberse a otra cosa',
  excepción: 'No siempre se cumple',
  choque: 'Otra prueba dice lo contrario',
  olvido: 'Se calla algo',
};
const YA_MARCADAS = 2; // de las del texto acabado: vienen de más a menos dañina, y cada una es un párrafo más

/** En el plan. Las marcadas se contestan en su sección al escribirla. */
export function objecionesDelPlan({ objeciones }, notas) {
  if (!objeciones?.length) return [];
  return [
    el('h2', {}, 'Lo que te van a discutir'),
    el(
      'p',
      { class: 'es-nota' },
      'La IA ha hecho de abogado del diablo. El texto contesta a las que marques. Si no te convence ninguna, desmárcalas y sigue.',
    ),
    ...objeciones.map((una, i) =>
      el(
        'section',
        { class: 'es-escena es-objecion' },
        casilla('Contestarla', una.contestar, { oninput: ({ target }) => (una.contestar = target.checked) }),
        contra(una.contra, una.por_donde),
        campo(una, 'objecion', `Objeción ${i + 1}`),
        ...una.notas
          .map((puesto) => notas[puesto - 1])
          .filter(Boolean)
          .map(unaPrueba),
      ),
    ),
  ];
}

/** Con el texto escrito, o solo con las ideas. `hacer` pide una acción a la IA. */
export function laDiscusion(discusion, hacer) {
  const { hecha, entero, cambiado, objeciones, tesis } = discusion,
    otraVez = el('button', { onclick: () => hacer('refutar') }, hecha ? 'Volver a intentarlo' : 'Intentar refutarlo');
  if (!hecha) return [...presentar(entero), el('div', { class: 'acciones' }, otraVez)];
  if (!objeciones.length)
    return [
      el('h2', {}, 'Ponlo a prueba'),
      el(
        'p',
        {},
        cambiado
          ? 'Has cambiado el texto desde la última vez que la IA intentó refutarlo.'
          : 'La IA ha intentado refutarlo y no le queda ninguna objeción que hacerle. Puede que un lector sí la tenga.',
      ),
      el('div', { class: 'acciones' }, otraVez),
    ];
  const marcadas = objeciones.map((una, i) => ({ una, marca: casilla('Contestarla', i < YA_MARCADAS) })),
    nueva = tesis && casilla('Cambiar lo que defiendes por esto', false),
    contestar = () =>
      hacer('contestar', {
        cuales: marcadas.filter(({ marca }) => marca.firstChild.checked).map(({ una }) => una.id),
        tesis: nueva?.firstChild.checked ? tesis.tesis : null,
      });
  return [
    el('h2', {}, 'Lo que te van a discutir'),
    el(
      'p',
      { class: 'es-nota' },
      `La IA ha intentado refutarte y le quedan ${plural(objeciones.length, 'objeción', 'objeciones')}. Puede equivocarse: ` +
        'marca las que merezcan respuesta, o déjalo como está.',
    ),
    cambiado ? el('p', { class: 'es-aviso' }, 'Has cambiado el texto desde entonces.') : null,
    ...marcadas.map((marcada) => unaObjecion(marcada, hacer)),
    ...(tesis ? [laTesisQueAguanta(tesis, nueva)] : []),
    el(
      'div',
      { class: 'es-pie' },
      el(
        'div',
        { class: 'acciones' },
        el(
          'button',
          { class: 'fuerte', onclick: contestar },
          entero ? 'Contestar las marcadas y rehacer la conclusión' : 'Apuntar las marcadas para contestarlas',
        ),
        otraVez,
      ),
    ),
  ].filter(Boolean);
}

const presentar = (entero) => [
  el('h2', {}, 'Ponlo a prueba'),
  el(
    'p',
    {},
    `La IA lee ${entero ? 'el texto' : 'lo que hay'} como lo leería quien no está de acuerdo e intenta refutarlo, con tus ` +
      'propios documentos en la mano. No cambia nada: te dice qué te van a discutir, y tú decides.',
  ),
];

const unaObjecion = ({ una, marca }, hacer) =>
  el(
    'section',
    { class: 'es-escena es-objecion' },
    marca,
    contra(una.cita, una.por_donde, una.escena),
    el('p', {}, una.objecion),
    ...una.pruebas.map(unaPrueba),
    el('button', { class: 'es-enlace', onclick: () => hacer('no_hace_falta', { objecion: una.id }) }, 'No hace falta'),
  );

/** Qué se ataca y por dónde: en blanco, lo que defiende el texto. Si es una frase suya, lleva a su sección. */
const contra = (que, porDonde, escena) =>
  el(
    'p',
    { class: 'es-contra' },
    el('b', {}, POR_DONDE[porDonde] ?? 'No está claro'),
    ' ',
    que ? el('q', {}, que) : 'Va contra lo que defiende el texto',
    ' ',
    escena
      ? el('button', { class: 'es-enlace', onclick: () => irEditor(escena) }, conSuNombre(`Ver la escena ${escena}`))
      : null,
  );

const laTesisQueAguanta = ({ tesis, que_cambia: porQue }, marca) =>
  el(
    'section',
    { class: 'es-escena es-objecion' },
    el('b', {}, 'Dicho así, aguanta mejor'),
    el('p', {}, tesis),
    porQue ? el('p', { class: 'es-nota' }, porQue) : null,
    marca,
  );

const casilla = (rotulo, marcada, mas = {}) =>
  el('label', { class: 'es-casilla' }, el('input', { type: 'checkbox', checked: marcada, ...mas }), ` ${rotulo}`);

const unaPrueba = ({ texto, fuente }) => el('blockquote', {}, `«${texto}»`, el('small', {}, ` ${comoSeCita(fuente)}`));

const comoSeCita = (fuente) => estado.historia.fuentes?.find(({ nombre }) => nombre === fuente)?.referencia ?? fuente;
