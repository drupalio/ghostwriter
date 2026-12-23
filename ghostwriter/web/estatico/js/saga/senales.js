/**
 * Cuando un libro de la saga cambia algo que otro usa, el otro se entera. Aquí se ve por los dos lados: lo que tu cambio
 * provoca en otros libros (sale solo, al guardar) y lo que otros han cambiado y este usa (sale al abrirlo).
 */

import { api } from '../base/api.js';
import { $, decir, decirUnRato, el, icono, plural } from '../base/dom.js';
import { estado, sucio } from '../base/estado.js';
import { pintar, pintarResumen } from '../base/pantalla.js';
import { abrir } from '../historia/abrir.js';
import { escenaDe } from '../historia/datos.js';
import { irEditor } from '../historia/ir.js';

/** Lo que se está enseñando. */
const visible = {
  archivo: null, // de qué historia
  provocadas: new Set(), // las señales de tu último cambio que no has cerrado
  recibidas: false, // si están desplegados los avisos de otros libros
};

// Entre ventanas: cada una avisa a las demás cuando guarda

const canal = 'BroadcastChannel' in window ? new BroadcastChannel('ghostwriter') : null;

export function contarlo() {
  const { archivo, saga, sagas } = estado.historia;
  canal?.postMessage({ de: archivo, sagas: saga ? [archivo] : (sagas || []).map((una) => una.archivo) });
}

function alSaberDeOtraVentana({ data }) {
  const cambiadas = data?.sagas || [],
    { historia } = estado;
  if (!historia || data.de === historia.archivo) return;
  const nosToca = historia.saga
    ? cambiadas.includes(historia.archivo)
    : historia.sagas?.some((saga) => cambiadas.includes(saga.archivo));
  if (nosToca) refrescarSenales();
}

const ocupado = () => estado.ocupado || estado.guardando || sucio() || $('dlg').open;

let turno = 0; // si se pide dos veces seguidas, solo vale la última respuesta

/** Mira si hay avisos nuevos, sin molestar a quien esté escribiendo. */
async function refrescarSenales() {
  if (!estado.historia || (!estado.historia.saga && !estado.historia.sagas?.length) || ocupado()) return;
  const mio = ++turno,
    { archivo } = estado.historia;
  try {
    const historia = await api('historia?archivo=' + encodeURIComponent(archivo));
    if (mio !== turno || estado.historia.archivo !== archivo || ocupado()) return;
    const antes = estado.historia.senales?.recibidas.map((senal) => senal.id) || [];
    estado.historia = historia;
    if (!historia.saga && historia.senales.recibidas.some((senal) => !antes.includes(senal.id)))
      visible.recibidas = true;
    if (estado.vista === 'saga') pintar();
    else pintarResumen();
  } catch {}
}

/** Abre un libro de la saga por el sitio del que habla un aviso: { archivo, escena, linea }. */
export async function irAlLibro({ archivo, escena, linea }) {
  visible.recibidas = false;
  if (estado.historia.archivo !== archivo) {
    estado.vista = 'editor';
    await abrir(archivo);
    if (estado.historia.archivo !== archivo) return;
    visible.recibidas = false;
    pintarSenales();
  }
  if (!escena && !linea) {
    estado.vista = 'editor';
    return pintar();
  }
  const { escenas, hechos } = estado.historia,
    existe = !!escenaDe(escena), // si no, es un trasfondo: se va a su primera línea
    donde = linea ?? (escena && !existe ? hechos.find((hecho) => hecho.escena === escena)?.linea : null);
  irEditor(existe ? escena : (hechos.find((hecho) => hecho.linea === donde)?.escena ?? escenas[0]?.id), donde);
}

// Pintar

