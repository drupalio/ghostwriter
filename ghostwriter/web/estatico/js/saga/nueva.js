/** El diálogo «Nueva saga»: su título y qué historias de la carpeta son sus libros, en orden. */

import { api } from '../base/api.js';
import { preguntar } from '../base/dialogos.js';
import { $, decir, el } from '../base/dom.js';
import { libre } from '../base/estado.js';
import { abrirSaga, archivos } from '../historia/abrir.js';

export function preparar() {
  $('m-saga').onclick = nuevaSaga;
}

async function nuevaSaga() {
  $('menu').open = false;
  if (!libre()) return;
  const { historias } = await archivos();
  if (historias.length < 2) return decir('Para una saga hacen falta al menos dos historias en la carpeta.');
  const titulo = el('input', { required: true, placeholder: 'Crónicas de…' }),
    { lista, elegidos } = elegirLibros(historias),
    crear = await preguntar(
      'Nueva saga',
      'Crear',
      el('label', {}, 'Título de la obra', titulo),
      el(
        'p',
        { class: 'dato', style: 'margin:0' },
        'Marca sus libros en el orden en que se leen: el número dice cuál es el primero. Cada libro sigue siendo su propia historia; la saga los lee juntos y avisa de lo que no encaja entre ellos. Luego puedes añadir más y cambiarlos de orden.',
      ),
      lista,
    );
  if (!crear) return;
  try {
    const { archivo } = await api('nueva_saga', { titulo: titulo.value, libros: elegidos });
    await archivos();
    await abrirSaga(archivo);
  } catch (error) {
    decir(error.message);
  }
}

/** Una casilla por historia, con el número del orden en que se han marcado. */
function elegirLibros(historias) {
  const elegidos = [],
    lista = el('div', { class: 'saga-libros' });
  const marcar = (historia, marcada) => {
    if (marcada) elegidos.push(historia);
    else elegidos.splice(elegidos.indexOf(historia), 1);
    pintarLista();
  };
  const casilla = (historia) => {
    const puesto = elegidos.indexOf(historia) + 1; // 0: no está
    return el(
      'label',
      { class: 'saga-libro' + (puesto ? ' si' : '') },
      el('input', {
        type: 'checkbox',
        checked: puesto > 0,
        onchange: (evento) => marcar(historia, evento.target.checked),
      }),
      el('span', { class: 'num' }, puesto ? String(puesto) : ''),
      historia,
    );
  };
  const pintarLista = () => lista.replaceChildren(...historias.map(casilla));
  pintarLista();
  return { lista, elegidos };
}
