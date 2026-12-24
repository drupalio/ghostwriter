/** Las teclas de la vista Escenas: A, X y E para los hechos, las flechas para moverse y Z para deshacer. */

import { $ } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { argumenta } from '../base/genero.js';
import { pintarCentro } from './texto.js';
import { actuar, cambiar } from '../historia/cambios.js';
import { deEscena } from '../historia/datos.js';
import { mostrarHecho } from '../historia/ir.js';

function alPulsar(evento) {
  const escribiendo = evento.target.matches('input,select,textarea'),
    conOtraTecla = evento.metaKey || evento.ctrlKey || evento.altKey;
  if (!estado.historia || estado.vista !== 'texto' || $('dlg').open || conOtraTecla || escribiendo) return;
  const hechos = deEscena(estado.escena),
    i = hechos.findIndex((hecho) => hecho.linea === estado.linea),
    hecho = hechos[i];
  if (argumenta() && evento.key.toLowerCase() !== 'z') return; // sus secciones no enseñan los hechos
  switch (evento.key.toLowerCase()) {
    case 'arrowdown':
      evento.preventDefault();
      return elegir(hechos[i + 1]);
    case 'arrowup':
      evento.preventDefault();
      return elegir(hechos[i - 1]);
    case 'z':
      if (estado.historia.deshacer) cambiar({ accion: 'deshacer' });
      return;
    case 'a':
      if (hecho?.duda) actuar(hecho, 'aprobar');
      return;
    case 'x':
      if (hecho) actuar(hecho, 'rechazar');
      return;
    case 'e':
      if (!hecho) return;
      evento.preventDefault();
      estado.editando = hecho.linea;
      pintarCentro();
  }
}

function elegir(hecho) {
  if (!hecho) return;
  estado.linea = hecho.linea;
  pintarCentro();
  mostrarHecho();
}

export function preparar() {
  document.onkeydown = alPulsar;
}
