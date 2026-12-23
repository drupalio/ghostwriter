/** Abrir historias, libros y sagas, y volver a leer la que está abierta. */

import { api } from '../base/api.js';
import { $, decir, el } from '../base/dom.js';
import { estado, navegacion, sucio } from '../base/estado.js';
import { pintar, pintarResumen, soltar } from '../base/pantalla.js';
import { elegirPrimero, irEditor } from './ir.js';

const pedirHistoria = (archivo) => api('historia?archivo=' + encodeURIComponent(archivo));

export async function abrir(archivo) {
  if (!(await soltar())) {
    if (estado.historia) $('archivo').value = estado.historia.archivo;
    return;
  }
  try {
    const historia = (estado.historia = await pedirHistoria(archivo));
    estado.editor = null;
    $('archivo').value = archivo;
    estado.escena = historia.escenas[0]?.id ?? null;
    estado.personaje = null;
    estado.momento = null;
    if (historia.saga) estado.vista = navegacion.abrir ? 'navegar' : 'saga';
    elegirPrimero();
    decir(historia.word || '', true);
    pintarBotonesDeWord(historia.origen);
    pintar();
    location.hash = encodeURIComponent(archivo);
  } catch (error) {
    decir(`${archivo}: ${error.message}`);
  }
}

function pintarBotonesDeWord(origen) {
  $('abrirword').hidden = !origen;
  $('abrirword').title = origen
    ? `El texto sale de ${origen}: escribe, añade y ordena las escenas allí. Al volver aquí, Ghostwriter lee los cambios.`
    : '';
  $('word').hidden = !!origen;
}

/** Vuelve a pedir la lista de historias, la pone en el desplegable y la devuelve. */
export async function archivos() {
  const lista = await api('archivos'),
    opcion = (archivo) => el('option', { value: archivo }, archivo),
    historias = lista.historias.map(opcion);
  $('archivo').replaceChildren(
    ...(lista.sagas?.length
      ? [
          el('optgroup', { label: 'Historias' }, ...historias),
          el('optgroup', { label: 'Sagas' }, ...lista.sagas.map(opcion)),
        ]
      : historias),
  );
  return lista;
}

/** Abre una saga. Con `punto`, en ese punto de su grafo. */
export async function abrirSaga(archivo, punto) {
  if (!(await soltar())) return;
  navegacion.abrir = punto || null;
  navegacion.archivo = null;
  estado.vista = punto ? 'navegar' : 'saga';
  if (estado.historia?.archivo === archivo) return pintar();
  $('archivo').value = archivo;
  await abrir(archivo);
}

/** Abre un libro de la saga para escribir, en esa escena y esa línea. */
export async function abrirLibro(archivo, escena, linea) {
  if (!archivo) return;
  if (estado.historia.archivo !== archivo) {
    estado.vista = 'editor';
    await abrir(archivo);
    if (estado.historia.archivo !== archivo) return;
  }
  if (escena || linea) {
    const { hechos, escenas } = estado.historia;
    irEditor(escena ?? hechos.find((hecho) => hecho.linea === linea)?.escena ?? escenas[0]?.id, linea);
  } else {
    estado.vista = 'editor';
    pintar();
  }
}

/** Lee la historia otra vez sin mover nada de sitio: solo se repinta la cabecera. */
export async function refrescarHistoria() {
  try {
    estado.historia = await pedirHistoria(estado.historia.archivo);
    pintarResumen();
  } catch {}
}

/** Los archivos han cambiado por debajo: el editor también vuelve a leerlos. */
export async function recargarHistoria() {
  const { archivo } = estado.historia;
  estado.editor = null;
  await abrir(archivo);
}

/** La IA ha añadido algo a esta historia: la lee otra vez, salvo que haya cambios sin guardar. */
export async function releerSiEs(archivo, antesDePintar = () => {}) {
  if (estado.historia.archivo !== archivo || sucio()) return;
  estado.editor = null;
  estado.historia = await pedirHistoria(archivo);
  antesDePintar();
  pintar();
}

/** Al volver de Word: si el documento ha cambiado, la historia ya viene con los cambios. */
export async function leerCambiosDeWord() {
  if (!estado.historia?.origen || sucio() || $('dlg').open) return;
  try {
    const historia = await pedirHistoria(estado.historia.archivo);
    if (!historia.word) return;
    estado.historia = historia;
    if (!historia.escenas.some((escena) => escena.id === estado.escena))
      estado.escena = historia.escenas[0]?.id ?? null;
    pintar();
    decir(historia.word, true);
  } catch (error) {
    decir(error.message);
  }
}
