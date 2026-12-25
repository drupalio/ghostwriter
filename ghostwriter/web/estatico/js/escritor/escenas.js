/** Las escenas que ha escrito la IA y esperan tu aprobación: se leen, se corrigen ahí mismo o se piden de otra forma. */

import { el, plural } from '../base/dom.js';
import { conSuNombre, enVozAlta, segunGenero } from '../base/genero.js';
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

/** Lo que se dice de otra manera en cada género. */
const DICHO = {
  guion: {
    ejemplo: 'Qué cambiarías: «más corta», «que hablen menos», «que no se lo diga a la cara»…',
    avisos: 'Choca con el resto',
    cuenta: 'El plan pide que se vea',
    unidad: ['palabra', 'palabras'],
    cuantas: (texto) => texto.split(/\s+/).filter(Boolean).length,
  },
  novela: {
    ejemplo: 'Qué cambiarías: «más corta», «que Clara no llore», «con más diálogo»…',
    avisos: 'Choca con el resto',
    cuenta: 'El plan pide que cuente',
    unidad: ['palabra', 'palabras'],
    cuantas: (texto) => texto.split(/\s+/).filter(Boolean).length,
  },
  ensayo: {
    ejemplo: 'Qué cambiarías: «más corta», «empieza por la cifra», «explícalo sin tecnicismos»…',
    avisos: 'Le falta respaldo',
    cuenta: 'El plan le pide',
    unidad: ['palabra', 'palabras'],
    cuantas: (texto) => texto.split(/\s+/).filter(Boolean).length,
  },
  prosa: {
    ejemplo: 'Qué cambiarías: «más corta», «menos seca», «pon al principio lo que pido»…',
    avisos: 'No lo has dicho tú',
    cuenta: 'El plan le pide',
    unidad: ['palabra', 'palabras'],
    cuantas: (texto) => texto.split(/\s+/).filter(Boolean).length,
  },
  poema: {
    ejemplo: 'Qué cambiarías: «el final más alegre», «cambia el segundo verso», «más corto»…',
    avisos: 'No cumple su forma',
    cuenta: 'El plan le pide',
    unidad: ['verso', 'versos'],
    cuantas: (texto) => texto.split('\n').filter((linea) => linea.trim() && !/^\s*\[.*\]\s*$/.test(linea)).length,
  },
};

const queHacerCon = ({ escena, hay_anterior }, hacer) => ({
  ejemplo: segunGenero(DICHO).ejemplo,
  alPedir: (peticion) => hacer('cambiar', { escena, peticion }),
  otra: 'Otra versión',
  alOtra: () => hacer('rehacer', { escena }),
  alVolver: hay_anterior ? () => hacer('anterior', { escena }) : null,
});

function unaEscena(parte, textos, { hacer, corregir }, varias) {
  const {
      escena,
      titulo,
      capitulo,
      que_pasa,
      texto,
      cuenta,
      avisos,
      le_falta: leFalta,
      ausentes,
      sin_nombrar,
      hallazgos,
      pruebas,
    } = parte,
    cuantas = el('small', {}),
    dicho = segunGenero(DICHO),
    contar = () => {
      const son = dicho.cuantas(area.value);
      cuantas.textContent = [plural(son, ...dicho.unidad), enVozAlta(son)].filter(Boolean).join(' · ');
    },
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
    ...lista(dicho.avisos, avisos, 'mal'),
    ...lista('Le falta', leFalta),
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
    ...lista(dicho.cuenta, cuenta),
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
