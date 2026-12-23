/** Los diálogos de las reglas: escribir una nueva y marcar que un suceso ocurre en una escena. */

import { preguntar } from '../base/dialogos.js';
import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { comillas, deSuceso, entrecomillar, losPersonajes, losSucesos } from '../formularios/opciones.js';
import { cambiar } from '../historia/cambios.js';

export const EFECTOS = { causa: 'pasa', puede: 'puede pasar', impide: 'no puede pasar' };

/** `causa`: el suceso por el que empieza. `efecto`: la frase de lo que provoca. */
export async function reglaNueva(causa, efecto) {
  const { posibles } = estado.historia,
    campo = (placeholder, required) => el('input', { placeholder, list: 'casos', required }),
    si = campo('alguien usa magia', true),
    ademas = campo('es luna llena', false),
    entonces = el(
      'select',
      {},
      ...Object.entries(EFECTOS).map(([valor, texto]) => el('option', { value: valor }, texto)),
    ),
    que = campo('pierde un recuerdo', true),
    explicacion = el('input', { placeholder: 'la magia siempre se cobra' });
  if (causa) si.value = posibles[causa];
  if (efecto) {
    que.value = efecto;
    entonces.value = 'puede';
  }
  const anadir = await preguntar(
    'Nueva regla',
    'Añadir',
    el('label', {}, 'Si…', si),
    el('label', {}, 'y además… (opcional)', ademas),
    el('label', {}, 'entonces…', entonces),
    el('label', {}, 'Qué', que),
    el('label', {}, 'Explicación (opcional)', explicacion),
    el('datalist', { id: 'casos' }, ...losSucesos().map((frase) => el('option', { value: frase }))),
  );
  if (!anadir || !si.value.trim() || !que.value.trim()) return;
  const { nombreDe, lineas } = apuntarSucesos(),
    causas = [si, ademas].filter((escrito) => escrito.value.trim()).map((escrito) => nombreDe(escrito.value)),
    suceso = nombreDe(que.value),
    porQue = explicacion.value.trim() ? ` "${comillas(explicacion.value.trim())}"` : '';
  const textos = [
    ...lineas,
    `regla ${causas.map(entrecomillar).join(' y ')} ${entonces.value} ${entrecomillar(suceso)}${porQue}`,
  ];
  if (await cambiar({ accion: 'anadir', escena: null, textos })) {
    [estado.caso] = causas;
    pintar();
  }
}

/** Da un nombre corto a cada frase. Las que no eran un suceso todavía se apuntan en `lineas`. */
function apuntarSucesos() {
  const nuevos = {},
    lineas = [];
  const nombreDe = (escrito) => {
    const frase = comillas(escrito.trim()),
      conocido = deSuceso(frase) || nuevos[frase];
    if (conocido) return conocido;
    const usados = [...Object.keys(estado.historia.posibles), ...Object.values(nuevos)];
    nuevos[frase] = apodo(frase, usados);
    lineas.push(`suceso ${entrecomillar(nuevos[frase])} "${frase}"`);
    return nuevos[frase];
  };
  return { nombreDe, lineas };
}

const PALABRAS_DEL_LENGUAJE = ['y', 'causa', 'puede', 'impide', 'porque'];

/** «Pierde un recuerdo» → pierde-un-recuerdo, o pierde-un-recuerdo-2 si ya está cogido. */
function apodo(frase, usados) {
  const palabras = frase.toLowerCase().match(/[\p{L}\p{N}]+/gu) || ['suceso'],
    base = palabras.slice(0, 4).join('-');
  let nombre = PALABRAS_DEL_LENGUAJE.includes(base) ? base + '-1' : base;
  for (let i = 2; usados.includes(nombre); i++) nombre = `${base}-${i}`;
  return nombre;
}

export async function ocurreEn(suceso) {
  const { escenas, posibles } = estado.historia,
    escena = el('select', {}, ...escenas.map(({ id, titulo }) => el('option', { value: id }, `${id}. ${titulo}`))),
    quien = el(
      'select',
      {},
      el('option', { value: '' }, 'Nadie en concreto'),
      ...losPersonajes().map((personaje) => el('option', { value: personaje }, personaje)),
    );
  if (estado.escena) escena.value = estado.escena;
  const guardar = await preguntar(
    'Marcar que ocurre',
    'Guardar',
    el('p', {}, posibles[suceso]),
    el('label', {}, 'Escena', escena),
    el('label', {}, 'A quién', quien),
  );
  if (!guardar) return;
  const aQuien = quien.value ? ' ' + entrecomillar(quien.value) : '';
  cambiar({ accion: 'anadir', escena: escena.value, texto: `ocurre ${entrecomillar(suceso)}${aQuien}` });
}
