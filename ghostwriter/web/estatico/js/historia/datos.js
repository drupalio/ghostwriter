/** Consultas a la historia abierta. */

import { estado } from '../base/estado.js';

/** Los hechos de una escena; con null, las fichas. */
export const deEscena = (id) => estado.historia.hechos.filter((hecho) => hecho.escena === id);

export const escenaDe = (id) => estado.historia.escenas.find((escena) => escena.id === id);

/** Las líneas de los hechos que se contradicen. */
export const enChoque = () =>
  new Set(
    estado.historia.avisos
      .filter((aviso) => aviso.clase === 'choque')
      .flatMap((aviso) => aviso.hechos.map((hecho) => hecho.linea)),
  );

export const capitulos = () => [...new Set(estado.historia.escenas.map((escena) => escena.capitulo).filter(Boolean))];
