/** Los botones que abren la ventana de versiones y los avisos de la cabecera. */

import { api } from '../base/api.js';
import { $, decir } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { soltar } from '../base/pantalla.js';
import { paginaDeCopia } from './copia.js';
import { guardarVersion, paginaDeVersiones } from './lista.js';
import { paginaDeRecuperar } from './recuperar.js';
import { decirEnVentana, irAPagina, pedirVersiones, ponerPaginas, ventana } from './ventana.js';

const AVISO_DE_COPIA = { error: '⚠ La copia falló', vieja: '⚠ Copia antigua', falta: '⚠ Sin copia' };

/** En qué borrador se está y si falta la copia de seguridad. */
export function pintarCabeceraVersiones() {
  const { borrador, aviso } = estado.historia?.versiones || {},
    boton = $('vborr'),
    deCopia = $('vaviso');
  boton.hidden = !borrador;
  boton.textContent = borrador ? `Borrador: ${borrador}` : '';
  deCopia.hidden = !aviso;
  deCopia.textContent = aviso ? AVISO_DE_COPIA[aviso.nivel] || AVISO_DE_COPIA.falta : '';
  deCopia.title = aviso ? `${aviso.texto}. Pulsa para elegir dónde copiar.` : '';
}

async function abrirVersiones(pagina = 'lista') {
  $('menu').open = false;
  if (!estado.historia) return decir('Abre antes una historia.');
  if (await prepararVersiones()) irAPagina(ventana.datos.git ? 'lista' : pagina);
}

/** Guarda lo escrito y pide las versiones. Contesta si se puede seguir. */
async function prepararVersiones() {
  if (!(await soltar())) return false;
  try {
    await pedirVersiones();
    return true;
  } catch (error) {
    decir(error.message);
    return false;
  }
}

export async function abrirRecuperar() {
  $('menu').open = false;
  try {
    ventana.lugares = (await api('recuperables', { origen: '' })).lugares;
  } catch (error) {
    return decir(error.message);
  }
  irAPagina('recuperar');
}

async function nuevaVersion() {
  if (!estado.historia || !(await prepararVersiones())) return;
  if (ventana.datos.git) abrirVersiones();
  else guardarVersion();
}

const DE_LA_CINTA = {
  nueva: nuevaVersion,
  lista: () => abrirVersiones(),
  copia: () => abrirVersiones('copia'),
  recuperar: abrirRecuperar,
};

export function preparar() {
  ponerPaginas({ lista: paginaDeVersiones, copia: paginaDeCopia, recuperar: paginaDeRecuperar });
  $('dver').onclose = () => decirEnVentana('');
  $('m-versiones').onclick = $('vborr').onclick = () => abrirVersiones();
  $('m-copia').onclick = $('vaviso').onclick = () => abrirVersiones('copia');
  $('m-recuperar').onclick = abrirRecuperar;
  for (const boton of document.querySelectorAll('#ed-formato [data-ver]'))
    boton.onclick = () => (DE_LA_CINTA[boton.dataset.ver] || DE_LA_CINTA.lista)();
}
