/** Qué parte del grafo se pide al programa: las capas ocultas (se recuerdan en cada historia), el periodo, los saltos… */

import { el } from '../base/dom.js';
import { estado, navegacion } from '../base/estado.js';
import { repintar } from './ir.js';

const clave = () => 'gw-grafo-oculto:' + estado.historia.archivo;

export function capasOcultas() {
  try {
    return new Set(JSON.parse(localStorage.getItem(clave()) || '[]'));
  } catch {
    return new Set();
  }
}

export function ocultarCapa(capa, oculta) {
  const ocultas = capasOcultas();
  if (oculta) ocultas.add(capa);
  else ocultas.delete(capa);
  if (ocultas.size) localStorage.setItem(clave(), JSON.stringify([...ocultas]));
  else localStorage.removeItem(clave());
  repintar();
}

export function ensenarTodo() {
  localStorage.removeItem(clave());
  repintar();
}

/** Los parámetros de /api/grafo para lo que se está mirando. */
export function consulta(mas = {}) {
  const { vista, args, desde, hasta, saltos, version, mundo } = navegacion,
    ocultas = [...capasOcultas()],
    parametros = {
      archivo: estado.historia.archivo,
      vista,
      args,
      desde: desde || null,
      hasta: hasta || null,
      ocultar: ocultas.length ? ocultas.join(',') : null,
      profundidad: saltos > 1 && ['ficha', 'historial'].includes(vista) ? saltos : null,
      version: (vista === 'revisar' && version) || null,
      mundo: (estado.historia.saga && mundo) || null,
      ...mas,
    };
  return new URLSearchParams(Object.entries(parametros).filter(([, valor]) => valor != null));
}

/** Descarga lo que se está viendo. `formato`: mermaid, dot, graphml, jsonld o texto. */
export function exportarGrafo(formato) {
  const enlace = el('a', { href: '/api/grafo_exportar?' + consulta({ formato }), download: '' });
  document.body.append(enlace);
  enlace.click();
  enlace.remove();
}