export function pintarSenales() {
  const { archivo, senales } = estado.historia,
    caja = $('senales');
  if (!senales) {
    $('vsenales').hidden = caja.hidden = true;
    visible.archivo = null;
    return;
  }
  if (visible.archivo !== archivo) {
    visible.archivo = archivo;
    visible.provocadas = new Set();
    visible.recibidas = senales.recibidas.length > 0;
  }
  const provocadas = ponerAlDia(senales);
  if (!senales.recibidas.length) visible.recibidas = false;
  pintarCampana(senales.recibidas);
  caja.hidden = !provocadas.length && !visible.recibidas;
  if (provocadas.length) pintarProvocadas(caja, provocadas);
  else if (visible.recibidas) pintarRecibidas(caja, senales.recibidas);
}

/** Las que provoca tu cambio y siguen en pie. Si se han arreglado todas, lo dice. */
function ponerAlDia({ nuevas, provocadas }) {
  const habia = visible.provocadas.size;
  for (const id of nuevas) visible.provocadas.add(id);
  const siguen = provocadas.filter((senal) => visible.provocadas.has(senal.id));
  visible.provocadas = new Set(siguen.map((senal) => senal.id));
  if (habia && !siguen.length) decirUnRato('Arreglado: este libro ya no afecta a los demás.');
  return siguen;
}

const choca = (senal) => senal.tipo === 'choque';

function pintarCampana(recibidas) {
  const campana = $('vsenales');
  campana.hidden = !recibidas.length;
  campana.classList.toggle('choque', recibidas.some(choca));
  campana.setAttribute('aria-expanded', visible.recibidas);
  campana.replaceChildren(icono('campana'), cuantosAvisos(recibidas));
  campana.title = 'Otro libro de la saga ha cambiado algo que este usa. Pulsa para verlo.';
  campana.onclick = () => {
    visible.recibidas = !visible.recibidas;
    if (visible.recibidas) visible.provocadas.clear();
    pintarSenales();
  };
}

const cuantosAvisos = (recibidas) => plural(recibidas.length, 'aviso de otro libro', 'avisos de otros libros');

const cabecera = (titulo, alCerrar) =>
  el(
    'div',
    { class: 'cab' },
    el('h2', {}, titulo),
    el(
      'button',
      {
        class: 'cerrar',
        'aria-label': 'Cerrar',
        title: 'Cerrar',
        onclick: () => {
          alCerrar();
          pintarSenales();
        },
      },
      '×',
    ),
  );

const nombreDeLibro = ({ numero, titulo }) => `Libro ${numero}, «${titulo}»`;

/** Lo que tu cambio provoca, un punto por libro. */
function pintarProvocadas(caja, senales) {
  const porLibro = agruparPorLibro(senales),
    hayChoque = senales.some(choca),
    cuantos = porLibro.size,
    que = hayChoque ? 'Este cambio choca con' : 'Este cambio afecta a',
    elLibro = `${hayChoque ? ' el' : 'l'} libro ${senales[0].va.numero}`;
  caja.className = hayChoque ? 'choque' : '';
  caja.replaceChildren(
    cabecera(que + (cuantos === 1 ? elLibro : ` otros ${cuantos} libros`), () => visible.provocadas.clear()),
    el('ul', {}, ...[...porLibro].sort(([uno], [otro]) => uno - otro).map(([, suyas]) => filaProvocada(suyas))),
    el(
      'p',
      { class: 'dato' },
      (cuantos === 1 ? 'Ese libro ya tiene' : 'Esos libros ya tienen') +
        ' el aviso. Si lo arreglas o lo deshaces, se quita solo.',
    ),
  );
}

function agruparPorLibro(senales) {
  const grupos = new Map();
  for (const senal of senales) {
    const { numero } = senal.va;
    if (!grupos.has(numero)) grupos.set(numero, []);
    grupos.get(numero).push(senal);
  }
  return grupos;
}

