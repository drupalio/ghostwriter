import { $ } from './dom.js';

/** Abre el diálogo con ese contenido. Contesta true si se pulsa el botón de aceptar. */
export function preguntar(titulo, aceptar, ...contenido) {
  $('dt').textContent = titulo;
  $('dok').textContent = aceptar;
  $('dc').replaceChildren(...contenido.filter((parte) => parte != null));
  const dialogo = $('dlg'),
    area = $('ed-area'),
    { value: texto, selectionStart: desde, selectionEnd: hasta } = area;
  dialogo.returnValue = '';
  dialogo.showModal();
  return new Promise((resolver) => {
    dialogo.onclose = () => {
      // al cerrarse, el navegador lleva el cursor del texto al principio
      if (area.value === texto && (area.selectionStart !== desde || area.selectionEnd !== hasta))
        area.setSelectionRange(desde, hasta);
      resolver(dialogo.returnValue === 'si');
    };
  });
}

export function preparar() {
  $('dno').onclick = () => $('dlg').close('');
}
