/** Lo que se le pide a la IA de este equipo: leer el texto y proponer. Tarda, así que se va preguntando cómo va. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el, plural } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { anunciar } from '../base/sucesos.js';
import { abrir, archivos, releerSiEs } from './abrir.js';
import { elegirPrimero } from './ir.js';

const CADA_CUANTO = 1500;

export async function tareaIA(tarea, datos = {}) {
  if (!libre()) return;
  try {
    await api(tarea, { archivo: estado.historia.archivo, ...datos });
    seguir();
  } catch (error) {
    decir(error.message);
  }
}

/** Cuenta cómo va la tarea en marcha y, cuando acaba, enseña lo que ha encontrado. */
export async function seguir() {
  try {
    const { tarea } = await api('archivos');
    if (!tarea) return;
    if (tarea.evaluacion && tarea.estado !== 'leyendo') anunciar('evaluado');
    if (tarea.escribe) return seguirEscribiendo(tarea);
    if (tarea.estado === 'error') return decir(tarea.error);
    if (tarea.estado === 'leyendo') {
      decir(decirAvance(tarea), true);
      setTimeout(seguir, CADA_CUANTO);
      return;
    }
    await mostrar(tarea);
    decir(decirResultado(tarea), true);
  } catch (error) {
    decir(error.message);
  }
}

/** El escritor cuenta en su vista lo que hace; desde las demás, basta con saber que sigue y que ha acabado. */
function seguirEscribiendo({ estado: como, error }) {
  anunciar('escribiendo');
  const mirando = estado.vista === 'escritor';
  if (como === 'leyendo') {
    setTimeout(seguir, CADA_CUANTO);
    return decir(mirando ? '' : 'La IA está escribiendo: míralo en «Escribir con IA».', true);
  }
  if (!mirando) decir(error ?? 'La IA ya ha escrito: léelo en «Escribir con IA».', !error);
}

function decirAvance({ manuscrito, total, hecho, trama, futuros, pasos }) {
  if (pasos) return `Evaluando: ${pasos[hecho].toLowerCase()}…`;
  return `Leyendo ${manuscrito}` + (total ? `: ${trama || futuros ? 'paso' : 'escena'} ${hecho + 1} de ${total}` : '…');
}

async function mostrar(tarea) {
  if (tarea.evaluacion) return; // lo enseña la vista «Evaluar»
  if (tarea.futuros || tarea.relaciones || tarea.emociones || tarea.trama) await releerSiEs(tarea.archivo);
  else if (tarea.escena)
    await releerSiEs(tarea.archivo, () => {
      if (estado.escena === tarea.escena) elegirPrimero();
    });
  else {
    await archivos();
    await abrir(tarea.archivo);
  }
}

function decirResultado(tarea) {
  const { nuevos, futuros, trama, emociones, relaciones, escena, descartes } = tarea;
  if (tarea.evaluacion) return 'Evaluación lista, en Evaluar.';
  if (futuros)
    return nuevos
      ? `Sugerencias listas para después de la escena ${futuros}, en Reglas.`
      : 'La IA no encontró nada que se apoye en el texto. Prueba desde otra escena.';
  let resultado = 'Lectura terminada. Revisa los hechos propuestos.';
  if (trama)
    resultado = nuevos
      ? `${plural(nuevos, 'propuesta', 'propuestas')} por aprobar, en Fichas y en sus escenas. La IA a veces plantea mal un hilo: revísalos.`
      : 'La IA no encontró nada nuevo en la trama.';
  else if (emociones)
    resultado = nuevos
      ? `${plural(nuevos, 'emoción', 'emociones')} por aprobar en sus escenas. Son una interpretación: corrígelas sin miedo.`
      : 'La IA no encontró emociones nuevas.';
  else if (relaciones)
    resultado = nuevos
      ? `${plural(nuevos, 'relación nueva', 'relaciones nuevas')} por aprobar en Fichas.`
      : 'La IA no encontró relaciones nuevas.';
  else if (escena)
    resultado = nuevos
      ? `${plural(nuevos, 'hecho nuevo', 'hechos nuevos')} por aprobar en la escena ${escena}.`
      : `La IA no encontró nada nuevo en la escena ${escena}.`;
  return resultado + (descartes.length ? ` Descartes por falta de respaldo en el texto: ${descartes.length}.` : '');
}

/** «Leer manuscrito con IA»: propone las escenas y los hechos de un .md. */
async function leerManuscrito() {
  if (!libre()) return;
  try {
    const lista = await archivos(),
      opcion = (archivo) => el('option', { value: archivo }, archivo);
    if (estado.historia) $('archivo').value = estado.historia.archivo;
    if (!lista.manuscritos.length) return decir('No hay ningún manuscrito .md en la carpeta.');
    const manuscrito = el('select', {}, ...lista.manuscritos.map(opcion)),
      fichas = el(
        'select',
        {},
        el('option', { value: '' }, 'Ninguna: que las deduzca la IA (peor resultado)'),
        ...lista.historias.filter((historia) => !historia.includes('.propuesta.')).map(opcion),
      );
    const empezar = await preguntar(
      'Leer un manuscrito',
      'Empezar',
      el('p', {}, 'La IA propone hechos en este equipo, sin subir el texto. Tarda unos 7 segundos por escena.'),
      el('label', {}, 'Manuscrito', manuscrito),
      el('label', {}, 'Fichas', fichas),
    );
    if (!empezar) return;
    await api('proponer', { manuscrito: manuscrito.value, base: fichas.value });
    seguir();
  } catch (error) {
    decir(error.message);
  }
}

export function preparar() {
  $('leer').onclick = leerManuscrito;
}
