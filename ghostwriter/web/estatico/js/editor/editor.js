/**
 * La vista «Escribir»: el texto con sus anotaciones ([[hecho]] pegado a una frase, «:: hecho» para toda la escena) o
 * las fichas y reglas (.ghost), con el panel de lo que es cierto donde está el cursor.
 *
 * El núcleo lo comprueba mientras se escribe (comprobar.js). Aquí solo se abre y se pinta; lo demás está en su módulo.
 */

import { api } from '../base/api.js';
import { $, decir } from '../base/dom.js';
import { edicion, estado } from '../base/estado.js';
import { conSuNombre, versifica } from '../base/genero.js';
import { escuchar } from '../base/sucesos.js';
import { area, centrarCursor, seleccionar } from './area.js';
import { pintarBotones } from './botones.js';
import { buscarDesdeElCursor, seEstaBuscando } from './buscar.js';
import { comprobarLuego } from './comprobar.js';
import { contar } from './contador.js';
import { olvidarEscena } from './escena.js';
import { pintarGuardar } from './guardar.js';
import { cambiarDeTexto, irAlSitio } from './ir.js';
import { pintarPanel } from './panel.js';
import { mostrarPrevia } from './previa.js';
import { pintarCapa } from './resaltado.js';
import { abrirTextos } from './textos.js';

let apertura = 0; // si se pide dos veces seguidas (abrir un libro y saltar a una línea), solo vale la última

export async function pintarEditor() {
  const esta = ++apertura,
    { archivo } = estado.historia;
  if (estado.editor?.archivo !== archivo) {
    try {
      const textos = await api('editor?archivo=' + encodeURIComponent(archivo));
      if (esta !== apertura) return;
      estado.editor = abrirTextos(archivo, textos);
    } catch (error) {
      decir(error.message);
      return;
    }
    comprobarLuego();
  }
  pintarGuardar();
  pintarPestanas();
  pintarTexto();
  pintarCapa();
  pintarPanel();
  centrarCursor();
  mostrarPrevia();
  contar();
  if (seEstaBuscando()) buscarDesdeElCursor();
  pintarBotones();
  if (edicion.destino && !edicion.destino.escena) llevarAlDestino(edicion.destino);
}

function pintarPestanas() {
  const { cual, md, ghost } = estado.editor;
  $('ed-md').hidden = !md;
  if (md) $('ed-md').textContent = 'Texto';
  $('ed-ghost').textContent = conSuNombre('Fichas y reglas');
  $('ed-md').title = md?.nombre || '';
  $('ed-ghost').title = ghost.nombre;
  for (const texto of ['md', 'ghost'])
    for (const marca of ['aria-selected', 'aria-pressed']) $('ed-' + texto).setAttribute(marca, texto === cual);
}

function pintarTexto() {
  const { cual, deWord, cursores } = estado.editor,
    { texto } = estado.editor[cual],
    cuadro = area();
  cuadro.parentElement.classList.toggle('prosa', cual === 'md');
  cuadro.parentElement.classList.toggle('en-verso', cual === 'md' && versifica());
  if (cuadro.value !== texto) cuadro.value = texto;
  cuadro.readOnly = cual === 'md' && deWord;
  cuadro.title = cuadro.readOnly ? 'Este texto sale de Word: escribe las anotaciones en Fichas y reglas' : '';
  cuadro.focus();
  seleccionar(cursores[cual]);
}

function llevarAlDestino(sitio) {
  edicion.destino = null;
  if (sitio) irAlSitio(sitio);
}

function alComprobar() {
  olvidarEscena();
  pintarCapa();
  pintarPanel();
  const { escena: id } = edicion.destino || {};
  if (id) llevarAlDestino(dondeEmpieza(id)); // hasta ahora no se sabía en qué línea está cada escena
}

function dondeEmpieza(id) {
  for (const fichero of ['md', 'ghost']) {
    const escena = estado.editor.escenas[fichero].find((otra) => otra.id === id);
    if (escena) return { fichero, linea: escena.linea };
  }
  return null;
}

export function preparar() {
  $('ed-md').onclick = () => cambiarDeTexto('md');
  $('ed-ghost').onclick = () => cambiarDeTexto('ghost');
  escuchar('comprobado', alComprobar);
  escuchar('otro texto', pintarEditor);
  escuchar('cursor', pintarPanel);
  escuchar('otro panel', pintarPanel);
}
