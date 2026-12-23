/** La columna de la derecha de las Reglas: qué viene ahora o, con una caja elegida, qué pasaría si ocurriera. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { ir } from '../historia/ir.js';
import { decirPrediccion } from '../historia/momento.js';
import { EFECTOS, ocurreEn, reglaNueva } from './nueva.js';
import { sugerencias } from './sugerencias.js';

/** Sin nada elegido. `elegir`: qué hacer al pulsar un suceso. */
export function queViene({ predicciones, activos }, momento, elegir) {
  const { hechos } = estado.historia,
    hayPredicciones = predicciones.length > 0,
    deSeguridad = (seguro) =>
      predicciones
        .filter((prediccion) => prediccion.seguro === seguro)
        .map((prediccion) => {
          const { escena } = hechos.find((hecho) => hecho.linea === prediccion.linea),
            lejos = prediccion.paso > 1 ? `, a ${prediccion.paso} pasos` : '';
          return renglon(decirPrediccion(prediccion), `Desde la escena ${escena}${lejos}`, () =>
            elegir(prediccion.suceso),
          );
        });
  return [
    el('h1', {}, 'Qué viene ahora'),
    el('p', { class: 'dato', style: 'margin:0' }, 'Lo que tus reglas predicen en este momento de la historia.'),
    ...lista('Debería pasar', deSeguridad(true)),
    ...lista('Podría pasar', deSeguridad(false)),
    ...(hayPredicciones
      ? []
      : [
          el(
            'p',
            { style: 'margin-top:16px' },
            hechos.some((hecho) => hecho.verbo === 'ocurre')
              ? 'Nada pendiente: todo lo que tenía que pasar ha pasado.'
              : 'Marca en alguna escena que ocurre un suceso para ver sus consecuencias.',
          ),
        ]),
    ...sugerencias(momento),
    ...lista(
      'Ya ha pasado',
      activos.map((activo) => renglon(decirPrediccion(activo), `Escena ${activo.escena}`, () => ir(activo.escena))),
    ),
  ];
}

/** Con una caja elegida (estado.caso). */
export function siOcurriera({ pasaria, impediria, faltaria }, activos, elegir) {
  const { posibles, escenas, hechos, reglas } = estado.historia,
    { caso } = estado,
    hayConsecuencias = pasaria.size || impediria.length || faltaria.length;
  const consecuencias = (seguro) =>
    [...pasaria]
      .filter(([, como]) => como.seguro === seguro)
      .sort(([, uno], [, otro]) => uno.paso - otro.paso)
      .map(([suceso, { paso }]) =>
        renglon(posibles[suceso], paso > 1 ? `A ${paso} pasos` : 'De inmediato', () => elegir(suceso)),
      );
  const loQueFalta = ({ causas, suceso }) =>
    causas
      .filter((causa) => causa !== caso && !activos.has(causa))
      .map((causa) => posibles[causa])
      .join(' y ') + ` → ${posibles[suceso]}`;
  return [
    el('h1', {}, posibles[caso]),
    el(
      'p',
      { class: 'dato', style: 'margin:0' },
      activos.has(caso) ? 'Ya ha pasado. Si volviera a pasar:' : 'Si ocurriera en este momento:',
    ),
    ...lista('Pasaría', consecuencias(true)),
    ...lista('Podría pasar', consecuencias(false)),
    ...lista(
      'Impediría',
      impediria.map(({ suceso }) => renglon(posibles[suceso], '', () => elegir(suceso))),
    ),
    ...lista(
      'Solo si además…',
      faltaria.map((regla) => renglon(loQueFalta(regla), '', () => elegir(regla.suceso))),
    ),
    ...(hayConsecuencias ? [] : [el('p', { style: 'margin-top:16px' }, 'No tendría consecuencias según tus reglas.')]),
    el(
      'div',
      { class: 'acciones' },
      escenas.length ? el('button', { class: 'fuerte', onclick: () => ocurreEn(caso) }, 'Ocurre en una escena…') : null,
      el('button', { onclick: () => reglaNueva(caso) }, 'Añadir consecuencia…'),
    ),
    ...lista(
      'Ocurre en',
      hechos
        .filter(({ verbo, args }) => ['ocurre', 'evita'].includes(verbo) && args[0] === caso)
        .map(({ escena, linea, frase }) => renglon(`Escena ${escena}`, frase, () => ir(escena, linea))),
    ),
    ...lista(
      'Sus reglas',
      reglas
        .filter(({ causas, suceso }) => causas.includes(caso) || suceso === caso)
        .map(({ causas, efecto, suceso, porque, linea }) => {
          const si = causas.map((causa) => posibles[causa]).join(' y ');
          return renglon(`Si ${si}, ${EFECTOS[efecto]}: ${posibles[suceso]}`, porque || '', () => ir(null, linea));
        }),
    ),
  ];
}

const lista = (titulo, renglones) => (renglones.length ? [el('h2', {}, titulo), el('ul', {}, ...renglones)] : []);

const renglon = (texto, nota, alPulsar) =>
  el('li', {}, el('button', { onclick: alPulsar }, texto), nota ? el('small', {}, nota) : null);
