/** La página principal de la ventana: en qué borrador se está, las versiones guardadas y cómo va la copia. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { esMac, esWindows } from '../base/equipo.js';
import { estado } from '../base/estado.js';
import { refrescarHistoria } from '../historia/abrir.js';
import { borrarBorrador, cambiarBorrador, nuevoBorrador, quedarseBorrador } from './borradores.js';
import { compararVersion, volverVersion } from './comparar.js';
import { cerrarVentana, decirEnVentana, haceCuanto, irAPagina, pintarVentana, ventana } from './ventana.js';

export function paginaDeVersiones() {
  const { datos } = ventana;
  if (datos.git) return faltaGit();
  return [
    el('h1', {}, `Versiones de «${estado.historia.titulo}»`),
    ...losBorradores(),
    el(
      'div',
      { class: 'ver-fila' },
      el(
        'span',
        { class: 't' },
        datos.cambios ? 'Hay cambios desde la última versión.' : 'Todo está guardado en la última versión.',
      ),
      el('button', { class: 'fuerte', onclick: guardarVersion }, 'Guardar versión…'),
    ),
    ...lasVersiones(),
    laCopia(),
    el('div', { class: 'fin' }, el('button', { onclick: cerrarVentana }, 'Cerrar')),
  ];
}

/** Las versiones usan git, que en un Mac viene con las herramientas de Apple. */
function faltaGit() {
  return [el('h1', {}, 'Versiones'), el('p', {}, ventana.datos.git), ...(esMac ? gitDeApple() : gitDeOtros())];
}

function gitDeOtros() {
  const como = esWindows
    ? 'Es gratis: descárgalo de git-scm.com e instálalo dejando todo como viene.'
    : 'Es gratis: instálalo desde la tienda de programas de tu sistema, o en la terminal con «sudo apt install git».';
  return [
    el('p', { class: 'dato' }, `${como} Cuando acabe, vuelve a abrir este panel.`),
    el('div', { class: 'fin' }, el('button', { onclick: cerrarVentana }, 'Cerrar')),
  ];
}

function gitDeApple() {
  const instalar = async () => {
    try {
      await api('instalar_git', {});
      cerrarVentana();
      decir('Sigue los pasos del instalador de Apple. Cuando acabe, vuelve a abrir Versiones.', true);
    } catch (error) {
      decirEnVentana(error.message);
    }
  };
  return [
    el(
      'p',
      { class: 'dato' },
      'El botón abre el instalador de Apple (gratis, unos minutos). Cuando acabe, vuelve a abrir este panel.',
    ),
    el(
      'div',
      { class: 'fin' },
      el('button', { onclick: cerrarVentana }, 'Cerrar'),
      el('button', { class: 'fuerte', onclick: instalar }, 'Instalar las herramientas de Apple'),
    ),
  ];
}

function losBorradores() {
  const { borrador, borradores } = ventana.datos,
    enBorrador = borrador !== 'principal',
    elegido = el(
      'select',
      { 'aria-label': 'Borrador en el que estás', onchange: () => cambiarBorrador(elegido.value) },
      ...borradores.map(({ id, titulo }) => el('option', { value: id, selected: id === borrador }, titulo)),
    );
  return [
    el(
      'div',
      { class: 'ver-fila' },
      el('span', {}, 'Estás en'),
      elegido,
      el('button', { onclick: nuevoBorrador }, 'Nuevo borrador…'),
      enBorrador ? el('button', { onclick: quedarseBorrador }, 'Quedarme con este borrador') : null,
      borradores.length > 1 ? el('button', { onclick: borrarBorrador }, 'Borrar un borrador…') : null,
    ),
    el(
      'p',
      { class: 'dato' },
      enBorrador
        ? 'Es un borrador aparte: lo que cambies aquí no toca la historia principal.'
        : '¿Quieres probar un cambio grande sin tocar tu texto? Abre un borrador aparte.',
    ),
  ];
}

/** Las automáticas se esconden, menos las «Antes de…»: son puntos a los que volver. */
function lasVersiones() {
  const todas = ventana.datos.versiones;
  if (!todas.length)
    return [
      el(
        'p',
        { class: 'dato' },
        'Aún no hay versiones. Ghostwriter guarda una automática cada media hora de trabajo, y las tuyas, con nombre, cuando pulsas «Guardar versión».',
      ),
    ];
  const conNombre = todas.filter(({ automatica, titulo }) => !automatica || titulo !== 'Automática'),
    escondidas = todas.length - conNombre.length,
    vistas = ventana.automaticas || !conNombre.length ? todas : conNombre;
  return [
    el('ol', { class: 'ver-lista' }, ...vistas.map(renglonDeVersion)),
    conNombre.length && escondidas
      ? el(
          'label',
          {},
          el('input', {
            type: 'checkbox',
            checked: ventana.automaticas,
            onchange: (evento) => {
              ventana.automaticas = evento.target.checked;
              pintarVentana();
            },
          }),
          `Ver también las automáticas (${escondidas})`,
        )
      : null,
  ];
}

function renglonDeVersion(version) {
  const { titulo, cuando, automatica } = version;
  return el(
    'li',
    {},
    el(
      'span',
      { class: 't' },
      el('b', { class: automatica ? 'auto' : '' }, titulo),
      el('small', {}, ` · ${haceCuanto(cuando)}${automatica ? ' · automática' : ''}`),
    ),
    el('button', { onclick: () => compararVersion(version) }, 'Comparar con ahora'),
    el('button', { onclick: () => volverVersion(version) }, 'Volver a esta'),
  );
}

function laCopia() {
  const { carpeta, remoto, lugares, copiando, aviso, cuando } = ventana.datos.copia,
    nombreDe = (ruta) => lugares.find((lugar) => lugar.ruta === ruta)?.nombre || ruta.split('/').filter(Boolean).pop(),
    donde = [carpeta && nombreDe(carpeta), remoto && 'tu repositorio'].filter(Boolean).join(' y ');
  let comoVa = `Copia en ${donde}: ${haceCuanto(cuando)}.`;
  if (aviso) comoVa = `${aviso.texto}.`;
  if (copiando) comoVa = `Copiando en ${donde}…`;
  return el(
    'div',
    { class: 'ver-pie' + (aviso ? ' aviso' : '') },
    el('span', { class: 't' }, comoVa),
    el('button', { onclick: () => irAPagina('copia') }, donde ? 'Copia de seguridad…' : 'Elegir dónde copiar…'),
  );
}

export async function guardarVersion() {
  const nombre = el('input', { required: true, maxlength: 80, placeholder: 'Primer borrador completo' }),
    guardar = await preguntar(
      'Guardar versión',
      'Guardar',
      el('p', {}, 'Guarda cómo está ahora tu texto, con un nombre, para volver a ello cuando quieras.'),
      el('label', {}, 'Nombre', nombre),
    ),
    titulo = nombre.value.trim(),
    avisar = (texto, esInformacion) =>
      $('dver').open ? decirEnVentana(texto, esInformacion) : decir(texto, esInformacion);
  if (!guardar || !titulo) return;
  try {
    ventana.datos = await api('version', { archivo: estado.historia.archivo, titulo: nombre.value });
    await refrescarHistoria();
    if ($('dver').open) pintarVentana();
    avisar(`Versión «${titulo}» guardada.`, true);
  } catch (error) {
    avisar(error.message);
  }
}
