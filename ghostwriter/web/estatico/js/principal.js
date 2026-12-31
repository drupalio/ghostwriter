/**
 * Lo primero que se ejecuta: conecta los módulos entre sí, les da vida a los botones de index.html y abre la historia.
 *
 * Cada módulo con botones propios exporta preparar(). Para añadir una vista: su módulo, su línea en VISTAS y sus partes
 * en base/pantalla.js.
 */

import * as dialogos from './base/dialogos.js';
import * as estadoBase from './base/estado.js';
import * as genero from './base/genero.js';
import * as ajustes from './editor/ajustes.js';
import * as archivosDelEditor from './editor/archivos.js';
import * as atajos from './editor/atajos.js';
import * as buscar from './editor/buscar.js';
import * as cinta from './editor/cinta.js';
import * as editor from './editor/editor.js';
import * as escribir from './editor/escribir.js';
import * as exportarDelEditor from './editor/exportar.js';
import * as formato from './editor/formato.js';
import * as guardar from './editor/guardar.js';
import * as modos from './editor/modos.js';
import * as previa from './editor/previa.js';
import * as teclas from './editor/teclas.js';
import * as zen from './editor/zen.js';
import * as teclado from './escenas/teclado.js';
import * as documento from './fuentes/documento.js';
import * as fuentes from './fuentes/fuentes.js';
import * as exportar from './historia/exportar.js';
import * as nueva from './historia/nueva.js';
import * as tareas from './historia/tareas.js';
import * as grafo from './navegar/navegar.js';
import * as modelos from './ia/modelos.js';
import * as preguntas from './navegar/preguntas.js';
import * as nuevaSaga from './saga/nueva.js';
import * as senales from './saga/senales.js';
import * as versiones from './versiones/versiones.js';
import * as evaluar from './evaluar/evaluar.js';
import * as escritor from './escritor/escritor.js';
import { $, decir, el } from './base/dom.js';
import { editorSucio, estado, libre, navegacion } from './base/estado.js';
import { conectar, pintar, soltar } from './base/pantalla.js';
import { escuchar } from './base/sucesos.js';
import { pintarEditor } from './editor/editor.js';
import { guardarEditor } from './editor/guardar.js';
import { pintarAvisos } from './escenas/avisos.js';
import { pintarEscenas } from './escenas/lista.js';
import { pintarMedium } from './escenas/medium.js';
import { pintarCentro } from './escenas/texto.js';
import { pintarEscritor } from './escritor/escritor.js';
import { pintarEvaluar } from './evaluar/evaluar.js';
import { pintarFlujo } from './flujo/flujo.js';
import { pintarFuentes } from './fuentes/fuentes.js';
import { abrir, abrirSaga, archivos, leerCambiosDeWord } from './historia/abrir.js';
import { cambiar } from './historia/cambios.js';
import { seguir } from './historia/tareas.js';
import { pintarMapa } from './mapa/mapa.js';
import { destinoDe, puntoActual } from './navegar/ir.js';
import { pintarNavegar } from './navegar/navegar.js';
import { pintarPreguntas } from './navegar/preguntas.js';
import { pintarGente } from './personajes/personajes.js';
import { pintarReglas } from './reglas/reglas.js';
import { cambiarSaga } from './saga/cambiar.js';
import { pintarSaga } from './saga/saga.js';
import { contarlo, pintarSenales } from './saga/senales.js';
import { pintarTrama } from './trama/trama.js';
import { abrirRecuperar, pintarCabeceraVersiones } from './versiones/versiones.js';

const VISTAS = {
  editor: pintarEditor,
  escritor: pintarEscritor,
  texto: pintarVistaDeEscenas,
  fuentes: pintarFuentes,
  gente: pintarGente,
  mapa: pintarMapa,
  flujo: pintarFlujo,
  trama: pintarTrama,
  reglas: pintarReglas,
  evaluar: pintarEvaluar,
  navegar: pintarNavegar,
  saga: pintarSaga,
};

const CON_BOTONES = [
  estadoBase,
  dialogos,
  exportar,
  nueva,
  nuevaSaga,
  tareas,
  modelos,
  senales,
  teclado,
  versiones,
  preguntas,
  escritor,
  evaluar,
  fuentes,
  documento,
  grafo,
  editor,
  escribir,
  teclas,
  guardar,
  cinta,
  modos,
  previa,
  ajustes,
  zen,
  atajos,
  buscar,
  archivosDelEditor,
  exportarDelEditor,
  formato,
  genero,
];

