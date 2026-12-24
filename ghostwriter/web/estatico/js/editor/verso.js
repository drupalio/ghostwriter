/** El verso del cursor, visto de cerca: sus sílabas y acentos, cómo suena, con qué rima y qué no cumple. */

import { el, plural } from '../base/dom.js';
import { area, finDeLinea, lineaDelCursor, poner } from './area.js';
import { irAlSitio } from './ir.js';
import { versoEn } from './medida.js';
import { verEnElPanel } from './modos.js';

const POR_QUE_CUENTA_ASI = {
  aguda: 'Acaba en aguda: se cuenta una más.',
  esdrújula: 'Acaba en esdrújula: se cuenta una menos.',
};
const LICENCIA = '[[licencia]]';

export function versoDelCursor(linea) {
  const verso = versoEn(linea);
  if (!verso) return [];
  const { silabas, va, letra, final, decir, ritmo, licencia, fallos } = verso,
    pide = va && va !== silabas ? ` y va de ${va}` : '';
  return [
    el(
      'div',
      { class: 'verso' },
      el(
        'h3',
        {},
        plural(silabas, 'sílaba', 'sílabas') + pide,
        ritmo ? el('small', {}, ` · ritmo ${ritmo}`) : null,
        letra !== '-' ? el('small', {}, ` · rima ${letra}`) : null,
      ),
      enSilabas(verso),
      decir ? el('p', { class: 'dato' }, `Mide ${va} ${decir}.`) : null,
      POR_QUE_CUENTA_ASI[final] ? el('p', { class: 'dato' }, POR_QUE_CUENTA_ASI[final]) : null,
      ...susRimas(verso),
      el(
        'div',
        { class: 'acciones' },
        el('button', { onclick: () => verEnElPanel('rimas') }, 'Buscar rima'),
        fallos.length
          ? el('button', { title: 'Deja de avisar de este verso', onclick: darLicencia }, 'Va así a propósito')
          : null,
      ),
      licencia ? el('p', { class: 'dato' }, 'Lleva licencia: se sale de la forma a propósito y no avisa.') : null,
    ),
  ];
}

/** «bur·la bur·lan·do»: las que suenan fuerte, en negrita, y con un hueco entre las dos mitades de un verso largo. */
export const enSilabas = ({ golpes, acentos }) =>
  el(
    'p',
    { class: 'silabas' },
    ...golpes.map((golpe, i) =>
      el(acentos.includes(i + 1) ? 'b' : 'span', { title: `Sílaba ${i + 1}`, 'data-n': i + 1 }, golpe),
    ),
  );

const noRima = ({ fallos }) => fallos.some(({ clase }) => clase === 'rima');

/** Los demás versos del poema con la misma letra, si riman de verdad. */
function susRimas(verso) {
  const { linea, letra, poema } = verso,
    esOtro = (otro) => otro.letra === letra && otro.linea !== linea && !noRima(otro),
    otros = letra === '-' ? [] : poema.versos.filter(esOtro);
  if (!otros.length) return [];
  const ultima = (texto) => texto.match(/\p{L}+(?=\P{L}*$)/u)?.[0] ?? texto;
  return [
    el(
      'p',
      { class: 'dato' },
      `${noRima(verso) ? 'Tiene que rimar' : 'Rima'}${poema.asonante ? ' (asonante)' : ''} con `,
      ...otros.flatMap((otro, i) => [
        i ? ', ' : '',
        el(
          'button',
          { class: 'ir', title: otro.texto, onclick: () => irAlSitio({ fichero: 'md', linea: otro.linea }) },
          ultima(otro.texto),
        ),
      ]),
    ),
  ];
}

/** El verso del cursor deja de avisar: se sale de la forma a propósito. */
export function darLicencia() {
  const { value: texto, selectionStart: cursor } = area(),
    fin = finDeLinea(texto, cursor);
  if (versoEn(lineaDelCursor())?.licencia) return;
  poner(fin, fin, ' ' + LICENCIA);
}
