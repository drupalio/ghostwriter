/** La médium: qué sabe, siente y lleva cada personaje al empezar la escena, y qué sabe quien lee. */

import { api } from '../base/api.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { TIPO, losSecretos } from '../formularios/opciones.js';
import { escenaDe } from '../historia/datos.js';
import { decirPrediccion, hasta, pos, psiqueEn } from '../historia/momento.js';

let turno = 0; // si se cambia de escena mientras contesta, solo vale la última pregunta

export async function pintarMedium() {
  const panel = $('medium'),
    mio = ++turno,
    { historia } = estado;
  if (!estado.escena) {
    panel.replaceChildren(el('p', { class: 'dato' }, 'Elige una escena.'));
    return;
  }
  try {
    const archivo = encodeURIComponent(historia.archivo),
      personas = await api(`estado?archivo=${archivo}&escena=${encodeURIComponent(estado.escena)}`);
    if (mio !== turno) return;
    const escena = escenaDe(estado.escena),
      hayQueSaber = Object.keys(estado.historia.hilos).length + losSecretos().length;
    panel.replaceChildren(
      hayQueSaber ? elLector(escena.lector) : '',
      ...porTusReglas(),
      ...personas.map((persona) => tarjeta(persona, escena.situacion[persona.personaje])),
    );
  } catch (error) {
    if (mio === turno) panel.textContent = error.message;
  }
}

const dato = (texto) => el('span', {}, texto);

const elLector = ({ sabe, cree, mismos, hilos }) =>
  el(
    'div',
    { class: 'persona lector' },
    el('b', {}, 'El lector'),
    dato('Sabe: ' + (sabe.map((secreto) => estado.historia.secretos[secreto]).join('; ') || 'ningún secreto')),
    ...Object.values(cree || {}).map(decirCree),
    ...(mismos || []).map(([uno, otro]) => dato(`Sabe que ${uno} y ${otro} son la misma persona`)),
    dato('Espera respuesta: ' + (hilos.map((hilo) => estado.historia.hilos[hilo]).join('; ') || 'nada')),
  );

const tarjeta = (persona, situacion) =>
  el(
    'div',
    { class: 'persona' },
    el('b', {}, persona.personaje),
    ...cuerpo(situacion),
    dato(persona.edad),
    dato(persona.donde),
    dato('Sabe: ' + (persona.sabe.join('; ') || 'nada que conste')),
    ...porDentro(persona.personaje),
  );

/** Lo que arrastra: heridas, lo que lleva encima y las mentiras que cree. */
const cuerpo = ({ muerto, sufre, lleva, cree }) =>
  [
    muerto ? el('span', { style: 'color:var(--rojo)' }, `Ha muerto (escena ${muerto})`) : null,
    sufre.length ? dato('Sigue con: ' + sufre.join(', ')) : null,
    lleva.length ? dato('Lleva: ' + lleva.join(', ')) : null,
    ...Object.values(cree || {}).map(decirCree),
  ].filter(Boolean);

const decirCree = ({ texto, quien, escena }) => dato(`Cree: «${texto}», según ${quien} (escena ${escena})`);

/** De qué emoción viene y qué miedos, heridas y límites tiene al empezar la escena. */
function porDentro(persona) {
  const antes = pos(estado.escena) - 1,
    suyas = estado.historia.emociones.filter((emocion) => emocion.quien === persona && emocion.escena != null),
    ultima = hasta(suyas, antes).at(-1),
    pesa = psiqueEn(persona, antes).filter(
      (rasgo) => !rasgo.vencido && ['miedo', 'herida', 'limite'].includes(rasgo.tipo),
    );
  return [
    ultima ? dato(`Viene de sentir ${ultima.emocion} (escena ${ultima.escena})`) : null,
    ...pesa.map((rasgo) => dato(`${TIPO[rasgo.tipo]}: ${rasgo.texto}`)),
  ].filter(Boolean);
}

/** Lo que las reglas del mundo predicen para esta escena. */
function porTusReglas() {
  const { predicciones } = estado.historia.momentos[pos(estado.escena)];
  if (!predicciones.length) return [];
  const linea = (titulo, unas) => (unas.length ? dato(titulo + unas.map(decirPrediccion).join('; ')) : null);
  return [
    el(
      'div',
      { class: 'persona' },
      el('b', {}, 'Por tus reglas'),
      linea(
        'Debería pasar: ',
        predicciones.filter(({ seguro }) => seguro),
      ),
      linea(
        'Podría pasar: ',
        predicciones.filter(({ seguro }) => !seguro),
      ),
    ),
  ];
}
