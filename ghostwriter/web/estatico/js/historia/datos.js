/** Consultas a la historia abierta. */

import { estado } from '../base/estado.js';

/** Los hechos de una escena; con null, las fichas. */
export const deEscena = (id) => estado.historia.hechos.filter((hecho) => hecho.escena === id);

export const escenaDe = (id) => estado.historia.escenas.find((escena) => escena.id === id);

/** Lo que sostiene una sección de un ensayo: [{ hecho, idea }]. */
export const ideasDe = (id) =>
  deEscena(id)
    .filter(({ verbo, args }) => verbo === 'debe' && args[0] === 'sostiene')
    .map((hecho) => ({ hecho, idea: estado.historia.ideas.find(({ nombre }) => nombre === hecho.args[1]) }));

/** Un poema con sus versos medidos; undefined si aún no tiene. */
export const poemaDe = (id) => estado.historia.poemas.find((poema) => poema.escena === id);

/** Las líneas de los hechos que se contradicen. */
export const enChoque = () =>
  new Set(
    estado.historia.avisos
      .filter((aviso) => aviso.clase === 'choque')
      .flatMap((aviso) => aviso.hechos.map((hecho) => hecho.linea)),
  );

export const capitulos = () => [...new Set(estado.historia.escenas.map((escena) => escena.capitulo).filter(Boolean))];
