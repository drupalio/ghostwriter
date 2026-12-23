/** Lo que enseña la vista «Flujo»: el diagrama de lo escrito y los caminos que la historia podría tomar. */

import { estado } from '../base/estado.js';
import { escenaDe } from '../historia/datos.js';
import { PLAZOS } from '../reglas/sugerencias.js';

/**
 * Lo que se está mirando. Se estrena cada vez que cambia la historia:
 *
 *   historia, archivo   de quién es
 *   datos               { nodos, flechas, orden, ia }, de /api/flujo
 *   caminos             { escena: [camino] }, de /api/caminos
 *   elegida             la caja elegida: e:7 (escena), p:hilo (pregunta), x:hilo (sin responder) o c:… (camino)
 *   buscando, completa  cómo va la búsqueda de caminos
 */
export let mirada = {};

export function estrenar(nueva) {
  mirada = nueva;
  return nueva;
}

/** «Escena 7. El título», o lo que pasa si es algo de antes del libro. */
export function decirEscena(id) {
  const escena = escenaDe(id);
  if (escena) return `Escena ${id}. ${escena.titulo}`;
  return mirada.datos.nodos.find((nodo) => nodo.escena === id && nodo.tipo === 'trasfondo')?.texto || id;
}

// Los caminos que no interesan: se recuerdan en el navegador

/** El mismo secreto contado en otra escena es el mismo camino: descartar uno los descarta todos. */
export const temaDe = (camino) => camino.tema || camino.id;

const clave = () => 'flujo:' + estado.historia.archivo;

export function descartados() {
  try {
    return new Set(JSON.parse(localStorage.getItem(clave()) || '[]'));
  } catch {
    return new Set();
  }
}

export function guardarDescartados(temas) {
  if (temas.length) localStorage.setItem(clave(), JSON.stringify(temas));
  else localStorage.removeItem(clave());
}

// Los caminos

export function todosLosCaminos() {
  const fuera = descartados();
  return [...Object.values(mirada.caminos).flat(), ...mirada.datos.ia].filter((camino) => !fuera.has(temaDe(camino)));
}

export const caminosDesde = (escena) => todosLosCaminos().filter((camino) => camino.escena === escena);

const CUANTOS = 6;
const DE_LA_IA = 2;

/** Los que se ven de entrada: pocos, como mucho uno por escena, y los que más cambiarían la historia. */
export function mejoresCaminos() {
  const elegidos = [],
    temas = new Set(),
    escenas = new Set();
  const poner = (camino) => {
    const tema = camino.tema || camino.texto;
    if (temas.has(tema) || escenas.has(camino.escena)) return false;
    temas.add(tema);
    escenas.add(camino.escena);
    elegidos.push(camino);
    return true;
  };
  const porPeso = todosLosCaminos().sort((uno, otro) => otro.peso - uno.peso),
    deClase = (clase) => porPeso.filter((camino) => camino.clase === clase);
  for (const camino of deClase('ia').slice(0, DE_LA_IA)) poner(camino);
  // uno de cada clase por turno, para que sean variados
  const colas = ['pregunta', 'regla', 'secreto', 'giro'].map(deClase);
  while (elegidos.length < CUANTOS && colas.some((cola) => cola.length))
    for (const cola of colas) {
      let puesto = elegidos.length >= CUANTOS;
      while (!puesto && cola.length) puesto = poner(cola.shift());
    }
  const { orden } = mirada.datos;
  return elegidos.sort((uno, otro) => orden.indexOf(uno.escena) - orden.indexOf(otro.escena));
}

/** Qué costaría seguir ese camino, en una línea. */
export function loQueCambiaria({ clase, plazo, toca, aqui }) {
  if (clase === 'ia') return `Idea de la IA · ${PLAZOS[plazo].cuando.toLowerCase()}`;
  if (toca.length) {
    const escenas = toca.map(({ escena }) => escena).join(', '),
      conY = escenas.replace(/, ([^,]*)$/, ' y $1');
    return `Cambiaría ${toca.length === 1 ? 'la escena' : 'las escenas'} ${conY}`;
  }
  return aqui.length ? 'Habría que retocar esta misma escena' : 'Encaja con lo que ya está escrito';
}

/** El diagrama de lo escrito, con esos caminos puestos detrás de la escena de la que salen. */
export function diagramaCon(caminos) {
  const { nodos, flechas } = mirada.datos;
  return {
    nodos: nodos.flatMap((nodo) => {
      const esEscena = nodo.tipo !== 'trasfondo' && nodo.id === 'e:' + nodo.escena,
        salen = esEscena ? caminos.filter((camino) => camino.escena === nodo.escena) : [];
      return [nodo, ...salen.map((camino) => ({ id: 'c:' + camino.id, tipo: 'camino', texto: camino.texto, camino }))];
    }),
    flechas: [...flechas, ...caminos.flatMap(flechasDe)],
  };
}

/** La que lleva al camino y las que salen de él: a las escenas que cambiaría o, si no cambia ninguna, a la que sigue. */
function flechasDe(camino) {
  const id = 'c:' + camino.id,
    flecha = (de, a, texto, largo) => ({ de, a, tipo: 'camino', texto, largo }),
    llegada = flecha('e:' + camino.escena, id, '', 'Lo que podría pasar'),
    esIdea = camino.clase === 'ia',
    cambia = esIdea ? [] : camino.toca.filter(({ escena }) => escenaDe(escena)).slice(0, 3);
  if (cambia.length)
    return [
      llegada,
      ...cambia.map(({ escena, motivos }) => flecha(id, 'e:' + escena, 'cambiaría', motivos.join('; '))),
    ];
  const { orden } = mirada.datos,
    sigue = esIdea ? camino.vuelve : orden[orden.indexOf(camino.escena) + 1],
    texto = esIdea || camino.aqui.length ? '' : 'encaja';
  return [llegada, flecha(id, sigue ? 'e:' + sigue : 'fin', texto, 'Seguiría por aquí')];
}
