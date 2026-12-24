/** Ir a una frase del manuscrito sabiendo solo lo que dice. */

import { estado } from '../base/estado.js';
import { area, centrarCursor, seleccionar } from './area.js';
import { cambiarDeTexto } from './ir.js';

/** Selecciona la cita en el manuscrito; si no está entera, su principio. */
export function irACita(cita) {
  const buscada = (cita || '')
    .replaceAll('*', '')
    .replace(/^[…\s]+|[…\s]+$/g, '')
    .replace(/\s+/g, ' ');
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

/** El texto como lo ve el lector, sin anotaciones ni asteriscos, con los espacios juntos, y de dónde sale cada letra. */
function comoSeLee(texto) {
  const posiciones = [];
  let leido = '';
  for (const { 0: trozo, index } of texto.matchAll(/\[\[[\s\S]*?\]\]|<!--[\s\S]*?-->|\s+|[\s\S]/g)) {
    const letra = trozo.trim() ? trozo : ' ';
    if (letra.length > 1 || letra === '*') continue; // una anotación, una nota o una marca de cursiva
    if (letra === ' ' && leido.endsWith(' ')) continue;
    leido += letra;
    posiciones.push(index);
  }
  return { leido, posiciones };
}
