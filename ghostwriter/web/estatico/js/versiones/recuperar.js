/** La página que trae una historia desde la copia de seguridad, con sus versiones y borradores. */

import { api } from '../base/api.js';
import { decir, el } from '../base/dom.js';
import { abrir, archivos } from '../historia/abrir.js';
import { elegirLugar } from './lugares.js';
import { cerrarVentana, decirEnVentana, ventana } from './ventana.js';

export function paginaDeRecuperar() {
  const { lugares } = ventana,
    { opciones, otra, valor } = elegirLugar({
      nombre: 'origen',
      lugares,
      ejemplo: 'Una carpeta, o la dirección del repositorio',
    }),
    encontradas = el('div', {});
  return [
    el('h1', {}, 'Recuperar una copia'),
    el(
      'p',
      {},
      'Trae una historia, con todas sus versiones y borradores, desde tu copia de seguridad: la carpeta donde se copiaba o el repositorio.',
    ),
    opciones,
    el('label', {}, lugares.length ? 'U otra carpeta o repositorio' : 'Carpeta o repositorio', otra),
    el(
      'div',
      { class: 'fin' },
      el('button', { onclick: cerrarVentana }, 'Cerrar'),
      el('button', { class: 'fuerte', onclick: () => buscar(valor(), encontradas) }, 'Buscar historias'),
    ),
    encontradas,
  ];
}

async function buscar(origen, encontradas) {
  if (!origen) return decirEnVentana('Elige dónde está la copia.');
  decirEnVentana('Buscando…', true);
  try {
    const { historias } = await api('recuperables', { origen });
    decirEnVentana('');
    encontradas.replaceChildren(
      historias.length
        ? el('ul', { class: 'ver-lista' }, ...historias.map((una) => renglonDeHistoria(una, origen)))
        : el('p', {}, 'Ahí no hay copias de Ghostwriter.'),
    );
  } catch (error) {
    decirEnVentana(error.message);
  }
}

const renglonDeHistoria = ({ historia, existe }, origen) =>
  el(
    'li',
    {},
    el('span', { class: 't' }, historia),
    existe
      ? el('small', {}, 'ya la tienes en este equipo')
      : el('button', { class: 'fuerte', onclick: () => recuperar(origen, historia) }, 'Recuperar'),
  );

async function recuperar(origen, historia) {
  try {
    await api('recuperar', { origen, historia });
    await archivos();
    cerrarVentana();
    await abrir(historia);
    decir(`Recuperada «${historia}», con todas sus versiones y borradores.`, true);
  } catch (error) {
    decirEnVentana(error.message);
  }
}
