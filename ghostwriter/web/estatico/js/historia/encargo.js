/**
 * «Cuenta qué quieres»: la IA de este equipo lee el encargo y propone de qué tipo es el texto y lo que pides para él.
 *
 * Solo propone: se cambia en el mismo diálogo, y quien crea el texto es nueva.js. Lo que contesta /api/encargo está en
 * ghostwriter/taller/encargos.py.
 */

import { api } from '../base/api.js';
import { el } from '../base/dom.js';

/** `alProponer(propuesta)`: para elegirla en el diálogo. `nombreDeForma(clave)`: «Soneto». */
export function leerEncargo({ alProponer, nombreDeForma }) {
  let propuesta = null,
    quitadas = new Set(),
    elegida = null;
  const cuenta = el('textarea', {
      id: 'enc-cuenta',
      rows: 2,
      placeholder: 'Por ejemplo: algo triste para mi abuelo, que rime',
    }),
    dice = el('div', { class: 'enc-dice', 'aria-live': 'polite' }),
    boton = el('button', { type: 'button', id: 'enc-proponer', onclick: proponer }, 'Proponer qué es');

  async function proponer() {
    boton.disabled = true;
    dice.replaceChildren(el('p', {}, 'Leyendo tu encargo…'));
    try {
      propuesta = await api('encargo', { cuenta: cuenta.value });
      quitadas = new Set();
      alProponer(propuesta);
      pintar();
    } catch (error) {
      propuesta = null;
      dice.replaceChildren(el('p', { class: 'mal' }, `${enFrase(error.message)}. Puedes elegirlo tú aquí abajo.`));
    } finally {
      boton.disabled = false;
    }
  }

  const loSuyo = () => propuesta?.segun?.[elegida] ?? { pide: [], avisos: [] };
  const loQueQueda = () => loSuyo().pide.filter(({ dimension }) => !quitadas.has(dimension));

  function pintar() {
    if (!propuesta) return;
    dice.replaceChildren(
      el('p', {}, ...loQuePropone(propuesta, nombreDeForma)),
      ...loSuyo().avisos.map((aviso) => el('p', { class: 'mal' }, `${aviso}.`)),
      el('ul', {}, ...loQueQueda().map((cosa) => loPedido(cosa, quitar))),
    );
  }

  function quitar(dimension) {
    quitadas.add(dimension);
    pintar();
    boton.focus();
  }

  return {
    campo: el('div', { class: 'encargo' }, el('label', {}, 'Cuenta qué quieres (opcional)', cuenta), boton, dice),
    /** La clase de texto que está elegida en el diálogo: lo que se pide se cuenta de otra manera en cada una. */
    para(clase) {
      elegida = clase;
      pintar();
    },
    texto: () => cuenta.value.trim(),
    pide: () => Object.fromEntries(loQueQueda().map(({ dimension, valor }) => [dimension, valor])),
  };
}

const enFrase = (dicho) => dicho[0].toUpperCase() + dicho.slice(1);

function loQuePropone({ aun_no: aunNo, clase, es, forma }, nombreDeForma) {
  if (aunNo) return [`Todavía no sé escribir ${aunNo}. Si te sirve otra cosa, elígela aquí abajo.`];
  if (!clase) return ['No me queda claro qué quieres: ¿un cuento, una carta, un ensayo? Elígelo aquí abajo.'];
  const conForma = forma ? `, con forma de ${nombreDeForma(forma).toLowerCase()}` : '';
  return ['Te propongo ', el('b', {}, `${es}${conForma}`), '. Si no es eso, cámbialo aquí abajo.'];
}

const loPedido = ({ dimension, nombre, valor, dice }, quitar) =>
  el(
    'li',
    {},
    `${nombre}: ${valor} `,
    String(valor) === dice ? null : el('small', {}, `«${dice}»`),
    el(
      'button',
      { type: 'button', class: 'es-enlace', 'aria-label': `Quitar ${nombre}`, onclick: () => quitar(dimension) },
      'Quitar',
    ),
  );
