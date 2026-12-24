/** Las escenas que ha escrito la IA y esperan tu aprobación: se leen, se corrigen ahí mismo o se piden de otra forma. */

import { el, plural } from '../base/dom.js';
import { argumenta, conSuNombre } from '../base/genero.js';
import { confirmarDescarte, crecer, decidirSobre, pieDeDecidir } from './decidir.js';

/**
 * `textos[escena]`: el texto como lo acaba de dejar el autor. `corregir({ textos })` lo guarda y `hacer(accion, datos)`
 * hace lo que decida. `falta`: si quedan otras por escribir después.
 */
export function pintarPorAprobar(escenas, { textos = {} }, { hacer, corregir, falta }) {
  const varias = escenas.length > 1,
    aprobar = varias ? `Aprobar las ${escenas.length}` : 'Aprobar';
  return [
    ...escenas.flatMap((parte) => unaEscena(parte, textos, { hacer, corregir }, varias)),
    pieDeDecidir({
      aprobar: falta ? `${aprobar} y seguir` : aprobar,
      alAprobar: () => hacer('aprobar'),
      yParar: falta ? () => hacer('aprobar', { sigue: false }) : null,
      ...(varias ? {} : queHacerCon(escenas[0], hacer)),
      alDescartar: () =>
        confirmarDescarte(
          hacer,
          varias
            ? conSuNombre('Estas escenas se borran sin entrar en tu texto.')
            : conSuNombre('Esta escena se borra sin entrar en tu texto.'),
        ),
    }),
  ];
}

const queHacerCon = ({ escena, hay_anterior }, hacer) => ({
  ejemplo: argumenta()
    ? 'Qué cambiarías: «más corta», «empieza por la cifra», «explícalo sin tecnicismos»…'
    : 'Qué cambiarías: «más corta», «que Clara no llore», «con más diálogo»…',
  alPedir: (peticion) => hacer('cambiar', { escena, peticion }),
  otra: 'Otra versión',
  alOtra: () => hacer('rehacer', { escena }),
  alVolver: hay_anterior ? () => hacer('anterior', { escena }) : null,
});

function unaEscena(parte, textos, { hacer, corregir }, varias) {
  const { escena, titulo, capitulo, que_pasa, texto, cuenta, avisos, ausentes, sin_nombrar, hallazgos, pruebas } =
      parte,
    cuantas = el('small', {}),
    contar = () =>
      (cuantas.textContent = plural(area.value.split(/\s+/).filter(Boolean).length, 'palabra', 'palabras')),
    area = el('textarea', {
      class: 'es-prosa',
      'aria-label': conSuNombre(`Texto de la escena ${escena}`),
      spellcheck: 'true',
      oninput: () => {
        corregir({ textos: { [escena]: area.value } });
        crecer(area);
        contar();
      },
    });
  area.value = textos[escena] ?? texto;
  contar();
  requestAnimationFrame(() => crecer(area));
  return [
    el('h1', {}, `${escena}. ${titulo}`),
    el('p', { class: 'es-nota' }, [capitulo, que_pasa].filter(Boolean).join(' · ')),
    ...lista(argumenta() ? 'Le falta respaldo' : 'Choca con el resto', avisos, 'mal'),
    ...lista('Quién está', [
      ...ausentes.map((quien) => [
        `${quien} sale en el texto y no está en el plan de esta escena. `,
        el('button', { onclick: () => hacer('presente', { escena, personaje: quien }) }, 'Sí que está'),
      ]),
      ...sin_nombrar.map((quien) => `${quien} está en el plan y el texto no lo nombra.`),
    ]),
    area,
    cuantas,
    ...lasPruebas(pruebas),
    ...lista(argumenta() ? 'El plan le pide' : 'El plan pide que cuente', cuenta),
    ...lista(
      'Para mirar',
      hallazgos.map(({ motivo, cita }) => conSuNombre(motivo) + (cita ? `: «${cita}»` : '')),
    ),
    varias ? decidirSobre(queHacerCon(parte, hacer)) : null,
  ].filter(Boolean);
}

const lista = (titulo, cosas, clase = '') =>
  cosas.length
    ? [
        el('h2', { class: clase }, titulo),
        el('ul', { class: 'es-mirar' }, ...cosas.map((cosa) => el('li', {}, ...[cosa].flat()))),
      ]
    : [];

/** En un ensayo, de dónde sale cada [1] del texto. */
function lasPruebas(pruebas) {
  if (!pruebas?.length) return [];
  return [
    el('h2', {}, 'Las pruebas que puede citar'),
    el(
      'p',
      { class: 'es-nota' },
      'En el texto, [1] cita la primera. Pon [propio] detrás de lo que digas tú sin fuente.',
    ),
    el('ol', { class: 'es-mirar es-pruebas' }, ...pruebas.map(unaPrueba)),
  ];
}

const unaPrueba = ({ texto, referencia, pagina, citada }) =>
  el(
    'li',
    { class: citada ? '' : 'sin-citar' },
    `«${texto}» `,
    el('small', {}, referencia + (pagina ? `, p. ${pagina}` : '') + (citada ? '' : ' · sin citar')),
  );
