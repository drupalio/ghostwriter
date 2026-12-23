/** La línea de cada flecha del flujo y dónde se escribe su rótulo, a partir del plano (plano.js). Tampoco toca la página. */

import { alturaDeCarril, bajaRecto } from './plano.js';

/**
 * Por cada flecha: { flecha, linea, punta, verticales, rotulable }.
 *
 *   linea       el atributo d de su <path>
 *   punta       [x, y] de donde acaba
 *   verticales  los trozos que bajan, [x, desde, hasta]: sobre ellos no se escribe
 *   rotulable   dónde empieza y dónde acaba, si tiene sitio para un rótulo
 */
export function trazar({ cajas, trazos, huecos }) {
  const alturas = (tramo, esElUltimo) => {
    const { hueco, de, a } = tramo,
      { techo, suelo } = huecos[hueco],
      desde = cajas[de],
      hacia = cajas[a];
    let empieza = de ? techo : techo + 4,
      acaba = a ? suelo : techo;
    if (desde) empieza = desde.arriba + desde.alto;
    if (hacia) acaba = hacia.arriba - (esElUltimo ? 8 : 0);
    return { empieza, cruza: alturaDeCarril(tramo, huecos), acaba };
  };
  return trazos.map(({ flecha, tramos, sube }) => {
    const pasos = tramos.map((tramo, i) => ({ ...tramo, ...alturas(tramo, i === tramos.length - 1) })),
      ultimo = pasos.at(-1),
      comun = { flecha, punta: [ultimo.entra, ultimo.acaba] };
    if (sube) return { ...comun, linea: porFuera(pasos), verticales: [], rotulable: null };
    return {
      ...comun,
      linea: `M${pasos[0].sale} ${pasos[0].empieza}` + pasos.map(bajar).join(''),
      verticales: pasos.flatMap(({ sale, entra, empieza, cruza, acaba }) => [
        [sale, empieza, cruza],
        [entra, cruza, acaba],
      ]),
      rotulable: { arriba: [pasos[0].sale, pasos[0].empieza], abajo: [ultimo.entra, ultimo.acaba] },
    };
  });
}

/** Baja, corre en horizontal hasta su sitio y vuelve a bajar, con las esquinas redondas. */
function bajar(paso) {
  const { sale, entra, cruza, acaba } = paso;
  if (bajaRecto(paso)) return `V${acaba}`;
  const radio = Math.min(6, Math.abs(entra - sale) / 2),
    lado = Math.sign(entra - sale) * radio,
    haciaAbajo = cruza + (acaba > cruza ? radio : -radio);
  return (
    `V${cruza - radio}Q${sale} ${cruza} ${sale + lado} ${cruza}` +
    `H${entra - lado}Q${entra} ${cruza} ${entra} ${haciaAbajo}V${acaba}`
  );
}

/** Una flecha que sube: sale por debajo de su caja, da la vuelta por la derecha de todo y entra por arriba. */
function porFuera([ida, vuelta]) {
  const sale = `M${ida.sale} ${ida.empieza}V${ida.cruza - 6}Q${ida.sale} ${ida.cruza} ${ida.sale + 6} ${ida.cruza}`,
    sube = `H${ida.entra - 6}Q${ida.entra} ${ida.cruza} ${ida.entra} ${ida.cruza - 6}`,
    vuelve = `V${vuelta.cruza + 6}Q${vuelta.sale} ${vuelta.cruza} ${vuelta.sale - 6} ${vuelta.cruza}`,
    entra = `H${vuelta.entra + 6}Q${vuelta.entra} ${vuelta.cruza} ${vuelta.entra} ${vuelta.cruza + 6}V${vuelta.acaba}`;
  return sale + sube + vuelve + entra;
}

const ANCHO_DE_LETRA = 5.9;

/**
 * Dónde se escribe el rótulo de cada flecha: a un lado de donde acaba o de donde empieza, donde menos líneas pise.
 * Si no hay ningún sitio limpio, se queda sin rótulo.
 */
export function colocarRotulos(trazadas, { izquierda, derecha }, seVe) {
  const puestos = [];
  for (const { flecha, rotulable } of trazadas) {
    if (!flecha.texto || !rotulable || !seVe(flecha)) continue;
    const ancho = flecha.texto.length * ANCHO_DE_LETRA,
      { arriba, abajo } = rotulable,
      sitios = [
        [abajo[0] + 6, abajo[1] - 6],
        [abajo[0] - 6 - ancho, abajo[1] - 6],
        [arriba[0] + 6, arriba[1] + 13],
        [arriba[0] - 6 - ancho, arriba[1] + 13],
      ];
    const estorbos = ([x, y]) => {
      const pisaOtro = puestos.some(
          (otro) => x < otro.x + otro.ancho + 4 && x + ancho + 4 > otro.x && Math.abs(y - otro.y) < 12,
        ),
        seSale = x < izquierda - 6 || x + ancho > derecha + 16;
      if (pisaOtro || seSale) return Infinity;
      return trazadas
        .filter((otra) => otra.flecha !== flecha)
        .flatMap((otra) => otra.verticales)
        .filter(
          ([lineaX, desde, hasta]) =>
            lineaX > x - 3 && lineaX < x + ancho + 3 && Math.min(desde, hasta) < y && Math.max(desde, hasta) > y - 10,
        ).length;
    };
    const cuantos = sitios.map(estorbos),
      menos = Math.min(...cuantos);
    if (menos >= 2) continue;
    const [x, y] = sitios[cuantos.indexOf(menos)];
    puestos.push({ flecha, x, y, ancho });
  }
  return puestos;
}
