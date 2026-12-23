/**
 * Dónde va cada caja del flujo y por dónde pasa cada flecha. Solo cuentas: no toca la página.
 *
 * Las cajas van en filas, de arriba abajo (dibujo/capas.js). Una flecha se parte en tramos, uno por cada hueco entre dos
 * filas que cruza: baja recta, corre en horizontal por un carril del hueco y vuelve a bajar.
 */

import { claveDe, esHueco, ponerEnCapas } from '../dibujo/capas.js';
import { partirTexto } from '../dibujo/texto.js';

export const ANCHO_DE_NODO = 184;
const ANCHO_DE_HUECO = 10;
const ENTRE_CARRILES = 9;
const RENGLON = 16;

/**
 * Devuelve:
 *   cajas               los nodos con su sitio: centro, arriba, alto, y su texto ya partido
 *   trazos              por cada flecha, { flecha, tramos, sube }
 *   huecos              por cada hueco entre filas, { techo, suelo }
 *   izquierda, derecha  hasta dónde llegan las cajas
 *   ancho, alto         de todo el dibujo
 */
export function hacerPlano(nodos, flechas, orden) {
  const capas = ponerEnCapas(
      nodos.map((nodo) => nodo.id),
      flechas.map(({ de, a }) => [de, a]),
      orden.map((escena) => 'e:' + escena),
    ),
    centro = centrar(capas),
    cajas = Object.fromEntries(nodos.map((nodo) => [nodo.id, { ...nodo, ...medir(nodo), centro: centro[nodo.id] }])),
    bordes = Object.entries(centro).flatMap(([nodo, x]) => {
      const mitad = (cajas[nodo] ? ANCHO_DE_NODO : ANCHO_DE_HUECO) / 2;
      return [x - mitad, x + mitad];
    }),
    izquierda = Math.min(...bordes),
    derecha = Math.max(...bordes),
    { trazos, vueltas } = partirEnTramos(flechas, capas, derecha),
    tramos = trazos.flatMap((trazo) => trazo.tramos);
  repartirPuertos(tramos, centro, cajas);
  const carriles = Array.from({ length: capas.filas.length + 1 }, (_, hueco) =>
      repartirCarriles(tramos.filter((tramo) => tramo.hueco === hueco)),
    ),
    { huecos, alto } = apilarFilas(capas.filas, cajas, carriles);
  return {
    cajas,
    trazos,
    huecos,
    izquierda,
    derecha,
    ancho: derecha - izquierda + (vueltas ? 26 + 12 * vueltas : 8) + 8,
    alto,
  };
}

// Las cajas

const CON_DOS_RENGLONES = ['escena', 'giro', 'trasfondo'];

function medir(nodo) {
  const renglones = partirTexto(nodo.texto, 25, CON_DOS_RENGLONES.includes(nodo.tipo) ? 2 : 4),
    rotulo = rotuloDe(nodo),
    { giros = [] } = nodo,
    giro = giros.length ? partirTexto(giros[0], 27, 1)[0] + (giros.length > 1 ? ` +${giros.length - 1}` : '') : '';
  return { renglones, rotulo, giro, alto: 14 + renglones.length * RENGLON + (rotulo ? 14 : 0) + (giro ? 15 : 0) };
}

function rotuloDe({ id, tipo, escena, camino }) {
  if (tipo === 'trasfondo') return 'Antes del libro';
  if (escena && id.startsWith('e')) return 'Escena ' + escena;
  return camino?.clase === 'ia' ? 'Idea de la IA' : '';
}

const PASADAS = 14;

/** El centro de cada nodo y de cada hueco: en medio de los que une, sin pisar a sus vecinos de fila. */
function centrar({ filas, tramos }) {
  const centro = {},
    deArriba = {},
    deAbajo = {};
  for (const [de, a] of tramos) {
    (deAbajo[de] ??= []).push(a);
    (deArriba[a] ??= []).push(de);
  }
  const ancho = (nodo) => (esHueco(nodo) ? ANCHO_DE_HUECO : ANCHO_DE_NODO),
    distancia = (uno, otro) => (ancho(uno) + ancho(otro)) / 2 + (esHueco(uno) || esHueco(otro) ? 16 : 26);
  for (const fila of filas) {
    let x = 0;
    fila.forEach((nodo, i) => {
      if (i) x += distancia(fila[i - 1], nodo);
      centro[nodo] = x;
    });
    for (const nodo of fila) centro[nodo] -= x / 2;
  }
  const acercar = (fila, vecinos) => {
    const quiere = fila.map((nodo) => mediana((vecinos[nodo] || []).map((vecino) => centro[vecino])) ?? centro[nodo]),
      haciaLaDerecha = [...quiere],
      haciaLaIzquierda = [...quiere];
    for (let i = 1; i < fila.length; i++)
      haciaLaDerecha[i] = Math.max(haciaLaDerecha[i], haciaLaDerecha[i - 1] + distancia(fila[i - 1], fila[i]));
    for (let i = fila.length - 2; i >= 0; i--)
      haciaLaIzquierda[i] = Math.min(haciaLaIzquierda[i], haciaLaIzquierda[i + 1] - distancia(fila[i], fila[i + 1]));
    fila.forEach((nodo, i) => (centro[nodo] = (haciaLaDerecha[i] + haciaLaIzquierda[i]) / 2));
  };
  const bajando = () => {
    for (let i = 1; i < filas.length; i++) acercar(filas[i], deArriba);
  };
  const subiendo = () => {
    for (let i = filas.length - 2; i >= 0; i--) acercar(filas[i], deAbajo);
  };
  for (let pasada = 0; pasada < PASADAS; pasada++) {
    bajando();
    subiendo();
  }
  bajando();
  return centro;
}

