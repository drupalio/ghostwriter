/** Los borradores: copias aparte de la historia para probar otra cosa sin tocar la principal. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { recargarHistoria, refrescarHistoria } from '../historia/abrir.js';
import { decirEnVentana, pintarVentana, ventana } from './ventana.js';

/** `accion`: cambiar, crear, quedarse o borrar. */
async function pedir(accion, datos = {}) {
  ventana.datos = await api('borrador', { archivo: estado.historia.archivo, accion, ...datos });
}

export async function cambiarBorrador(id) {
  try {
    await pedir('cambiar', { id });
    await recargarHistoria();
    pintarVentana();
    decirEnVentana(`Ahora estás en «${ventana.datos.titulo_borrador}». Lo del otro quedó guardado.`, true);
  } catch (error) {
    decirEnVentana(error.message);
    pintarVentana();
  }
}

export async function nuevoBorrador() {
  const nombre = el('input', { required: true, maxlength: 60, placeholder: 'Otro final' }),
    crear = await preguntar(
      'Nuevo borrador',
      'Crear',
      el(
        'p',
        {},
        'Un borrador es una copia aparte de tu historia: cambia lo que quieras (otro final, otro capítulo) sin tocar la principal. Cuando decidas, te quedas con el que te guste.',
      ),
      el('label', {}, 'Nombre', nombre),
    );
  if (!crear || !nombre.value.trim()) return;
  try {
    await pedir('crear', { titulo: nombre.value });
    await refrescarHistoria();
    pintarVentana();
    decirEnVentana(
      `Estás en el borrador «${ventana.datos.titulo_borrador}». La historia principal no cambia mientras escribes aquí.`,
      true,
    );
  } catch (error) {
    decirEnVentana(error.message);
  }
}

export async function quedarseBorrador() {
  const { titulo_borrador: titulo } = ventana.datos,
    quedarse = await preguntar(
      'Quedarme con este borrador',
      'Quedarme con este',
      el('p', {}, `«${titulo}» pasa a ser tu historia principal.`),
      el('p', { class: 'dato' }, 'La principal de antes queda en sus versiones, por si quieres volver a ella.'),
    );
  if (!quedarse) return;
  try {
    await pedir('quedarse');
    await refrescarHistoria();
    pintarVentana();
    decirEnVentana(`«${titulo}» es ahora tu historia principal.`, true);
  } catch (error) {
    decirEnVentana(error.message);
  }
}

export async function borrarBorrador() {
  const { borradores, borrador: actual } = ventana.datos,
    otros = borradores.filter(({ id }) => id !== 'principal' && id !== actual);
  if (!otros.length) return decirEnVentana('Para borrar el borrador en el que estás, pasa antes a otro.');
  const cual = el('select', {}, ...otros.map(({ id, titulo }) => el('option', { value: id }, titulo))),
    borrar = await preguntar(
      'Borrar un borrador',
      'Borrar',
      el('label', {}, 'Borrador', cual),
      el('p', {}, 'Se borra con todas sus versiones, también de la copia de seguridad, y no se puede deshacer.'),
    );
  if (!borrar) return;
  const { titulo } = otros.find(({ id }) => id === cual.value);
  try {
    await pedir('borrar', { id: cual.value });
    pintarVentana();
    decirEnVentana(`Borrador «${titulo}» borrado.`, true);
  } catch (error) {
    decirEnVentana(error.message);
  }
}