const CADA_MINUTO = 60000;

conectar({
  vistas: VISTAS,
  panel: pintarPreguntas,
  cabecera: [pintarSenales, pintarCabeceraVersiones],
  abrirSaga,
  guardarEditor,
});
escuchar('guardado', contarlo);
for (const modulo of CON_BOTONES) modulo.preparar();
prepararCabecera();
abrirAlEmpezar();
setInterval(() => fetch('/api/archivos').catch(() => {}), CADA_MINUTO); // mientras la página esté abierta, el programa sigue

function pintarVistaDeEscenas() {
  pintarEscenas();
  pintarCentro();
  pintarAvisos();
  pintarMedium();
}

function prepararCabecera() {
  for (const vista of Object.keys(VISTAS).filter((otra) => !['editor', 'saga'].includes(otra)))
    $('v' + vista).onclick = async () => {
      if (await soltar()) cambiarDeVista(vista);
    };
  $('veditor').onclick = () => {
    if (estado.borrador && estado.borrador.texto !== estado.borrador.original) return void libre();
    if (estado.editor && !editorSucio()) estado.editor = null;
    cambiarDeVista('editor');
  };
  $('vsaga').onclick = () => cambiarDeVista('saga');
  $('archivo').onchange = (evento) => abrir(evento.target.value);
  $('deshacer').onclick = () =>
    estado.historia.saga ? cambiarSaga({ accion: 'deshacer' }, 'Deshecho.') : cambiar({ accion: 'deshacer' });
  window.addEventListener('focus', leerCambiosDeWord);
  window.addEventListener('hashchange', seguirEnlace);
}

function cambiarDeVista(vista) {
  estado.vista = vista;
  pintar();
}

/** #valdemora.ghost&v=grafo&g=personaje:Clara → { archivo: 'valdemora.ghost', punto: 'personaje:Clara' } */
function leerEnlace() {
  const [archivo, ...resto] = location.hash.slice(1).split('&'),
    mas = new URLSearchParams(resto.join('&'));
  return {
    archivo: decodeURIComponent(archivo),
    punto: mas.get('v') === 'grafo' ? mas.get('g') || 'historia' : null,
  };
}

const esta = (lista, archivo) => lista.historias.includes(archivo) || !!lista.sagas?.includes(archivo);

function abrirEnGrafo(punto) {
  navegacion.abrir = punto;
  estado.vista = 'navegar';
}

async function abrirAlEmpezar() {
  try {
    const lista = await archivos(),
      enlace = leerEnlace(),
      archivo = esta(lista, enlace.archivo) ? enlace.archivo : lista.historias[0];
    if (archivo) {
      $('archivo').value = archivo;
      if (archivo === enlace.archivo && enlace.punto) abrirEnGrafo(enlace.punto);
      await abrir(archivo);
    } else $('centro').append(...bienvenida());
    if (lista.tarea?.estado === 'leyendo') seguir();
  } catch (error) {
    decir(error.message);
  }
}

const bienvenida = () => [
  el(
    'p',
    {},
    'No hay historias en esta carpeta. Crea una nueva, o pon aquí tu manuscrito en .md y pulsa «Leer manuscrito con IA».',
  ),
  el(
    'p',
    {},
    '¿Tienes una copia de seguridad de Ghostwriter? ',
    el('button', { onclick: abrirRecuperar }, 'Recuperar una copia…'),
  ),
];

/** Al pegar un enlace en la barra del navegador, o al volver atrás. */
async function seguirEnlace() {
  if (!estado.historia) return;
  const { archivo, punto } = leerEnlace();
  if (archivo && archivo !== estado.historia.archivo) {
    if (!esta(await archivos(), archivo)) {
      $('archivo').value = estado.historia.archivo;
      return decir(`No hay ninguna historia «${archivo}» en esta carpeta.`);
    }
    if (punto) abrirEnGrafo(punto);
    $('archivo').value = archivo;
    return abrir(archivo);
  }
  if (punto && (estado.vista !== 'navegar' || punto !== puntoActual())) {
    if (!(await soltar())) return;
    if (navegacion.datos && estado.vista === 'navegar')
      navegacion.pila.push({ vista: navegacion.vista, args: navegacion.args });
    Object.assign(navegacion, destinoDe(punto));
    cambiarDeVista('navegar');
  }
}
