/** Convierte una idea en escena: se eligen los hechos y el núcleo los ensaya antes de guardar nada. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { el } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { cambiar } from '../historia/cambios.js';
import { escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';

/** `idea`: { que, hechos, texto }; sin texto, un apunte con lo que pasa. `momento`: la posición de la escena después de la que iría. */
export async function llevar(idea, momento) {
  if (!libre()) return;
  const { orden } = estado.historia,
    previa = orden[momento],
    donde = el(
      'select',
      {},
      el('option', { value: '' }, `Escena nueva, después de la ${previa}`),
      ...orden.slice(momento + 1).map((id) => el('option', { value: id }, `${id}. ${escenaDe(id).titulo}`)),
    ),
    titulo = el('input', { value: idea.que }),
    texto = el('textarea', { rows: 3 }, idea.texto ?? `[${idea.que}.]`),
    deEscenaNueva = el(
      'div',
      {},
      el('label', {}, 'Título', titulo),
      el('label', {}, 'Texto (un apunte para escribirla después)', texto),
    ),
    casillas = idea.hechos.map((hecho) => ({
      hecho,
      casilla: el('input', { type: 'checkbox', checked: !hecho.texto.startsWith('emocion ') }),
    })),
    elegidos = () => casillas.filter(({ casilla }) => casilla.checked).map(({ hecho }) => hecho.texto),
    resultado = el('div', { class: 'ensayo', 'aria-live': 'polite' });
  let turno = 0; // si se cambia algo mientras comprueba, solo vale la última respuesta
  const ensayar = async () => {
    const mio = ++turno;
    deEscenaNueva.hidden = !!donde.value;
    resultado.replaceChildren('Comprobando…');
    const dicho = await comprobar({ escena: donde.value || null, despues_de: previa, hechos: elegidos() });
    if (mio === turno) resultado.replaceChildren(...dicho);
  };
  donde.onchange = ensayar;
  for (const { casilla } of casillas) casilla.onchange = ensayar;
  ensayar();
  const anadir = await preguntar(
    'Llevar a una escena',
    'Añadir',
    el('label', {}, 'Dónde', donde),
    deEscenaNueva,
    casillas.length
      ? el(
          'fieldset',
          { class: 'casillas' },
          el('legend', {}, 'Hechos'),
          ...casillas.map(({ hecho, casilla }) => el('label', {}, casilla, hecho.frase)),
        )
      : null,
    resultado,
  );
  if (!anadir) return;
  turno++;
  const hechos = elegidos();
  if (donde.value) {
    if (hechos.length && (await cambiar({ accion: 'anadir', escena: donde.value, textos: hechos }))) ir(donde.value);
    return;
  }
  const nueva = { accion: 'escena', titulo: titulo.value, texto: texto.value, despues_de: previa, hechos };
  if (!(await cambiar(nueva))) return;
  const { escenas } = estado.historia;
  ir(escenas[escenas.findIndex((escena) => escena.id === previa) + 1].id);
}

/** Lo que diría el núcleo si esos hechos ocurrieran ahí. */
async function comprobar(ensayo) {
  const lineas = (clase, titulo, dichos) =>
    dichos.map((dicho) => el('p', { class: clase }, el('b', {}, titulo), dicho));
  try {
    const { choca, duda, abre, cierra } = await api('ensayar', { archivo: estado.historia.archivo, ...ensayo }),
      dicho = [
        ...lineas('mal', 'Contradicción: ', choca),
        ...lineas('ojo', 'Sin explicar: ', duda),
        ...lineas('ojo', 'Quedaría pendiente: ', abre),
        ...lineas('bien', 'Cierra el hilo: ', cierra),
      ];
    return dicho.length ? dicho : [el('p', { class: 'bien' }, 'No choca con nada de lo anotado.')];
  } catch (error) {
    return [el('p', { class: 'mal' }, error.message)];
  }
}
