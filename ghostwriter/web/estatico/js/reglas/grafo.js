/** El dibujo de las reglas: una caja por suceso y una flecha por regla, de arriba abajo. */

import { elSvg } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { claveDe, esHueco, ponerEnCapas } from '../dibujo/capas.js';
import { partirTexto } from '../dibujo/texto.js';

const ANCHO_DE_CAJA = 190;
const ALTO_DE_CAJA = 58;
const ENTRE_FILAS = 132;
const MARGEN = 8;

/**
 *   ahora     lo que ha pasado y lo que se predice en el momento elegido
 *   activos   los sucesos que ya han pasado
 *   supuesto  lo que pasaría si ocurriera la caja elegida (suponer), o null
 *   elegir    qué hacer al pulsar una caja; recibe su suceso, o null para soltarla
 */
export function grafoDeReglas({ ahora, activos, supuesto, elegir }) {
  const plano = colocar(),
    { ancho, alto } = plano,
    svg = elSvg('svg', {
      viewBox: `0 0 ${ancho} ${alto}`,
      style: `width:${ancho}px;max-width:max(100%,${Math.round(ancho * 0.6)}px);height:auto;margin:16px auto 0`,
      role: 'group',
      'aria-label': 'Grafo de reglas',
    });
  for (const regla of estado.historia.reglas) svg.append(dibujarRegla(regla, plano, supuesto));
  for (const suceso of Object.keys(estado.historia.posibles)) {
    const comoVa = supuesto ? comoIria(suceso, supuesto, activos) : comoEsta(suceso, ahora, activos);
    svg.append(caja(suceso, plano.lugar[suceso], comoVa, elegir));
  }
  return svg;
}

/** Dónde va cada caja y cada hueco, y cuánto ocupa todo. */
function colocar() {
  const { posibles, reglas } = estado.historia,
    flechas = reglas.flatMap((regla) => regla.causas.map((causa) => [causa, regla.suceso])),
    { filas, filaDe, huecos } = ponerEnCapas(Object.keys(posibles), flechas),
    ocupa = (nodo) => (esHueco(nodo) ? 36 : ANCHO_DE_CAJA + 26),
    anchos = filas.map((fila) => fila.reduce((suma, nodo) => suma + ocupa(nodo), 0)),
    ancho = Math.max(...anchos),
    lugar = {},
    subeA = (causa, suceso) => filaDe[causa] >= filaDe[suceso],
    haySubidas = flechas.some(([causa, suceso]) => subeA(causa, suceso));
  filas.forEach((fila, i) => {
    let x = (ancho - anchos[i]) / 2;
    const y = MARGEN + i * ENTRE_FILAS;
    for (const nodo of fila) {
      lugar[nodo] = esHueco(nodo) ? [x + 18, y + ALTO_DE_CAJA / 2] : [x + 13, y];
      x += ocupa(nodo);
    }
  });
  return {
    lugar,
    huecos,
    subeA,
    ancho: ancho + (haySubidas ? 70 : 0),
    alto: (filas.length - 1) * ENTRE_FILAS + ALTO_DE_CAJA + 20,
  };
}

// Las reglas

function dibujarRegla(regla, plano, supuesto) {
  const { causas, efecto, suceso, linea } = regla,
    { lugar, huecos, subeA } = plano,
    [x, y] = lugar[suceso],
    leToca = !supuesto || causas.some((causa) => causa === estado.caso || supuesto.pasaria.has(causa)),
    grupo = elSvg(
      'g',
      { class: leToca ? '' : 'apagado' },
      elSvg('title', {}, estado.historia.hechos.find((hecho) => hecho.linea === linea).frase),
    ),
    bajan = causas.filter((causa) => !subeA(causa, suceso)),
    seJuntan = causas.length > 1 && bajan.length === causas.length, // «si esto y esto»: llegan a un mismo punto
    llegada = x + porDondeEntra(regla, plano),
    alturaDeUnion = y - 34;
  for (const causa of causas) {
    if (subeA(causa, suceso)) {
      grupo.append(...flechaQueSube(lugar[causa], lugar[suceso], efecto));
      continue;
    }
    const [desdeX, desdeY] = lugar[causa],
      puntos = [
        [desdeX + ANCHO_DE_CAJA / 2, desdeY + ALTO_DE_CAJA],
        ...huecos[claveDe(causa, suceso)].map((hueco) => lugar[hueco]),
        [llegada, seJuntan ? alturaDeUnion : y - 9],
      ];
    grupo.append(elSvg('path', { d: curvaPor(puntos), class: 'flecha ' + efecto }));
  }
  if (seJuntan)
    grupo.append(
      elSvg('path', { d: `M${llegada} ${alturaDeUnion}V${y - 9}`, class: 'flecha ' + efecto }),
      elSvg('circle', { cx: llegada, cy: alturaDeUnion, r: 9, class: 'fin y ' + efecto }),
      elSvg('text', { x: llegada, y: alturaDeUnion + 4, style: 'fill:var(--sobre);font-size:12px' }, 'y'),
    );
  if (bajan.length) grupo.append(finalHaciaAbajo(llegada, y, efecto));
  return grupo;
}

/** Las reglas que llegan a un suceso se reparten el ancho de su caja, de izquierda a derecha. */
function porDondeEntra(regla, { lugar, subeA }) {
  const { suceso } = regla,
    llegan = estado.historia.reglas
      .filter((otra) => otra.suceso === suceso && otra.causas.some((causa) => !subeA(causa, suceso)))
      .sort((una, otra) => lugar[una.causas[0]][0] - lugar[otra.causas[0]][0]);
  return (ANCHO_DE_CAJA * (llegan.indexOf(regla) + 1)) / (llegan.length + 1);
}