function filaProvocada(senales) {
  const { va } = senales[0];
  return el(
    'li',
    { class: senales.some(choca) ? 'choque' : '' },
    el('b', {}, nombreDeLibro(va)),
    ...senales.map((senal) => el('p', {}, senal.texto + '.')),
    el(
      'div',
      { class: 'acciones' },
      el('button', { title: `Abre «${va.titulo}» ahí`, onclick: () => irAlLibro(va) }, `Ver en el libro ${va.numero}`),
    ),
  );
}

function pintarRecibidas(caja, senales) {
  const hayChoque = senales.some(choca);
  caja.className = hayChoque ? 'choque' : '';
  caja.replaceChildren(
    cabecera(cuantosAvisos(senales), () => (visible.recibidas = false)),
    el('ul', {}, ...senales.map(filaRecibida)),
    senales.filter((senal) => senal.tipo === 'cambio').length > 1
      ? el(
          'div',
          { class: 'acciones' },
          el('button', { onclick: () => darPorVisto() }, 'Dar por vistos todos los cambios'),
        )
      : '',
    hayChoque
      ? el('p', { class: 'dato' }, 'Los que chocan se quitan solos cuando los arregles, aquí o en el otro libro.')
      : '',
  );
}

const MAX_ESCENAS = 6;

function filaRecibida(senal) {
  const { archivo } = estado.historia,
    { id, tipo, de, desde, cosas } = senal,
    escenas = [...new Set(cosas.flatMap((cosa) => cosa.escenas))].slice(0, MAX_ESCENAS),
    { linea } = cosas[0];
  return el(
    'li',
    { class: tipo },
    el(
      'b',
      {},
      (choca(senal) ? 'Choca con un cambio en el ' : 'Ha cambiado el ') +
        de.map(nombreDeLibro).join(' y ').replace(/^L/, 'l'),
    ),
    el('small', {}, decirCuando(desde)),
    ...cosas.map((cosa) => el('p', {}, cosa.texto + '.')),
    el(
      'div',
      { class: 'acciones' },
      ...escenas.map((escena) =>
        el(
          'button',
          { title: 'Ir a esa escena de este libro', onclick: () => irAlLibro({ archivo, escena }) },
          escenaDe(escena) ? `Escena ${escena}` : 'Ver el trasfondo',
        ),
      ),
      !escenas.length && linea ? el('button', { onclick: () => irAlLibro({ archivo, linea }) }, 'Ver aquí') : null,
      el(
        'button',
        { title: 'Abre el libro que cambió', onclick: () => irAlLibro({ archivo: de[0].archivo }) },
        `Abrir el libro ${de[0].numero}`,
      ),
      tipo === 'cambio'
        ? el(
            'button',
            { class: 'fuerte', title: 'Ya lo he mirado: quita este aviso', onclick: () => darPorVisto(id) },
            'Visto',
          )
        : null,
    ),
  );
}

/** Sin id, todos los cambios. */
async function darPorVisto(id) {
  try {
    estado.historia.senales = await api('visto', { archivo: estado.historia.archivo, ...(id ? { id } : {}) });
    contarlo();
    pintarSenales();
  } catch (error) {
    decir(error.message);
  }
}

const UN_DIA = 24 * 60 * 60 * 1000;

function decirCuando(momento) {
  if (!momento) return '';
  const fecha = new Date(momento),
    hoy = new Date(),
    hora = fecha.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' }),
    dias = Math.round((new Date(hoy.toDateString()) - new Date(fecha.toDateString())) / UN_DIA),
    esDeOtroAnio = fecha.getFullYear() !== hoy.getFullYear();
  if (dias === 0) return `hoy, ${hora}`;
  if (dias === 1) return `ayer, ${hora}`;
  return fecha.toLocaleDateString('es', {
    day: 'numeric',
    month: 'long',
    ...(esDeOtroAnio ? { year: 'numeric' } : {}),
  });
}

export function preparar() {
  if (canal) canal.onmessage = alSaberDeOtraVentana;
  window.addEventListener('focus', () => {
    if (!estado.historia?.origen) refrescarSenales();
  });
}
