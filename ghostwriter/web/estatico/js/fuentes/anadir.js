/** Traer documentos: se copian en la carpeta «fuentes», junto al ensayo. */

import { comoDireccion, decir, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { pintar } from '../base/pantalla.js';
import { mandar } from './cambios.js';
import { abrirDocumento } from './documento.js';

export const ADMITE = '.docx,.pdf,.txt,.md';

export function elegirDocumentos() {
  const campo = el('input', { type: 'file', multiple: true, accept: ADMITE, hidden: true });
  campo.onchange = () => {
    campo.remove();
    anadirDocumentos(campo.files);
  };
  document.body.append(campo); // Safari no abre el de un campo que no está en la página
  campo.click();
}

/** Uno detrás de otro. Si alguno no se puede leer, lo dice y los demás entran igual. */
export async function anadirDocumentos(archivos) {
  const fallos = [];
  for (const archivo of archivos) {
    decir(`Leyendo ${archivo.name}…`, true);
    try {
      const datos = (await comoDireccion(archivo)).split(',')[1] ?? '';
      await mandar('fuente_nueva', { nombre: archivo.name, datos });
    } catch (error) {
      fallos.push(error.message);
    }
  }
  const entran = archivos.length - fallos.length;
  if (entran) abrirDocumento(estado.historia.fuentes.at(-1).nombre);
  pintar();
  if (fallos.length) decir(fallos.join(' · '));
  else decir(`${plural(entran, 'documento añadido', 'documentos añadidos')}. Mira cómo se cita cada uno.`, true);
}
