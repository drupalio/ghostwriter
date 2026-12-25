/**
 * «Así se va a escribir»: de qué tipo es el texto, lo que has pedido, lo que lleva de serie y las reglas que sigue la
 * IA. Cada cosa dice de dónde sale: de su género, de otro más general o de ti.
 *
 * Los datos los prepara ghostwriter/taller/como_se_escribe.py; aquí solo se pintan.
 */

import { el, plural } from '../base/dom.js';

/**
 * `poner(cambio)` guarda { genero } o { dimension, valor }; sin valor, se deja de pedir. `abierta` y `alAbrir(abierta)`:
 * si está desplegada, para que siga igual al repintar.
 */
export function pintarComo(como, { poner, abierta, alAbrir }) {
  const pedido = como.se_pide.filter(({ tuyo }) => tuyo).map(({ tuyo }) => tuyo);
  return [
    ...como.choques.map(({ parte, dice }) =>
      el('p', { class: 'es-aviso mal' }, `${parte ? `Escena ${parte}: ` : ''}${dice}.`),
    ),
    el(
      'details',
      { class: 'es-como', open: abierta, ontoggle: (evento) => alAbrir(evento.target.open) },
      el('summary', {}, el('b', {}, 'Así se va a escribir'), el('small', {}, [como.es, ...pedido].join(' · '))),
      ...elTipo(como.tipos, poner),
      ...loQueLleva(como.lleva, poner),
      ...como.se_pide.map((cosa) => loQuePides(cosa, poner)),
      ...lasReglas(como),
    ),
  ];
}

function elTipo(tipos, poner) {
  if (tipos.length < 2) return [];
  return [
    el(
      'label',
      {},
      'De qué tipo',
      el(
        'select',
        { id: 'es-tipo', onchange: (evento) => poner({ genero: evento.target.value }) },
        ...tipos.map(({ clave, nombre, este }) => el('option', { value: clave, selected: este }, nombre)),
      ),
      el('small', {}, tipos.find(({ este }) => este).para),
    ),
  ];
}

/** El tono, la voz…: en blanco, va como dice su género. */
function loQuePides({ clave, nombre, tuyo, de_serie: deSerie, ejemplo }, poner) {
  return el(
    'label',
    {},
    nombre,
    el('input', {
      id: `es-pide-${clave}`,
      value: tuyo,
      placeholder: deSerie ? '' : `Por ejemplo: ${ejemplo}`,
      onchange: (evento) => poner({ dimension: clave, valor: evento.target.value }),
    }),
    deSerie ? el('small', {}, `${tuyo ? 'En vez de' : 'De serie'}: ${deSerie.es} (${deSerie.de})`) : null,
  );
}

function loQueLleva(lleva, poner) {
  if (!lleva.length) return [];
  return [
    el(
      'ul',
      { class: 'es-lleva' },
      ...lleva.map(({ clave, nombre, es, tuyo, de, fijo, limite }) =>
        el(
          'li',
          {},
          `${nombre}: ${es} `,
          el(
            'small',
            {},
            [...(tuyo ? ['lo pides tú'] : [de, fijo ? 'siempre' : 'de serie']), limite && `caben ${limite}`]
              .filter(Boolean)
              .join(' · '),
          ),
          tuyo
            ? el('button', { class: 'es-enlace', onclick: () => poner({ dimension: clave, valor: '' }) }, 'Quitar')
            : null,
        ),
      ),
    ),
  ];
}

function lasReglas({ reglas, no_valen: noValen }) {
  return [
    ...reglas.map(({ cuando, reglas: suyas }) =>
      plegadas(
        `${cuando}, ${plural(suyas.length, 'regla', 'reglas')}`,
        suyas.map(({ dice, de, obliga }) => [dice, obliga ? `${de} · siempre` : de]),
      ),
    ),
    ...(noValen.length
      ? [
          plegadas(
            'Aquí no valen',
            noValen.map(({ dice, de }) => [dice, `la quita ${de}`]),
          ),
        ]
      : []),
  ];
}

const plegadas = (titulo, reglas) =>
  el(
    'details',
    {},
    el('summary', {}, titulo),
    el('ul', { class: 'es-reglas' }, ...reglas.map(([dice, de]) => el('li', {}, dice, el('small', {}, de)))),
  );
