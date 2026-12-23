/**
 * La vista «Grafo»: toda la historia como capas que se cruzan (estructura, tiempo, lugares, personajes, objetos, quién
 * sabe qué y trama).
 *
 * Se navega pulsando: de la historia a una capa o un capítulo, a una escena, y de ahí a cualquier personaje, lugar o
 * secreto. Lo calcula el mismo núcleo que comprueba la historia (ghostwriter/grafo).
 */

import { api } from '../base/api.js';
import { $, decir, el, plural } from '../base/dom.js';
import { estado, navegacion } from '../base/estado.js';
import { montarGrafo } from './barra.js';
import { dibujarGrafo } from './dibujo.js';
import { capasOcultas, consulta, ensenarTodo, ocultarCapa } from './filtros.js';
import { conectarPintor, destinoDe, irAlPunto, puntoActual, volver } from './ir.js';
import { pintarFichaDelPunto } from './panel.js';
import { CAPAS } from './tipos.js';

/** Pinta el punto en el que esté `navegacion`. Contesta si ha podido. */
export async function pintarNavegar() {
  const { historia } = estado;
  if (!historia) return false;
  montarGrafo();
  if (navegacion.archivo !== historia.archivo) empezarEn(destinoDe(navegacion.abrir));
  $('nv-desde').value = navegacion.desde;
  $('nv-hasta').value = navegacion.hasta;
  $('nv-cambio').hidden = !!historia.saga;
  let datos;
  try {
    datos = await api('grafo?' + consulta());
  } catch (error) {
    decir(error.message);
    if (!navegacion.datos && navegacion.vista !== 'historia') {
      Object.assign(navegacion, destinoDe('historia'));
      return pintarNavegar();
    }
    if (/periodo|fecha/.test(error.message)) navegacion.desde = navegacion.hasta = '';
    return false;
  }
  if ($('mensaje').className !== 'info') decir('');
  navegacion.datos = datos;
  ponerEnlace();
  $('nv-atras').disabled = !navegacion.pila.length;
  pintarMigas(datos);
  pintarCapas();
  pintarFichaDelPunto(datos);
  dibujarGrafo(datos.grafo);
  return true;
}

function empezarEn({ vista, args }) {
  Object.assign(navegacion, {
    archivo: estado.historia.archivo,
    vista,
    args,
    pila: [],
    datos: null,
    mundo: '',
    abrir: null,
  });
}

/** El enlace de la página lleva a este mismo punto. */
function ponerEnlace() {
  const [archivo, punto] = [estado.historia.archivo, puntoActual()].map(encodeURIComponent);
  history.replaceState(null, '', `#${archivo}&v=grafo&g=${punto}`);
}

/** Dónde se está: Historia › Capítulo › Escena. */
function pintarMigas({ migas = [], titulo }) {
  $('nv-migas').replaceChildren(
    ...migas.flatMap(({ t: texto, ir: punto }) => [
      el('button', { class: 'nv-ir', onclick: () => irAlPunto(punto) }, texto),
      ' › ',
    ]),
    el('strong', {}, titulo),
  );
}

/** El menú de capas, con las que están ocultas. */
function pintarCapas() {
  const ocultas = capasOcultas(),
    casilla = ([capa, nombre]) =>
      el(
        'label',
        {},
        el('input', {
          type: 'checkbox',
          checked: ocultas.has(capa),
          onchange: (evento) => ocultarCapa(capa, evento.target.checked),
        }),
        nombre,
      );
  $('nv-capas-t').textContent = ocultas.size ? `Capas (${plural(ocultas.size, 'oculta', 'ocultas')})` : 'Capas';
  $('nv-capas-l').replaceChildren(
    el('small', {}, 'Ocultar (se recuerda en esta historia)'),
    ...Object.entries(CAPAS).map(casilla),
    el('button', { disabled: !ocultas.size, onclick: ensenarTodo }, 'Enseñarlo todo'),
  );
}

let espera = null;

/** Al cambiar de tamaño la ventana, el dibujo se coloca otra vez. */
function alCambiarDeTamano() {
  clearTimeout(espera);
  espera = setTimeout(() => {
    if (estado.vista === 'navegar' && navegacion.datos) dibujarGrafo(navegacion.datos.grafo);
  }, 250);
}

/** «/» busca y Retroceso vuelve. */
function alPulsarTecla(evento) {
  const { key, metaKey, ctrlKey, altKey, target } = evento,
    estaEscribiendo = target.matches('input,select,textarea');
  if (estado.vista !== 'navegar' || metaKey || ctrlKey || altKey || estaEscribiendo || $('dlg').open) return;
  if (key === '/') {
    evento.preventDefault();
    $('nv-q').focus();
  } else if (key === 'Backspace' && navegacion.pila.length) {
    evento.preventDefault();
    volver();
  }
}

export function preparar() {
  conectarPintor(pintarNavegar);
  window.addEventListener('resize', alCambiarDeTamano);
  document.addEventListener('keydown', alPulsarTecla);
}
