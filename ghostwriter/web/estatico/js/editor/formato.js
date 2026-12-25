/** Los botones de la cinta que cambian el texto: prosa, estructura y anotaciones (data-f en index.html). */

import { estado } from '../base/estado.js';
import { anotarHecho, quienEsta } from './anotar.js';
import { area } from './area.js';
import { pintarBotones } from './botones.js';
import { loDigoYo } from './citar.js';
import { ponerEstribillo } from './estribillo.js';
import { comentar } from './lineas.js';
import { partirCapitulo, partirEscena } from './partir.js';
import { cursiva, raya } from './prosa.js';
import { darLicencia } from './verso.js';

const OPCIONES = {
  cursiva,
  dialogo: raya,
  nota: comentar,
  escena: partirEscena,
  capitulo: partirCapitulo,
  cuando: () => anotarHecho('Cuándo pasa'),
  donde: () => anotarHecho('Lugar'),
  quien: quienEsta,
  edad: () => anotarHecho('Edad'),
  muere: () => anotarHecho('Muere'),
  descubre: () => anotarHecho('Descubre un secreto'),
  version: () => anotarHecho('Miente o cuenta otra versión'),
  soliloquio: () => anotarHecho('Habla solo (soliloquio)'),
  mas: () => anotarHecho(null),
  propio: loDigoYo,
  licencia: darLicencia,
  estribillo: ponerEstribillo,
};

export function usar(opcion) {
  if (estado.editor?.cual !== 'md' || area().readOnly) return;
  area().focus();
  OPCIONES[opcion]();
  pintarBotones();
}

export function preparar() {
  for (const boton of document.querySelectorAll('#ed-formato [data-f]')) boton.onclick = () => usar(boton.dataset.f);
  document.addEventListener('selectionchange', () => {
    if (document.activeElement === area()) pintarBotones();
  });
}
