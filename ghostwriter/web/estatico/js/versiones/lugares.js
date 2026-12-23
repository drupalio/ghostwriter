import { el } from '../base/dom.js';

/**
 * Elegir una carpeta: las que ha encontrado el programa (iCloud, Dropbox, un disco…) o escribir otra.
 * Marcar una borra lo escrito, y escribir desmarca las demás.
 *
 *   nombre    el de los botones de opción
 *   lugares   [{ nombre, ruta }]
 *   elegida   la ruta marcada al empezar
 *   ninguna   el texto de la opción de no elegir; sin él, no hay esa opción
 *   ejemplo   lo que se ve en el campo vacío
 *
 * Devuelve { opciones, otra, valor() }.
 */
export function elegirLugar({ nombre, lugares, elegida, ninguna, ejemplo }) {
  const conocida = !elegida || lugares.some(({ ruta }) => ruta === elegida),
    otra = el('input', { placeholder: ejemplo, value: conocida ? null : elegida }),
    opcion = (value, ...texto) =>
      el(
        'label',
        { class: 'lugar' },
        el('input', {
          type: 'radio',
          name: nombre,
          value,
          checked: value === elegida,
          onchange: () => (otra.value = ''),
        }),
        ...texto,
      ),
    opciones = el(
      'div',
      {},
      ...lugares.map((lugar) => opcion(lugar.ruta, lugar.nombre, el('small', {}, lugar.ruta))),
      ninguna ? opcion('', ninguna) : null,
    );
  otra.oninput = () => {
    for (const boton of opciones.querySelectorAll('input')) boton.checked = false;
  };
  const valor = () => otra.value.trim() || opciones.querySelector('input:checked')?.value || '';
  return { opciones, otra, valor };
}
