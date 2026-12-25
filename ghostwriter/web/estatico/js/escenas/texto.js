/** El centro de la vista Escenas: el texto de una escena, con lo que se sabe de ella marcado, y sus hechos. */

import { $, decir, el } from '../base/dom.js';
import { edicion, estado, libre, sucio } from '../base/estado.js';
import { conSuNombre, cuenta, segunGenero, versifica } from '../base/genero.js';
import { pintar } from '../base/pantalla.js';
import { organizar } from './organizar.js';
import { loQueSostiene, sinPartes } from './sostiene.js';
import { cuandoOcurre } from './tiempo.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { ESCENA, FICHA } from '../formularios/tablas.js';
import { actuar, cambiar } from '../historia/cambios.js';
import { deEscena, enChoque, escenaDe } from '../historia/datos.js';
import { mostrarHecho } from '../historia/ir.js';
import { pos } from '../historia/momento.js';
import { tareaIA } from '../historia/tareas.js';
import { tusDatos } from '../historia/tus_datos.js';

export function pintarCentro() {
  const escena = escenaDe(estado.escena),
    hechos = deEscena(estado.escena);
  if (!cuenta()) return pintarParte(escena);
  $('centro').replaceChildren(
    el('h1', {}, escena ? escena.titulo : 'Fichas'),
    el('p', { class: 'dato' }, escena ? datosDe(escena) : 'Lo que vale para toda la historia'),
    ...(escena ? (estado.borrador ? editorDeTexto() : textoDe(escena, hechos)) : []),
    titularDeHechos(escena, hechos.filter((hecho) => hecho.duda).length),
    ...hechos.map(filaDeHecho),
    ...(hechos.length ? [] : [el('p', { class: 'dato' }, 'Todavía no hay hechos en esta escena.')]),
    el(
      'div',
      { class: 'acciones', style: 'margin:12px 0 0' },
      el('button', { onclick: () => hechoNuevo(escena ? ESCENA : FICHA) }, escena ? 'Añadir hecho…' : 'Añadir ficha…'),
    ),
    ayudaDeTeclas(),
  );
  if (estado.editando) $('centro').querySelector('.hecho input')?.focus();
}

/** Una sección de un ensayo, con las ideas que sostiene; un poema; o una parte de una carta, con los datos del autor. */
function pintarParte(parte) {
  if (!parte) return $('centro').replaceChildren(...sinPartes());
  $('centro').replaceChildren(
    el('h1', {}, parte.titulo),
    ...(estado.borrador ? editorDeTexto() : textoDe(parte, [])),
    ...segunGenero({ ensayo: loQueSostiene, poema: () => [], prosa: tusDatos })(parte),
  );
}

const datosDe = (escena) =>
  [`Escena ${escena.id}`, escena.lugar, escena.cuando || 'sin fecha'].filter(Boolean).join(', ');

const titularDeHechos = (escena, dudas) =>
  el(
    'div',
    { class: 'titular' },
    el('h2', {}, 'Hechos'),
    dudas > 1 && escena
      ? el(
          'button',
          { onclick: () => cambiar({ accion: 'aprobar_escena', escena: estado.escena }) },
          `Aprobar los ${dudas} de esta escena`,
        )
      : null,
  );

const ayudaDeTeclas = () =>
  el(
    'p',
    { class: 'ayuda' },
    el('kbd', {}, 'A'),
    ' aprobar  ',
    el('kbd', {}, 'X'),
    ' rechazar  ',
    el('kbd', {}, 'E'),
    ' editar  ',
    el('kbd', {}, '↑'),
    ' ',
    el('kbd', {}, '↓'),
    ' moverse  ',
    el('kbd', {}, 'Z'),
    ' deshacer',
  );

// El texto

function textoDe(escena, hechos) {
  const { origen } = estado.historia,
    { prosa } = escena;
  return [
    prosa
      ? prosaMarcada(prosa, hechos)
      : el(
          'p',
          { class: 'dato' },
          conSuNombre('Esta escena está por escribir: hazlo tú en «Escribir» o pídeselo a la IA en «Escribir con IA».'),
        ),
    el(
      'div',
      { class: 'acciones' },
      prosa && !origen ? el('button', { onclick: () => editarTexto(escena) }, 'Editar texto') : null,
      ...(cuenta() ? losDeUnaEscena(prosa) : []),
      origen ? null : el('button', { onclick: organizar }, 'Organizar…'),
    ),
  ];
}

const losDeUnaEscena = (prosa) => [
  el('button', { onclick: cuandoOcurre }, 'Cuándo ocurre…'),
  prosa ? el('button', { onclick: () => tareaIA('releer', { escena: estado.escena }) }, 'Buscar hechos con IA') : null,
  prosa ? el('button', { onclick: verQuePodriaPasar }, '¿Qué podría pasar?') : null,
];

/** El texto con la cita de cada hecho subrayada. Si dos se pisan, manda la que empieza antes. */
function prosaMarcada(texto, hechos) {
  const rojo = enChoque(),
    esElegido = (cita) => cita.hecho.linea === estado.linea,
    citas = hechos.map((hecho) => buscarCita(texto, hecho)).filter(Boolean),
    prosa = el('div', { class: versifica() ? 'prosa en-verso' : 'prosa' });
  citas.sort((una, otra) => una.desde - otra.desde || esElegido(otra) - esElegido(una) || otra.hasta - una.hasta);
  let puesto = 0;
  for (const cita of citas) {
    if (cita.hasta <= puesto) continue;
    const { hecho } = cita,
      desde = Math.max(cita.desde, puesto),
      color = rojo.has(hecho.linea) ? 'choque' : hecho.duda ? 'duda' : '';
    prosa.append(
      conFormato(texto.slice(puesto, desde)),
      el(
        'mark',
        {
          class: `${color} ${esElegido(cita) ? 'activo' : ''}`,
          title: hecho.frase,
          onclick: () => {
            estado.linea = hecho.linea;
            pintarCentro();
            mostrarHecho();
          },
        },
        conFormato(texto.slice(desde, cita.hasta)),
      ),
    );
    puesto = cita.hasta;
  }
  prosa.append(conFormato(texto.slice(puesto)));
  return prosa;
}

