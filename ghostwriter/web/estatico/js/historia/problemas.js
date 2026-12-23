import { el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { ir } from './ir.js';

/** Lo que hay que revisar en una vista, en frases, arriba del todo. Si no hay nada, lo dice con `todoBien`. */
export function problemasDe(filtro, todoBien) {
  const avisos = estado.historia.avisos.filter(filtro);
  return el(
    'div',
    { class: 'problemas' + (avisos.length ? ' hay' : '') },
    avisos.length
      ? el('h2', {}, plural(avisos.length, 'cosa que revisar', 'cosas que revisar'))
      : el('p', {}, '✓ ' + todoBien),
    ...avisos.map(({ clase, motivo, escena, hechos }) =>
      el(
        'button',
        { class: 'problema ' + clase, onclick: () => ir(escena, hechos[0]?.linea) },
        el('span', { class: 'marca' }, { choque: '✗', abierto: '…' }[clase] || '?'),
        el('span', {}, motivo),
        escena ? el('small', {}, `Escena ${escena}`) : '',
      ),
    ),
  );
}
