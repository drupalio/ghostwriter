/** Comparar una versión con lo de ahora, y volver a ella. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { recargarHistoria } from '../historia/abrir.js';
import { decirEnVentana, haceCuanto, irAPagina, ponerEnVentana, ventana } from './ventana.js';

export async function compararVersion(version) {
  let diferencias;
  try {
    diferencias = await api(`comparar?archivo=${encodeURIComponent(estado.historia.archivo)}&viejo=${version.id}`);
  } catch (error) {
    return decirEnVentana(error.message);
  }
  decirEnVentana('');
  const { resumen, escenas, fichas, otros } = diferencias,
    cambiadas = escenas.filter((escena) => escena.estado !== 'igual'),
    iguales = escenas.length - cambiadas.length,
    sinCambios = iguales ? `; ${plural(iguales, 'escena sin cambios', 'escenas sin cambios')}` : '';
  ponerEnVentana(
    el('button', { onclick: () => irAPagina('lista') }, '← Versiones'),
    el('h1', {}, `De «${version.titulo}» a ahora`),
    el(
      'p',
      { class: 'dato' },
      `${haceCuanto(version.cuando)} → ahora. ${conSuNombre(resumen + sinCambios)}. `,
      cambiadas.length ? 'En rojo, lo que tenía esa versión y ya no está; en verde, lo nuevo.' : '',
    ),
    ...cambiadas.map(escenaCambiada),
    fichas.length ? fichasCambiadas(fichas) : null,
    otros.length ? el('p', { class: 'dato' }, 'También cambió: ' + otros.join(', ') + '.') : null,
    el(
      'div',
      { class: 'fin' },
      el('button', { onclick: () => irAPagina('lista') }, 'Cerrar comparación'),
      el('button', { class: 'fuerte', onclick: () => volverVersion(version) }, 'Volver a esta versión'),
    ),
  );
}

const igual = (texto) => el('span', { class: 'ig' }, texto);

function escenaCambiada({ id, titulo, antes, estado: comoEsta, frases, anotaciones: { mas, menos } }) {
  return el(
    'section',
    { class: 'cmp' },
    el(
      'h3',
      {},
      `${conSuNombre('Escena')} ${id} · ${titulo} `,
      el('span', { class: 'est ' + comoEsta }, comoEsta),
      antes ? el('small', {}, ` antes «${antes}»`) : null,
    ),
    frases?.length ? el('p', { class: 'frases' }, ...frases.flatMap((frase) => [fraseComparada(frase), ' '])) : null,
    mas.length || menos.length
      ? el(
          'p',
          { class: 'dato' },
          'Anotaciones: ',
          ...mas.map((texto) => el('ins', {}, `+ ${texto} `)),
          ...menos.map((texto) => el('del', {}, `− ${texto} `)),
        )
      : null,
  );
}

function fraseComparada([signo, frase]) {
  if (signo === '…') return igual('[…]');
  if (signo === '-') return el('del', {}, frase);
  return signo === '+' ? el('ins', {}, frase) : igual(frase);
}

function fichasCambiadas(fichas) {
  const linea = ([signo, ficha]) => {
    if (signo === '…') return igual('…\n');
    return signo === '+' ? el('ins', {}, `+ ${ficha}\n`) : el('del', {}, `− ${ficha}\n`);
  };
  return el(
    'section',
    { class: 'cmp' },
    el('h3', {}, 'Fichas y reglas'),
    el('pre', { class: 'lineas' }, ...fichas.map(linea)),
  );
}

export async function volverVersion({ id, titulo, cuando }) {
  const volver = await preguntar(
    'Volver a esta versión',
    'Volver a esta versión',
    el('p', {}, `Tu historia volverá a estar como en «${titulo}» (${haceCuanto(cuando)}).`),
    el(
      'p',
      { class: 'dato' },
      'Lo que tienes ahora se guarda antes como versión, así que puedes volver a ello. Deshacer empezará de cero.',
    ),
  );
  if (!volver) return;
  try {
    ventana.datos = await api('volver', { archivo: estado.historia.archivo, version: id });
    await recargarHistoria();
    irAPagina('lista');
    decirEnVentana(`Has vuelto a «${titulo}». Lo de antes está en «Antes de volver a…».`, true);
  } catch (error) {
    decirEnVentana(error.message);
  }
}