function mediana(numeros) {
  if (!numeros.length) return null;
  const enOrden = [...numeros].sort((uno, otro) => uno - otro),
    medio = enOrden.length >> 1;
  return enOrden.length % 2 ? enOrden[medio] : (enOrden[medio - 1] + enOrden[medio]) / 2;
}

/** De arriba abajo: cada fila, tan alta como su caja más alta, y debajo sitio para los carriles de su hueco. */
function apilarFilas(filas, cajas, carriles) {
  const huecos = [{ techo: 4 }];
  let y = carriles[0] ? 20 + carriles[0] * ENTRE_CARRILES : 4;
  filas.forEach((fila, i) => {
    const suyas = fila.map((nodo) => cajas[nodo]).filter(Boolean),
      alto = Math.max(0, ...suyas.map((caja) => caja.alto));
    huecos[i].suelo = y;
    for (const caja of suyas) caja.arriba = y + (alto - caja.alto) / 2;
    y += alto;
    huecos.push({ techo: y });
    y += 30 + carriles[i + 1] * ENTRE_CARRILES + 10;
  });
  const ultimo = huecos.at(-1),
    alto = ultimo.techo + (carriles.at(-1) ? 24 + carriles.at(-1) * ENTRE_CARRILES : 8);
  ultimo.suelo = alto;
  return { huecos, alto };
}

// Las flechas

/**
 * Los tramos de cada flecha: { hueco, de, a, sale, entra }. `sale` y `entra` son la x en la que empieza y acaba.
 * Una flecha que sube da la vuelta por la derecha de todo: su primer tramo no tiene `a` y el segundo no tiene `de`.
 */
function partirEnTramos(flechas, { filaDe, huecos }, derecha) {
  let vueltas = 0;
  const trazos = flechas.map((flecha) => {
    const { de, a } = flecha,
      sube = filaDe[de] >= filaDe[a];
    if (sube) {
      const fuera = derecha + 18 + 12 * vueltas++;
      return {
        flecha,
        sube,
        tramos: [
          { hueco: filaDe[de] + 1, de, entra: fuera },
          { hueco: filaDe[a], sale: fuera, a },
        ],
      };
    }
    const paradas = [de, ...(huecos[claveDe(de, a)] || []), a];
    return {
      flecha,
      sube,
      tramos: paradas.slice(1).map((parada, i) => ({ hueco: filaDe[de] + i + 1, de: paradas[i], a: parada })),
    };
  });
  return { trazos, vueltas };
}

/** Las flechas que salen de una caja, o llegan a ella, se reparten su ancho en el orden de adonde van. */
function repartirPuertos(tramos, centro, cajas) {
  const porExtremo = (extremo) => {
    const suyos = {};
    for (const tramo of tramos) if (tramo[extremo]) (suyos[tramo[extremo]] ??= []).push(tramo);
    return suyos;
  };
  const repartir = (suyos, otroExtremo, x) => {
    const lejos = (tramo) => (tramo[otroExtremo] ? centro[tramo[otroExtremo]] : 1e6);
    for (const [nodo, losSuyos] of Object.entries(suyos)) {
      const entreDos = cajas[nodo] ? Math.min(30, (ANCHO_DE_NODO - 36) / losSuyos.length) : 0;
      losSuyos
        .sort((uno, otro) => lejos(uno) - lejos(otro))
        .forEach((tramo, i) => (tramo[x] = centro[nodo] + (i - (losSuyos.length - 1) / 2) * entreDos));
    }
  };
  const salen = porExtremo('de'),
    llegan = porExtremo('a');
  repartir(salen, 'a', 'sale');
  repartir(llegan, 'de', 'entra');
  // si una caja solo tiene una flecha, la recibe donde venga: así baja recta
  const dentroDe = (nodo, x) => {
    if (!cajas[nodo]) return centro[nodo];
    const desde = centro[nodo] - ANCHO_DE_NODO / 2 + 14,
      hasta = centro[nodo] + ANCHO_DE_NODO / 2 - 14;
    return Math.max(desde, Math.min(hasta, x));
  };
  for (const tramo of tramos) {
    if (!tramo.de || !tramo.a) continue;
    if (llegan[tramo.a].length === 1) tramo.entra = dentroDe(tramo.a, tramo.sale);
    else if (salen[tramo.de].length === 1) tramo.sale = dentroDe(tramo.de, tramo.entra);
  }
}

/** Los tramos que corren en horizontal por el mismo hueco van en carriles distintos si se pisan. Dice cuántos hacen falta. */
function repartirCarriles(tramos) {
  const ocupadoHasta = [],
    izquierda = (tramo) => Math.min(tramo.sale, tramo.entra),
    enHorizontal = tramos.filter((tramo) => !bajaRecto(tramo)).sort((uno, otro) => izquierda(uno) - izquierda(otro));
  for (const tramo of enHorizontal) {
    const libre = ocupadoHasta.findIndex((x) => x + 8 < izquierda(tramo));
    tramo.carril = libre < 0 ? ocupadoHasta.length : libre;
    ocupadoHasta[tramo.carril] = Math.max(tramo.sale, tramo.entra);
  }
  return ocupadoHasta.length;
}

export const bajaRecto = (tramo) => Math.abs(tramo.sale - tramo.entra) <= 1;

/** A qué altura corre en horizontal. */
export const alturaDeCarril = ({ hueco, carril = 0 }, huecos) => huecos[hueco].techo + 13 + carril * ENTRE_CARRILES;
