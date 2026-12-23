/** La página de la copia de seguridad: dónde se copian las versiones para no perderlas si se estropea el equipo. */

import { api } from '../base/api.js';
import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { refrescarHistoria } from '../historia/abrir.js';
import { elegirLugar } from './lugares.js';
import { decirEnVentana, haceCuanto, irAPagina, pedirVersiones, pintarVentana, ventana } from './ventana.js';

const SEGUNDOS_DE_ESPERA = 180;

export function paginaDeCopia() {
  const { carpeta, remoto, lugares, copiando, error, cuando } = ventana.datos.copia,
    { opciones, otra, valor } = elegirLugar({
      nombre: 'lugar',
      lugares,
      elegida: carpeta || '',
      ninguna: 'En ninguna carpeta',
      ejemplo: '/Volumes/MiDisco o ~/Dropbox/Copias',
    }),
    direccion = el('input', { placeholder: 'git@github.com:tu-usuario/mis-novelas.git', value: remoto || '' });
  let comoVa = 'Aún no hay ninguna copia de esta historia.';
  if (cuando) comoVa = `Última copia: ${haceCuanto(cuando)}.`;
  if (error) comoVa = `La última copia falló: ${error}`;
  if (copiando) comoVa = 'Copiando…';
  return [
    el('h1', {}, 'Copia de seguridad'),
    el(
      'p',
      {},
      'Ghostwriter copia todas tus versiones y borradores fuera de este equipo cada vez que guardas una versión, y cada media hora de trabajo. Si se estropea el equipo, las recuperas desde la copia.',
    ),
    el('h2', {}, 'En una carpeta'),
    el(
      'p',
      { class: 'dato' },
      'Elige una que no esté solo en este equipo: iCloud Drive, Dropbox, Google Drive o un disco externo.',
    ),
    opciones,
    el('label', {}, 'Otra carpeta', otra),
    el('h2', {}, 'En un repositorio (opcional)'),
    el(
      'p',
      { class: 'dato' },
      'Si tienes cuenta en GitHub o similar: crea un repositorio privado y vacío y pega aquí su dirección. Este equipo tiene que poder subir a él sin pedir contraseña.',
    ),
    el('label', {}, 'Dirección', direccion),
    el('p', { class: 'dato' }, comoVa),
    el(
      'div',
      { class: 'fin' },
      el('button', { onclick: () => irAPagina('lista') }, '← Versiones'),
      el(
        'button',
        { class: 'fuerte', onclick: () => guardarYCopiar(valor(), direccion.value.trim()) },
        'Guardar y copiar ahora',
      ),
    ),
  ];
}

async function guardarYCopiar(carpeta, remoto) {
  try {
    ventana.datos = await api('copia', { archivo: estado.historia.archivo, carpeta, remoto });
    if (carpeta || remoto) return await esperarCopia();
    pintarVentana();
    await refrescarHistoria();
    decirEnVentana('Sin copia: tus versiones solo quedan en este equipo.');
  } catch (error) {
    decirEnVentana(error.message);
  }
}

async function esperarCopia() {
  decirEnVentana('Copiando…', true);
  for (let i = 0; i < SEGUNDOS_DE_ESPERA; i++) {
    await pedirVersiones();
    if (!ventana.datos.copia.copiando) break;
    await new Promise((seguir) => setTimeout(seguir, 1000));
  }
  pintarVentana();
  await refrescarHistoria();
  const { copiando, error } = ventana.datos.copia;
  if (copiando) decirEnVentana('La copia sigue en marcha: puedes seguir escribiendo.', true);
  else if (error) decirEnVentana('La copia falló: ' + error);
  else decirEnVentana('Copia hecha.', true);
}