/** Una curva que baja por esos puntos. */
function curvaPor(puntos) {
  let camino = `M${puntos[0]}`;
  for (let i = 1; i < puntos.length; i++) {
    const [[x1, y1], [x2, y2]] = [puntos[i - 1], puntos[i]],
      tiron = (y2 - y1) * 0.5;
    camino += `C${x1} ${y1 + tiron} ${x2} ${y2 - tiron} ${x2},${y2}`;
  }
  return camino;
}

/** La flecha de una regla que cierra un círculo: sale por la derecha y vuelve a entrar por la derecha. */
function flechaQueSube([causaX, causaY], [sucesoX, sucesoY], efecto) {
  const fuera = Math.max(causaX, sucesoX) + ANCHO_DE_CAJA + 46,
    borde = sucesoX + ANCHO_DE_CAJA,
    sale = causaY + ALTO_DE_CAJA / 2,
    entra = sucesoY + ALTO_DE_CAJA / 2;
  return [
    elSvg('path', {
      d: `M${causaX + ANCHO_DE_CAJA} ${sale}C${fuera} ${sale} ${fuera} ${entra} ${borde + 9} ${entra}`,
      class: 'flecha ' + efecto,
    }),
    efecto === 'impide'
      ? elSvg('path', { d: `M${borde + 7} ${entra - 9}v18`, class: 'fin impide' })
      : elSvg('polygon', {
          points: `${borde + 1},${entra} ${borde + 12},${entra - 6} ${borde + 12},${entra + 6}`,
          class: 'fin ' + efecto,
        }),
  ];
}

/** La punta de la flecha; en lo que impide, un tope. */
const finalHaciaAbajo = (x, y, efecto) =>
  efecto === 'impide'
    ? elSvg('path', { d: `M${x - 10} ${y - 7}h20`, class: 'fin impide' })
    : elSvg('polygon', { points: `${x},${y - 1} ${x - 6},${y - 12} ${x + 6},${y - 12}`, class: 'fin ' + efecto });

// Las cajas

/** Sin nada elegido: qué ha pasado y qué debería pasar. */
function comoEsta(suceso, ahora, activos) {
  const predicciones = ahora.predicciones.filter((prediccion) => prediccion.suceso === suceso);
  if (predicciones.length)
    return predicciones.some((prediccion) => prediccion.seguro)
      ? { clase: 'seguro', dice: 'Debería pasar' }
      : { clase: 'quiza', dice: 'Podría pasar' };
  if (!activos.has(suceso)) return { clase: '', dice: '' };
  const quienes = ahora.activos
      .filter((activo) => activo.suceso === suceso && activo.quien)
      .map((activo) => activo.quien),
    sinRepetir = [...new Set(quienes)].join(', ');
  return { clase: 'activo', dice: 'Ha pasado' + (sinRepetir ? `: ${sinRepetir}` : '') };
}

/** Con una caja elegida: qué pasaría si ocurriera. */
function comoIria(suceso, { pasaria, impediria }, activos) {
  const yaHaPasado = activos.has(suceso);
  if (suceso === estado.caso)
    return yaHaPasado ? { clase: 'elegido activo', dice: 'Ya ha pasado' } : { clase: 'elegido', dice: 'Si pasara…' };
  if (pasaria.has(suceso))
    return pasaria.get(suceso).seguro ? { clase: 'seguro', dice: 'Pasaría' } : { clase: 'quiza', dice: 'Podría pasar' };
  if (yaHaPasado) return { clase: 'activo', dice: 'Ya ha pasado' };
  const seImpediria = impediria.some((regla) => regla.suceso === suceso);
  return { clase: seImpediria ? '' : ' apagado', dice: '' };
}

function caja(suceso, [x, y], { clase, dice }, elegir) {
  const frase = estado.historia.posibles[suceso],
    renglones = partirTexto(frase),
    centro = x + ANCHO_DE_CAJA / 2,
    altoDelTexto = renglones.length * 16 + (dice ? 14 : 0),
    arriba = y + (ALTO_DE_CAJA - altoDelTexto) / 2 + 13,
    pulsar = () => elegir(estado.caso === suceso ? null : suceso);
  return elSvg(
    'g',
    {
      class: 'caso ' + clase,
      tabindex: 0,
      role: 'button',
      'aria-pressed': suceso === estado.caso,
      'aria-label': `${frase}${dice ? ', ' + dice : ''}`,
      onclick: pulsar,
      onkeydown: (evento) => {
        if (evento.key !== 'Enter' && evento.key !== ' ') return;
        evento.preventDefault();
        pulsar();
        document.querySelector('.caso.elegido')?.focus();
      },
    },
    elSvg('title', {}, frase),
    elSvg('rect', { x, y, width: ANCHO_DE_CAJA, height: ALTO_DE_CAJA, rx: 8 }),
    ...renglones.map((renglon, i) => elSvg('text', { x: centro, y: arriba + i * 16 }, renglon)),
    ...(dice
      ? [
          elSvg(
            'text',
            { class: 'est', x: centro, y: y + (ALTO_DE_CAJA + altoDelTexto) / 2 - 3 },
            dice.length > 30 ? dice.slice(0, 29) + '…' : dice,
          ),
        ]
      : []),
  );
}
