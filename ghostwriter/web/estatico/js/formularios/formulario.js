/** El diálogo para añadir una ficha o un hecho, sin escribir el lenguaje a mano. */

import { preguntar } from '../base/dialogos.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { comillas, losPersonajes } from './opciones.js';
import { ESCENA, GRUPOS } from './tablas.js';
import { cambiar } from '../historia/cambios.js';

/**
 * Pregunta los datos y añade la línea a la historia.
 *
 *   tipos    FICHA o ESCENA
 *   empezar  el tipo que sale elegido; si falta, el primero
 *   valores  lo que ya se sabe de cada campo; null, lo que no
 *   destino  qué hacer con la línea en vez de añadirla (el Editor la escribe donde está el cursor)
 */
export async function hechoNuevo(tipos, empezar, valores = [], destino = null) {
  const deEscena = tipos === ESCENA,
    tipo = elegirTipo(tipos),
    zona = el('div'),
    cita = el('input', { placeholder: 'Copia aquí la frase, si la hay' });
  let campos = [];
  if (empezar) tipo.value = empezar;
  tipo.onchange = () => {
    campos = ponerCampos(zona, tipos[tipo.value].pide);
  };
  tipo.onchange();
  valores.forEach((valor, i) => {
    if (valor != null) campos[i].value = valor;
  });
  const acepta = await preguntar(
    deEscena ? 'Añadir hecho' : 'Añadir ficha',
    'Añadir',
    el('label', {}, 'Tipo', tipo),
    zona,
    deEscena && !destino ? el('label', {}, 'Frase del texto (opcional)', cita) : '',
    deEscena && destino
      ? el(
          'p',
          { class: 'dato', style: 'margin:0' },
          'Si antes seleccionas una frase del texto, el hecho queda pegado a ella y esa frase es su prueba.',
        )
      : '',
  );
  $('dok').disabled = false;
  if (!acepta) return;
  const linea = tipos[tipo.value].escribe(campos.map((campo) => campo.value.trim()));
  if (destino) return destino(linea);
  cambiar({ accion: 'anadir', escena: deEscena ? estado.escena : null, texto: linea + escribirCita(cita.value) });
}

function elegirTipo(tipos) {
  const opcion = (tipo) => el('option', { value: tipo }, tipo);
  return el(
    'select',
    {},
    ...(tipos === ESCENA
      ? Object.entries(GRUPOS).map(([grupo, suyos]) => el('optgroup', { label: grupo }, ...suyos.map(opcion)))
      : Object.keys(tipos).map(opcion)),
  );
}

/** Pone los campos de un tipo en la zona y los devuelve. Si no hay nada que elegir en uno, no deja aceptar. */
function ponerCampos(zona, pide) {
  const campos = pide.map(crearCampo),
    faltaAlgo = pide.some(([, de, opcional]) => !opcional && typeof de === 'function' && !de().length),
    personajes = campos.filter((_, i) => pide[i][1] === losPersonajes && !pide[i][2]);
  if (personajes.length === 2) personajes[1].selectedIndex = 1; // el segundo personaje, otro que el primero
  $('dok').disabled = faltaAlgo;
  zona.replaceChildren(
    ...campos.map((campo, i) => el('label', {}, pide[i][0], campo)),
    faltaAlgo ? el('p', { class: 'dato' }, 'Antes tienes que añadirlo en Fichas.') : '',
  );
  return campos;
}

function crearCampo([, de, opcional]) {
  if (typeof de !== 'function') return el('input', { placeholder: de || '', required: !opcional });
  return el(
    'select',
    {},
    opcional ? el('option', { value: '' }, 'Ninguno') : null,
    ...de().map((opcion) => el('option', { value: opcion }, opcion)),
  );
}

function escribirCita(frase) {
  const limpia = comillas(frase.trim().replace(/^[«"“]|[»"”]$/g, ''));
  return limpia ? ` | "${limpia}"` : '';
}
