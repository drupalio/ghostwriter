/**
 * La ventana de versiones: qué página enseña, sus mensajes y los datos que comparten las páginas.
 *
 * No conoce las páginas: versiones.js le dice con ponerPaginas() qué función da el contenido de cada una.
 */

import { api } from '../base/api.js';
import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';

export const ventana = {
  pagina: 'lista', // lista, copia o recuperar
  datos: null, // lo que contesta /api/versiones
  automaticas: false, // ver también las versiones automáticas
  lugares: [], // dónde puede haber copias que recuperar
};

let paginas;

/** `funciones`: { página: función que devuelve su contenido }. */
export function ponerPaginas(funciones) {
  paginas = funciones;
}

export function pintarVentana() {
  ponerEnVentana(...paginas[ventana.pagina]());
}

export function ponerEnVentana(...contenido) {
  $('dver-c').replaceChildren(...contenido.filter(Boolean));
}

/** Pasa a esa página, abriendo la ventana si no lo estaba. */
export function irAPagina(pagina) {
  ventana.pagina = pagina;
  decirEnVentana('');
  pintarVentana();
  if (!$('dver').open) $('dver').showModal();
}

export const cerrarVentana = () => $('dver').close();

/** En verde si es información, en rojo si no. Sin texto, lo quita. */
export function decirEnVentana(texto, esInformacion) {
  const mensaje = $('dver-msg');
  mensaje.hidden = !texto;
  mensaje.textContent = texto || '';
  mensaje.className = esInformacion ? 'info' : '';
}

export async function pedirVersiones() {
  ventana.datos = await api('versiones?archivo=' + encodeURIComponent(estado.historia.archivo));
}

const MINUTO = 60;
const HORA = 60 * MINUTO;

/** «hace un momento», «hace 5 min», «hoy, 10:30», «ayer, 10:30», «3 dic, 10:30»… */
export function haceCuanto(iso) {
  if (!iso) return '';
  const fecha = new Date(iso),
    ahora = new Date(),
    segundos = (ahora - fecha) / 1000,
    ayer = new Date(ahora);
  ayer.setDate(ahora.getDate() - 1);
  if (segundos < 1.5 * MINUTO) return 'hace un momento';
  if (segundos < HORA) return `hace ${Math.round(segundos / MINUTO)} min`;
  const hora = fecha.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' }),
    esElMismoDia = (otra) => fecha.toDateString() === otra.toDateString();
  if (esElMismoDia(ahora)) return `hoy, ${hora}`;
  if (esElMismoDia(ayer)) return `ayer, ${hora}`;
  const siNoEsEste = fecha.getFullYear() !== ahora.getFullYear() ? { year: 'numeric' } : {};
  return `${fecha.toLocaleDateString('es', { day: 'numeric', month: 'short', ...siNoEsEste })}, ${hora}`;
}
