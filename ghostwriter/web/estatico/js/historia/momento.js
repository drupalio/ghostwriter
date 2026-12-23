/**
 * Cómo están las cosas en un momento de la historia. Un momento es la posición de una escena en orden cronológico:
 * -1 es antes de la primera.
 */

import { estado } from '../base/estado.js';

export const pos = (escena) => (escena == null ? -1 : estado.historia.orden.indexOf(escena));

/** Lo que ya ha pasado en ese momento, en orden. */
export const hasta = (cosas, momento) =>
  cosas
    .filter((cosa) => pos(cosa.escena) <= momento)
    .sort((una, otra) => pos(una.escena) - pos(otra.escena) || una.linea - otra.linea);

/** { afecto, confianza } de una persona hacia otra, o null si no se ha dicho nada. */
export function vinculoEn(de, a, momento) {
  const suyos = estado.historia.vinculos.filter((vinculo) => vinculo.a === de && vinculo.b === a),
    ultimo = {};
  for (const vinculo of hasta(suyos, momento))
    for (const escala of ['afecto', 'confianza']) if (vinculo[escala] != null) ultimo[escala] = vinculo[escala];
  return Object.keys(ultimo).length ? ultimo : null;
}

/** Los rasgos de la psique de una persona. `vencido`: ya lo ha superado. */
export function psiqueEn(persona, momento) {
  const rasgos = estado.historia.psique.filter((rasgo) => rasgo.quien === persona),
    superados = hasta(estado.historia.giros, momento).filter(
      (giro) => giro.verbo === 'supera' && giro.quien === persona,
    );
  return hasta(rasgos, momento).map((rasgo) => ({
    ...rasgo,
    vencido: superados.some((giro) => giro.tipo === rasgo.tipo && giro.texto === rasgo.texto),
  }));
}

export function decirVinculo({ afecto, confianza }) {
  const { escalas } = estado.historia;
  return [
    afecto != null ? escalas.afecto[afecto] : null,
    confianza != null ? `confianza ${escalas.confianza[confianza]}` : null,
  ]
    .filter(Boolean)
    .join(', ');
}

/** Lo que predice una regla del mundo: «Marta: se queda sin voz». */
export const decirPrediccion = ({ quien, suceso }) => (quien ? quien + ': ' : '') + estado.historia.posibles[suceso];