/** Dónde está la cita en el texto, aunque los espacios y los saltos de línea no sean los mismos. */
function buscarCita(texto, hecho) {
  if (!hecho.cita) return null;
  const palabras = hecho.cita.trim().split(/\s+/),
    patron = palabras.map((palabra) => palabra.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+'),
    hallada = new RegExp(patron).exec(texto);
  return hallada && { desde: hallada.index, hasta: hallada.index + hallada[0].length, hecho };
}

/** *cursiva* y **negrita**, como en Word. */
function conFormato(texto) {
  const trozos = document.createDocumentFragment();
  for (const trozo of texto.split(/(\*\*[^*\n]+\*\*|\*[^*\s][^*\n]*\*)/))
    if (/^\*\*.+\*\*$/.test(trozo)) trozos.append(el('strong', {}, trozo.slice(2, -2)));
    else if (/^\*.+\*$/.test(trozo)) trozos.append(el('em', {}, trozo.slice(1, -1)));
    else if (trozo) trozos.append(trozo);
  return trozos;
}

function verQuePodriaPasar() {
  if (!libre()) return;
  estado.momento = pos(estado.escena);
  estado.caso = null;
  estado.vista = 'reglas';
  pintar();
}

// Editar el texto

/** Con anotaciones dentro, el texto se edita en el Editor. */
function editarTexto(escena) {
  const anotado = deEscena(estado.escena).find((hecho) => hecho.texto);
  if (anotado) return verEnElEditor(anotado);
  estado.borrador = { original: escena.prosa, texto: escena.prosa };
  pintarCentro();
  $('centro').querySelector('textarea').focus();
}

function verEnElEditor(hecho) {
  const [linea, desde] = hecho.texto;
  estado.vista = 'editor';
  estado.editor = null;
  edicion.destino = { fichero: 'md', linea, desde };
  pintar();
}

function editorDeTexto() {
  const area = el('textarea', { 'aria-label': conSuNombre('Texto de la escena') });
  area.value = estado.borrador.texto;
  area.oninput = () => (estado.borrador.texto = area.value);
  area.onkeydown = (evento) => {
    if (evento.key === 'Enter' && (evento.metaKey || evento.ctrlKey)) {
      evento.preventDefault();
      guardarTexto();
    }
  };
  const descartar = () => {
    estado.borrador = null;
    decir('');
    pintarCentro();
  };
  return [
    area,
    el(
      'div',
      { class: 'acciones', style: 'margin-top:10px' },
      el('button', { class: 'fuerte', onclick: guardarTexto }, 'Guardar texto'),
      el('button', { onclick: descartar }, 'Descartar'),
    ),
  ];
}

async function guardarTexto() {
  const { borrador } = estado,
    haCambiado = sucio();
  estado.borrador = null;
  if (!haCambiado) return pintarCentro();
  const { original, texto } = borrador;
  if (await cambiar({ accion: 'prosa', escena: estado.escena, original, texto })) return;
  estado.borrador = borrador;
  pintarCentro();
}

// Los hechos

function filaDeHecho(hecho) {
  const fila = el('div', {
    class: `hecho ${hecho.duda ? 'duda' : ''} ${hecho.linea === estado.linea ? 'activo' : ''}`,
  });
  if (estado.editando === hecho.linea) {
    fila.append(...edicionDeHecho(hecho));
    return fila;
  }
  fila.onclick = (evento) => {
    if (evento.target.closest('button')) return;
    estado.linea = hecho.linea;
    pintarCentro();
  };
  fila.append(
    el('div', { class: 't' }, hecho.frase, hecho.cita ? el('em', {}, `«${hecho.cita}»`) : null),
    ...(hecho.texto ? [botonVerEnElEditor(hecho)] : botonesDeHecho(hecho)),
  );
  return fila;
}

const botonVerEnElEditor = (hecho) =>
  el(
    'button',
    {
      title: 'Está escrito dentro del texto: se cambia allí',
      onclick: () => {
        if (libre()) verEnElEditor(hecho);
      },
    },
    'Ver en el Editor',
  );

function botonesDeHecho(hecho) {
  const con = (hacer) => () => {
    estado.linea = hecho.linea;
    hacer();
  };
  const editar = () => {
    estado.editando = hecho.linea;
    pintarCentro();
  };
  return [
    hecho.duda ? el('button', { class: 'fuerte', onclick: con(() => actuar(hecho, 'aprobar')) }, 'Aprobar') : '',
    el('button', { onclick: con(editar) }, 'Editar'),
    el('button', { onclick: con(() => actuar(hecho, 'rechazar')) }, hecho.duda ? 'Rechazar' : 'Quitar'),
  ];
}

function edicionDeHecho(hecho) {
  const campo = el('input', { 'aria-label': 'Editar hecho' }),
    guardar = () => actuar(hecho, 'editar', campo.value),
    cancelar = () => {
      estado.editando = null;
      pintarCentro();
    };
  campo.value = hecho.crudo;
  campo.onkeydown = (evento) => {
    if (evento.key === 'Enter') guardar();
    if (evento.key === 'Escape') cancelar();
  };
  return [
    campo,
    el('button', { class: 'fuerte', onclick: guardar }, 'Guardar'),
    el('button', { onclick: cancelar }, 'Cancelar'),
  ];
}
