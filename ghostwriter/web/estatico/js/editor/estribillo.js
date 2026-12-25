/**
 * El estribillo de una canción se escribe una vez, debajo de [Estribillo], y donde se repite basta con esa línea. Aquí, el
 * botón que la pone y cómo se ve en la vista previa. Lo mismo, al exportar: ghostwriter/manuscrito/estribillo.py.
 */

import { area, poner, seleccionar } from './area.js';
import { dondeEstaElCursor } from './lineas.js';

const ETIQUETA = /^\s*\[\s*(estribillo|coro|estrofa|puente|intro|introducci[oó]n|final)(?:\s+\d+)?\s*\]\s*$/i,
  SE_REPITE = /^(estribillo|coro)$/i,
  EMPIEZA_OTRA = /^\s*(#|\*\*[^*\s]+\.\*\*)/, // un título, o el número de otra canción
  NUMERO = /^\s*\*\*[^*\s]+\.\*\*\s*/,
  DE_SERIE = '[Estribillo]';

/** El texto como lo lee quien no lo está escribiendo: sin etiquetas y con el estribillo entero cada vez. */
export const conEstribillos = (texto) => porCanciones(texto.split('\n')).map(unaCancion).join('\n');

function porCanciones(lineas) {
  const canciones = [[]];
  for (const linea of lineas) {
    if (EMPIEZA_OTRA.test(linea)) canciones.push([]);
    canciones.at(-1).push(linea);
  }
  return canciones;
}

function unaCancion(lineas) {
  const numero = lineas[0]?.match(NUMERO)?.[0] ?? '',
    suyas = lineas.length ? [lineas[0].slice(numero.length), ...lineas.slice(1)] : [];
  if (!suyas.some((linea) => ETIQUETA.test(linea))) return lineas.join('\n');
  const estrofas = lasEstrofas(suyas),
    suyo = elSuyo(estrofas),
    salida = [];
  let yaHaSalido = false;
  for (const { repite, versos } of estrofas) {
    const esElSuelto = yaHaSalido && versos === suyo;
    yaHaSalido = repite && !versos.length;
    if (esElSuelto) continue;
    if (repite) salida.push((versos.length ? versos : (suyo ?? [])).map(enCursiva));
    else salida.push(versos);
  }
  const estribada = salida.filter((versos) => versos.length).map((versos) => versos.join('\n'));
  return `${numero}${estribada.join('\n\n')}\n`;
}

/** [{ repite: si lleva la etiqueta de lo que se repite, versos }] */
function lasEstrofas(lineas) {
  const estrofas = [];
  let nueva = true;
  for (const linea of lineas) {
    const etiqueta = linea.match(ETIQUETA);
    if (etiqueta) estrofas.push({ repite: SE_REPITE.test(etiqueta[1]), versos: [] });
    else if (linea.trim()) {
      if (nueva) estrofas.push({ repite: false, versos: [] });
      estrofas.at(-1).versos.push(linea.trim());
    }
    nueva = !linea.trim();
  }
  return estrofas;
}

/** Los versos del primero que está escrito; si debajo de la etiqueta hay un renglón en blanco, los que vienen detrás. */
function elSuyo(estrofas) {
  const escrito = estrofas.find(({ repite, versos }) => repite && versos.length);
  return (escrito ?? estrofas.find(({ versos }, i) => versos.length && estrofas[i - 1]?.repite))?.versos;
}

const enCursiva = (verso) => (verso.includes('*') ? verso : `*${verso}*`);

/** El botón: la primera vez, la estrofa del cursor pasa a ser el estribillo; después, dice que ahí se repite. */
export function ponerEstribillo() {
  const { texto, posicion } = dondeEstaElCursor(),
    estrofa = estrofaDe(texto, posicion);
  if (!yaTiene(texto, posicion)) {
    poner(estrofa.desde, estrofa.desde, `${DE_SERIE}\n`);
    return seleccionar(posicion + DE_SERIE.length + 1);
  }
  const loQueVa = estrofa.vacia ? DE_SERIE : `\n\n${DE_SERIE}`;
  poner(estrofa.hasta, estrofa.hasta, loQueVa);
  seleccionar(estrofa.hasta + loQueVa.length);
  area().focus();
}

/** Dónde empieza y acaba la estrofa del cursor, sin el número de la canción. */
function estrofaDe(texto, posicion) {
  const antes = texto.slice(0, posicion).split('\n'),
    detras = texto.slice(posicion).split('\n'),
    arriba = antes.findLastIndex((linea, i) => i < antes.length - 1 && (!linea.trim() || linea.startsWith('#'))),
    abajo = detras.findIndex((linea, i) => i > 0 && !linea.trim()),
    desde = antes.slice(0, arriba + 1).reduce((van, linea) => van + linea.length + 1, 0),
    hasta = posicion + detras.slice(0, abajo < 0 ? detras.length : abajo).join('\n').length,
    vacia = !(antes.at(-1) + detras[0]).trim(),
    numero = texto.slice(desde).match(/^\s*\*\*[^*\s]+\.\*\*[ \t]*/)?.[0].length ?? 0;
  return vacia ? { desde: posicion, hasta: posicion, vacia } : { desde: desde + numero, hasta, vacia };
}

function yaTiene(texto, posicion) {
  let van = 0;
  for (const cancion of porCanciones(texto.split('\n'))) {
    van += cancion.reduce((largo, linea) => largo + linea.length + 1, 0);
    if (posicion < van || van > texto.length) return cancion.some((linea) => esEstribillo(linea.replace(NUMERO, '')));
  }
  return false;
}

const esEstribillo = (linea) => SE_REPITE.test(linea.match(ETIQUETA)?.[1] ?? '');
