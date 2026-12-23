/**
 * Coloca los nodos de un grafo en filas, de arriba abajo: cada uno, por debajo de los que llevan a él.
 *
 * Una flecha que salta filas reserva un hueco en cada una, para no cruzar cajas. Un hueco es un nodo inventado cuyo
 * nombre empieza por un salto de línea (esHueco).
 *
 *   nodos    identificadores
 *   flechas  [de, a]
 *   enOrden  nodos que no pueden quedar por encima del anterior (las escenas, en el orden del libro)
 *
 * Devuelve:
 *   filas   los nodos y huecos de cada fila, de izquierda a derecha
 *   filaDe  en qué fila está cada nodo
 *   huecos  por qué huecos pasa cada flecha; la clave la da claveDe(de, a)
 *   tramos  [de, a] entre filas seguidas, contando los huecos
 */
export function ponerEnCapas(nodos, flechas, enOrden = []) {
  const hacia = sinVueltas(nodos, flechas),
    filaDe = repartirEnFilas(nodos, hacia, enOrden),
    filas = [];
  for (const nodo of nodos) (filas[filaDe[nodo]] ??= []).push(nodo);
  for (let i = 0; i < filas.length; i++) filas[i] ??= [];
  const { huecos, tramos } = abrirHuecos(hacia, filaDe, filas);
  descruzar(filas, tramos, enOrden);
  return { filas, filaDe, huecos, tramos };
}

export const claveDe = (de, a) => de + '\n' + a;
export const esHueco = (nodo) => nodo[0] === '\n';

/** Las flechas que bajan: sin las que cerrarían un círculo. */
function sinVueltas(nodos, flechas) {
  const EN_CAMINO = 1,
    VISTO = 2,
    estadoDe = {},
    bajan = [];
  const recorrer = (nodo) => {
    estadoDe[nodo] = EN_CAMINO;
    for (const flecha of flechas) {
      const [de, a] = flecha;
      if (de !== nodo || estadoDe[a] === EN_CAMINO) continue;
      bajan.push(flecha);
      if (!estadoDe[a]) recorrer(a);
    }
    estadoDe[nodo] = VISTO;
  };
  const sinCausa = nodos.filter((nodo) => !flechas.some(([, a]) => a === nodo));
  for (const nodo of [...sinCausa, ...nodos]) if (!estadoDe[nodo]) recorrer(nodo);
  return bajan;
}

function repartirEnFilas(nodos, flechas, enOrden) {
  const filaDe = Object.fromEntries(nodos.map((nodo) => [nodo, 0]));
  let cambia = true;
  const bajarHasta = (nodo, fila) => {
    if (filaDe[nodo] >= fila) return;
    filaDe[nodo] = fila;
    cambia = true;
  };
  for (let i = 0; cambia && i < nodos.length * 2; i++) {
    cambia = false;
    for (const [de, a] of flechas) bajarHasta(a, filaDe[de] + 1);
    for (let k = 1; k < enOrden.length; k++) bajarHasta(enOrden[k], filaDe[enOrden[k - 1]]);
  }
  // lo que nadie provoca, justo encima de lo primero que provoca
  for (const nodo of nodos) {
    const efectos = flechas.filter(([de]) => de === nodo).map(([, a]) => filaDe[a]);
    if (efectos.length && !flechas.some(([, a]) => a === nodo)) filaDe[nodo] = Math.min(...efectos) - 1;
  }
  return filaDe;
}

function abrirHuecos(flechas, filaDe, filas) {
  const huecos = {},
    tramos = [];
  for (const [de, a] of flechas) {
    const clave = claveDe(de, a);
    if (huecos[clave]) continue;
    huecos[clave] = [];
    let anterior = de;
    for (let i = filaDe[de] + 1; i < filaDe[a]; i++) {
      const hueco = `\n${clave}\n${i}`;
      filas[i].push(hueco);
      huecos[clave].push(hueco);
      tramos.push([anterior, hueco]);
      anterior = hueco;
    }
    tramos.push([anterior, a]);
  }
  return { huecos, tramos };
}

const PASADAS = 6;

/** Ordena cada fila según dónde están sus vecinos de la fila de al lado, de abajo arriba y al revés, unas cuantas veces. */
function descruzar(filas, tramos, enOrden) {
  const lugarEnOrden = Object.fromEntries(enOrden.map((nodo, i) => [nodo, i]));
  const ordenar = (fila, vecina, elVecinoEs, elNodoEs) => {
    const peso = new Map(
      fila.map((nodo, i) => {
        const vecinos = tramos
          .filter((tramo) => tramo[elNodoEs] === nodo)
          .map((tramo) => vecina.indexOf(tramo[elVecinoEs]))
          .filter((lugar) => lugar >= 0);
        if (!vecinos.length) return [nodo, (i + 0.5) / fila.length];
        return [nodo, vecinos.reduce((suma, lugar) => suma + lugar) / vecinos.length / vecina.length];
      }),
    );
    fila.sort((uno, otro) => peso.get(uno) - peso.get(otro));
    // los que tienen orden fijo se reparten los sitios que les han tocado, de izquierda a derecha
    const sitios = [...fila.keys()].filter((i) => fila[i] in lugarEnOrden),
      ordenados = sitios.map((i) => fila[i]).sort((uno, otro) => lugarEnOrden[uno] - lugarEnOrden[otro]);
    ordenados.forEach((nodo, i) => (fila[sitios[i]] = nodo));
  };
  for (let pasada = 0; pasada < PASADAS; pasada++) {
    for (let i = 1; i < filas.length; i++) ordenar(filas[i], filas[i - 1], 0, 1);
    for (let i = filas.length - 2; i >= 0; i--) ordenar(filas[i], filas[i + 1], 1, 0);
  }
}
