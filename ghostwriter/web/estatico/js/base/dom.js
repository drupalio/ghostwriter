/**
 * Atajos para crear y buscar elementos de la página.
 */

const SVG = 'http://www.w3.org/2000/svg';

/** El elemento con ese id. */
export const $ = (id) => document.getElementById(id);

/** Crea un elemento: el('button', { class: 'mas', onclick: abrir }, 'Texto', otroElemento). Los hijos null se saltan. */
export function el(etiqueta, atributos = {}, ...hijos) {
  const elemento = document.createElement(etiqueta);
  for (const [nombre, valor] of Object.entries(atributos)) {
    if (nombre === 'class') elemento.className = valor;
    else if (nombre.startsWith('on')) elemento[nombre] = valor;
    else if (nombre.startsWith('aria-')) elemento.setAttribute(nombre, String(valor));
    else if (valor === true) elemento.setAttribute(nombre, '');
    else if (valor !== false && valor != null) elemento.setAttribute(nombre, valor);
  }
  elemento.append(...hijos.filter((hijo) => hijo != null));
  return elemento;
}

/** Como el(), para lo que va dentro de un dibujo. */
export function elSvg(etiqueta, atributos = {}, ...hijos) {
  const elemento = document.createElementNS(SVG, etiqueta);
  for (const [nombre, valor] of Object.entries(atributos)) {
    if (nombre.startsWith('on')) elemento[nombre] = valor;
    else elemento.setAttribute(nombre, valor);
  }
  elemento.append(...hijos);
  return elemento;
}

/** Uno de los iconos dibujados al principio de index.html, sin el «i-». */
export const icono = (nombre, clase = 'ico') =>
  elSvg('svg', { class: clase, 'aria-hidden': 'true' }, elSvg('use', { href: '#i-' + nombre }));

/** El punto del ratón en las coordenadas del dibujo. */
export function puntoEnSvg(svg, evento) {
  const punto = svg.createSVGPoint();
  punto.x = evento.clientX;
  punto.y = evento.clientY;
  return punto.matrixTransform(svg.getScreenCTM().inverse());
}

/** Enseña un mensaje debajo de la cabecera: en verde si es información, en rojo si no. Sin texto, lo quita. */
export function decir(texto, esInformacion) {
  $('mensaje').hidden = !texto;
  $('mensaje').textContent = texto || '';
  $('mensaje').className = esInformacion ? 'info' : '';
}

/** Un mensaje que se quita solo, si no lo ha tapado otro. */
export function decirUnRato(texto, milisegundos = 4000) {
  decir(texto, true);
  setTimeout(() => {
    if ($('mensaje').textContent === texto) decir('');
  }, milisegundos);
}

export const plural = (cuantos, uno, varios) => `${cuantos} ${cuantos === 1 ? uno : varios}`;

/** El contenido de un archivo como dirección «data:», para meterlo en la página o mandarlo. */
export const comoDireccion = (archivo) =>
  new Promise((bien, mal) => {
    const lector = new FileReader();
    lector.onload = () => bien(lector.result);
    lector.onerror = () => mal(lector.error);
    lector.readAsDataURL(archivo);
  });
