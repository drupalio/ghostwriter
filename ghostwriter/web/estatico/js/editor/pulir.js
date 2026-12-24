/**
 * Pulir una escena: lo que ven en ella el estilo, el auditor y el crítico. Cada cosa se arregla reescribiendo o se
 * descarta diciendo por qué.
 */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { decir, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { area, centrarCursor, seleccionar } from './area.js';
import { cambiarDeTexto } from './ir.js';

let revisando = null; // la escena que está leyendo la IA

/** `revision`: { abiertos: [{ id, motivo, cita }], revisada } · `repintar`: vuelve a pedir la escena. */
export function pulir(escena, { abiertos, revisada }, repintar) {
  const cuantas = abiertos.length ? plural(abiertos.length, 'cosa', 'cosas') : 'nada',
    nadaQueVer = revisada ? 'Nada que pulir.' : 'El estilo está bien. El auditor y el crítico aún no la han leído.';
  return el(
    'details',
    { class: 'pulir', open: abiertos.length > 0 },
    el(
      'summary',
      { class: 'dato' },
      conSuNombre(`Pulir la escena: ${cuantas}`) + (revisada ? '' : ' · sin revisar con IA'),
    ),
    abiertos.length
      ? el('ul', {}, ...abiertos.map((nota) => laNota(nota, repintar)))
      : el('p', { class: 'dato' }, nadaQueVer),
    botonDeRevisar(escena, revisada, repintar),
  );
}

const REVISANDO = 'Revisando… (un minuto)';

function botonDeRevisar(escena, revisada, repintar) {
  const { md, archivo } = estado.editor,
    sinGuardar = !!md && md.texto !== md.original;
  const texto = revisada ? 'Revisar otra vez con IA' : 'Revisar con IA';
  return el(
    'button',
    {
      class: 'mas',
      disabled: !!revisando || sinGuardar,
      title: sinGuardar ? 'Guarda antes: se revisa lo guardado' : '',
      onclick: async ({ currentTarget: boton }) => {
        revisando = escena;
        boton.disabled = true;
        boton.textContent = REVISANDO;
        try {
          await api('revisar', { archivo, escena });
          decir(conSuNombre('Escena revisada.'), true);
        } catch (error) {
          decir(error.message);
        } finally {
          revisando = null;
          repintar();
        }
      },
    },
    revisando === escena ? REVISANDO : texto,
  );
}

const laNota = (nota, repintar) =>
  el(
    'li',
    {},
    el('button', { class: 'ir', title: 'Ver en el texto', onclick: () => verCita(nota.cita) }, nota.motivo),
    nota.cita ? el('small', {}, `«${nota.cita}»`) : null,
    el(
      'button',
      {
        class: 'mini',
        title: 'Si no se va a arreglar, di por qué',
        onclick: () => descartarNota(nota, repintar),
      },
      'Descartar…',
    ),
  );

async function descartarNota({ id, motivo }, repintar) {
  const porque = el('textarea', {
    rows: 3,
    placeholder: 'Por qué se queda así (por ejemplo: está así a propósito)',
  });
  if (!(await preguntar('Dejarlo como está', 'Descartar', el('p', {}, motivo), porque))) return;
  try {
    await api('descartar_nota', { archivo: estado.editor.archivo, id, motivo: porque.value });
    repintar();
  } catch (error) {
    decir(error.message);
  }
}

// Ver una cita en el texto

/** Selecciona la cita en el manuscrito; si no está entera, su principio. */
function verCita(cita) {
  const buscada = (cita || '').replace(/^[…\s]+|[…\s]+$/g, '').replace(/\s+/g, ' ');
  if (!buscada || !estado.editor.md) return;
  if (estado.editor.cual !== 'md') cambiarDeTexto('md');
  const { leido, posiciones } = comoSeLee(area().value);
  for (const trozo of [buscada, buscada.slice(0, 30)]) {
    const donde = leido.indexOf(trozo);
    if (donde < 0) continue;
    area().focus();
    seleccionar(posiciones[donde], posiciones[donde + trozo.length - 1] + 1);
    return centrarCursor();
  }
}

/** El texto como lo ve el lector, sin anotaciones y con los espacios juntos, y de dónde sale cada letra. */
function comoSeLee(texto) {
  const posiciones = [];
  let leido = '';
  for (const { 0: trozo, index } of texto.matchAll(/\[\[[\s\S]*?\]\]|<!--[\s\S]*?-->|\s+|[\s\S]/g)) {
    const letra = trozo.trim() ? trozo : ' ';
    if (letra.length > 1) continue; // una anotación o una nota
    if (letra === ' ' && leido.endsWith(' ')) continue;
    leido += letra;
    posiciones.push(index);
  }
  return { leido, posiciones };
}
