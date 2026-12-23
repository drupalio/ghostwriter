/** Lo que es cierto en la escena del cursor: quién está, qué sabe, lleva y sufre cada uno, y qué espera el lector. */

import { api } from '../base/api.js';
import { $, el } from '../base/dom.js';
import { edicion, estado } from '../base/estado.js';
import { comprobaciones } from './comprobar.js';
import { pulir } from './pulir.js';
import { textosDeAhora } from './textos.js';

let pintada = null; // de qué escena y de qué texto es lo que se ve, para no pedirlo otra vez con cada tecla

/** Que se vuelva a pedir aunque sea la misma escena. */
export function olvidarEscena() {
  pintada = null;
}

export async function pintarEstadoDeEscena(id) {
  const caja = $('ed-estado');
  if (!id) {
    olvidarEscena();
    return caja.replaceChildren();
  }
  const { ghost, md } = estado.editor.comprobado || {},
    esta = [id, ghost?.length, md?.length].join('|');
  if (esta === pintada) return;
  pintada = esta;
  if (estado.editor.diagnosticos.some(({ clase }) => clase === 'error'))
    return caja.replaceChildren(dato('Arregla el error para ver el estado.'));
  const cuantasVan = comprobaciones,
    haCambiado = () => cuantasVan !== comprobaciones;
  try {
    const situacion = await api('estado_en', { ...textosDeAhora(), escena: id });
    if (haCambiado() || pintada !== esta || !estado.editor) return; // el cursor ya está en otra escena
    edicion.presentes = situacion.presentes;
    caja.replaceChildren(...partes(id, situacion));
  } catch (error) {
    if (!haCambiado()) caja.replaceChildren(dato(error.message));
  }
}

const dato = (texto) => el('p', { class: 'dato' }, texto);

function partes(id, { cuando, lugar, presentes, gente, lector, reglas, revision }) {
  const estan = gente.filter(({ personaje }) => presentes.includes(personaje)),
    faltan = gente.filter(({ personaje }) => !presentes.includes(personaje)),
    repintar = () => {
      olvidarEscena();
      pintarEstadoDeEscena(id);
    };
  return [
    dato([cuando, lugar].filter(Boolean).join(' · ')),
    ...(estan.length ? estan.map(personaje) : [dato('Nadie presente anotado.')]),
    ...(faltan.length || lector.sabe.length || lector.hilos.length || reglas.length
      ? [losDemas(faltan, lector, reglas)]
      : []),
    ...(revision?.escrita ? [pulir(id, revision, repintar)] : []),
  ];
}

const personaje = ({ personaje: nombre, tambien, edad, donde, lleva, sufre, sabe, cree }) =>
  el(
    'div',
    { class: 'quien' },
    el('b', {}, nombre + (tambien ? ` (también ${tambien.join(', ')})` : '')),
    ' ',
    [edad, (donde || '').replace(' (en escena)', '')].filter(Boolean).join(' · '),
    lleva.length ? el('div', {}, 'Lleva ' + lleva.join(', ')) : null,
    sufre.length ? el('div', {}, 'Sufre ' + sufre.join(', ')) : null,
    sabe.length ? el('div', {}, 'Sabe: ' + sabe.join('; ')) : null,
    cree ? el('div', {}, 'No sabe la verdad y cree otra cosa. ' + cree.join('; ')) : null,
  );

const losDemas = (faltan, lector, reglas) =>
  el(
    'details',
    {},
    el('summary', { class: 'dato' }, 'Más: los demás, el lector, las reglas'),
    ...faltan.map(personaje),
    dato(loDelLector(lector)),
    reglas.length
      ? dato('Reglas en marcha: ' + reglas.map(({ suceso, seguro }) => suceso + (seguro ? '' : ' (quizá)')).join('; '))
      : null,
  );

function loDelLector({ sabe, mismos = [], cree, hilos }) {
  const secretos = [...sabe, ...mismos].join('; ') || 'ningún secreto',
    engano = cree ? `Le han contado otra cosa: ${cree.join('; ')}. ` : '';
  return `El lector sabe: ${secretos}. ${engano}Espera respuesta: ${hilos.join('; ') || 'nada'}.`;
}
