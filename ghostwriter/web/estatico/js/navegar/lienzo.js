/** Lo que se ve del dibujo del Grafo: acercar, alejar, encajar, moverlo y arrastrar sus puntos. */

import { $, puntoEnSvg } from '../base/dom.js';

let puesto = null, // el dibujo que hay: { puntos, ancho, alto, recolocar }
  caja = null; // el trozo que se ve: { x, y, ancho, alto }

/** `dibujo`: null si no hay nada que ver. */
export function ponerEnLienzo(dibujo) {
  puesto = dibujo;
  if (dibujo) encajar();
}

export const recolocar = () => puesto?.recolocar();

function ver(trozo) {
  caja = trozo;
  $('nv-svg').setAttribute('viewBox', `${caja.x} ${caja.y} ${caja.ancho} ${caja.alto}`);
}

/** Que se vea todo, con sitio a la derecha para los nombres. */
export function encajar() {
  if (!puesto) return;
  const { puntos, ancho, alto } = puesto,
    xs = puntos.map((punto) => punto.x),
    ys = puntos.map((punto) => punto.y),
    [izquierda, derecha] = [Math.min(...xs), Math.max(...xs)],
    [arriba, abajo] = [Math.min(...ys), Math.max(...ys)],
    hacenFalta = [Math.max(derecha - izquierda + 260, 200) / ancho, Math.max(abajo - arriba + 120, 200) / alto],
    escala = Math.max(...hacenFalta, 0.9);
  ver({
    ancho: ancho * escala,
    alto: alto * escala,
    x: (izquierda + derecha) / 2 + 60 - (ancho * escala) / 2,
    y: (arriba + abajo) / 2 - (alto * escala) / 2,
  });
}

/** `factor` menor que 1 acerca. Se queda quieto el punto dado o, si no lo hay, el centro. */
export function acercar(factor, fijo) {
  if (!caja) return;
  const { x, y } = fijo || { x: caja.x + caja.ancho / 2, y: caja.y + caja.alto / 2 };
  ver({
    x: x - (x - caja.x) * factor,
    y: y - (y - caja.y) * factor,
    ancho: caja.ancho * factor,
    alto: caja.alto * factor,
  });
}

export function acercarConLaRueda(evento) {
  evento.preventDefault();
  acercar(evento.deltaY > 0 ? 1.12 : 0.89, puntoEnSvg($('nv-svg'), evento));
}

// Arrastrar

const SIN_TEMBLOR = 4; // por debajo de esto es una pulsación, no un arrastre

/** Pulsar un punto lo abre; arrastrarlo lo mueve. `situar`: vuelve a poner cada cosa en su sitio. */
export function dejarMover({ grupo, punto }, { situar, abrir }) {
  let agarrado = null;
  grupo.onpointerdown = (evento) => {
    evento.stopPropagation();
    grupo.setPointerCapture(evento.pointerId);
    const donde = puntoEnSvg($('nv-svg'), evento);
    agarrado = {
      dx: punto.x - donde.x,
      dy: punto.y - donde.y,
      inicio: [evento.clientX, evento.clientY],
      seMueve: false,
    };
  };
  grupo.onpointermove = (evento) => {
    if (!agarrado) return;
    const { dx, dy, inicio } = agarrado;
    if (Math.hypot(evento.clientX - inicio[0], evento.clientY - inicio[1]) > SIN_TEMBLOR) agarrado.seMueve = true;
    if (!agarrado.seMueve) return;
    const donde = puntoEnSvg($('nv-svg'), evento);
    punto.x = donde.x + dx;
    punto.y = donde.y + dy;
    situar();
  };
  grupo.onpointerup = () => {
    const esPulsacion = agarrado && !agarrado.seMueve;
    agarrado = null;
    if (esPulsacion) abrir();
  };
}

/** Arrastrar el fondo mueve todo el dibujo. */
export function hacerMovible(svg) {
  let agarrado = null;
  svg.onpointerdown = (evento) => {
    if (evento.target.closest('.nv-n,.nv-a')) return;
    svg.setPointerCapture(evento.pointerId);
    agarrado = { inicio: [evento.clientX, evento.clientY], caja };
  };
  svg.onpointermove = (evento) => {
    if (!agarrado || !caja) return;
    const escala = caja.ancho / (svg.clientWidth || 1),
      { inicio, caja: deAntes } = agarrado;
    ver({
      ...deAntes,
      x: deAntes.x - (evento.clientX - inicio[0]) * escala,
      y: deAntes.y - (evento.clientY - inicio[1]) * escala,
    });
  };
  svg.onpointerup = () => {
    agarrado = null;
  };
}
