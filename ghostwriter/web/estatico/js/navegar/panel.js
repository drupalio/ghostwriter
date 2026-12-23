/** La ficha de la derecha del Grafo: lo que contesta el programa del punto en el que se está, y adónde se puede ir. */

import { $, el } from '../base/dom.js';
import { estado, libre, navegacion } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { abrirLibro } from '../historia/abrir.js';
import { escenaDe } from '../historia/datos.js';
import { elegirPrimero, irEditor } from '../historia/ir.js';
import { ensenarTodo } from './filtros.js';
import { irAlDestino, irAlPunto, repintar } from './ir.js';
import { CAPAS } from './tipos.js';

export function pintarFichaDelPunto(datos) {
  $('nv-panel').replaceChildren(
    ...[
      el('h1', {}, datos.titulo),
      datos.subtitulo && el('p', { class: 'dato', style: 'margin:0' }, datos.subtitulo),
      acciones(datos),
      ...filtrosPuestos(datos.filtros || {}),
      elegirVersion(datos),
      elegirSaltos(datos),
      ...(datos.bloques || []).map(bloque),
    ].filter(Boolean),
  );
  $('nv-panel').scrollTop = 0;
}

// Los botones

function acciones(datos) {
  const botones = [
    ...paraEscribir(datos),
    ...(datos.enlaces || []).map(({ ir: punto, t: texto }) => boton(texto, () => irAlPunto(punto))),
    ...paraInvestigar(datos),
  ];
  return botones.length ? el('div', { class: 'nv-acc' }, ...botones) : null;
}

const boton = (texto, onclick, atributos = {}) => el('button', { ...atributos, onclick }, texto);

/** Ir al texto: al del libro si se mira una saga, o a la escena. */
function paraEscribir({ saga, abrir: destino, vista, escena }) {
  if (saga && destino?.archivo) {
    const { archivo, escena: suya } = destino;
    return [
      boton(escena ? 'Escribir esta escena' : 'Abrir este libro', () => abrirLibro(archivo, suya), {
        class: 'fuerte',
        title: `Abre ${archivo}` + (suya ? ` en la escena ${suya}` : ''),
      }),
    ];
  }
  if (!['escena', 'impacto'].includes(vista) || !escena || !escenaDe(escena)) return [];
  return [
    boton('Escribir esta escena', () => irEditor(escena), { class: 'fuerte' }),
    boton('Ver sus hechos', () => {
      if (!libre()) return;
      estado.escena = escena;
      elegirPrimero();
      estado.vista = 'texto';
      pintar();
    }),
  ];
}

function paraInvestigar({ vista, foco, saga }) {
  if (!foco) return [];
  if (['impacto', 'historial'].includes(vista)) return [boton('Volver a la ficha', () => irAlPunto(foco))];
  if (!['escena', 'ficha'].includes(vista) || /^(capitulo|historia|libro)/.test(foco)) return [];
  const depende = boton('¿Qué depende de esto?', () => irAlDestino({ vista: 'impacto', args: foco }), {
    title: 'Las escenas que habría que releer si cambias esto' + (saga ? ', en todos los libros' : ''),
  });
  if (saga) return [depende];
  return [
    depende,
    boton('Su historia', () => irAlDestino({ vista: 'historial', args: foco }), {
      title: 'Cómo ha cambiado en las versiones guardadas',
    }),
  ];
}

// Lo que se está filtrando

function filtrosPuestos({ desde, hasta, ocultar }) {
  const filtro = (texto, quitar, alQuitar) =>
    el('p', { class: 'nv-filtro' }, texto, el('button', { onclick: alQuitar }, quitar));
  return [
    (desde || hasta) &&
      filtro(`Periodo: ${desde || '…'} – ${hasta || '…'}. Lo que no se puede fechar se queda. `, 'Quitar', () => {
        navegacion.desde = navegacion.hasta = '';
        repintar();
      }),
    ocultar?.length > 0 &&
      filtro('Ocultas: ' + ocultar.map((capa) => CAPAS[capa] || capa).join(', ') + '. ', 'Enseñarlo todo', ensenarTodo),
  ];
}

const elegir = (texto, alElegir, opciones) =>
  el(
    'label',
    { class: 'nv-prof' },
    texto,
    el(
      'select',
      {
        onchange: (evento) => {
          alElegir(evento.target.value);
          repintar();
        },
      },
      ...opciones.map(({ value, selected, dice }) => el('option', { value, selected }, dice)),
    ),
  );

/** Con qué versión guardada se compara lo de ahora. */
function elegirVersion({ vista, versiones, version: elegida }) {
  if (vista !== 'revisar' || !versiones?.length) return null;
  return elegir(
    'Comparar con: ',
    (version) => (navegacion.version = version),
    versiones.map(({ id, titulo, cuando }, i) => ({
      value: id,
      selected: id === elegida,
      dice: `${titulo} · ${cuando.replace('T', ' ')}${i ? '' : ' (la última)'}`,
    })),
  );
}

/** Hasta dónde se siguen las líneas del punto. */
function elegirSaltos({ vista, foco }) {
  if (vista !== 'ficha' || foco?.startsWith('libro:')) return null;
  return elegir(
    'En el grafo: ',
    (saltos) => (navegacion.saltos = +saltos),
    [1, 2, 3].map((saltos) => ({
      value: saltos,
      selected: navegacion.saltos === saltos,
      dice: saltos === 1 ? 'lo que toca' : `hasta ${saltos} saltos`,
    })),
  );
}

// Lo que se dice del punto

const bloque = ({ h: titulo, aviso, lineas }) =>
  el(
    'section',
    { class: aviso ? 'nv-b aviso' : 'nv-b' },
    el('h2', {}, titulo),
    ...lineas.map((trozos) => el('p', {}, ...trozos.map(trozo))),
  );

/**
 * Un trozo de una línea: texto suelto, o algo que se pulsa: { t: texto, ir: punto }, { t, mundo } para pasar a otro
 * libro o { t, editar: [escena, línea, archivo] } para abrir el editor.
 */
function trozo(parte) {
  if (typeof parte === 'string') return parte;
  const { t: texto, editar, mundo, ir: punto } = parte;
  if (editar) {
    const [escena, linea, archivo] = editar;
    return boton('✎ ' + texto, () => (archivo ? abrirLibro(archivo, escena, linea) : irEditor(escena, linea)), {
      class: 'nv-editar',
      title: archivo ? `Abre ${archivo} en el editor, en esta línea` : 'Abre el texto en el editor, en esta línea',
    });
  }
  const pasar = () => {
    navegacion.mundo = mundo;
    navegacion.pila = [];
    irAlPunto('historia');
  };
  return boton(texto, mundo ? pasar : () => irAlPunto(punto), { class: 'nv-ir' });
}
