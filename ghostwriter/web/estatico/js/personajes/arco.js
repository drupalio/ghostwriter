/** El arco del personaje elegido: qué le pasa por dentro, escena a escena, en orden cronológico. */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { TIPO } from '../formularios/opciones.js';
import { escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';

const deSuPsique = {
  psique: (tipo) => `${tipo}: `,
  supera: (tipo) => `Supera su ${tipo.toLowerCase()}: `,
  contradice: (tipo) => `Contra su ${tipo.toLowerCase()}: `,
};

/** Las filas de la tabla: qué hechos van en cada una y cómo se dicen. */
const FILAS = [
  {
    titulo: 'Emoción',
    verbos: ['emocion'],
    decir: ({ args: [, emocion, intensidad] }) => `${emocion}, ${intensidad} de 5`,
  },
  {
    titulo: 'Por dentro',
    verbos: Object.keys(deSuPsique),
    decir: ({ verbo, args: [, tipo, texto] }) => deSuPsique[verbo](TIPO[tipo]) + texto,
  },
  {
    titulo: 'Vínculos',
    verbos: ['vinculo', 'relacion'],
    decir: ({ verbo, frase }) => (verbo === 'relacion' ? frase : frase.replace(estado.personaje + ' hacia', 'Hacia')),
  },
];

export function arco() {
  const { hechos, orden } = estado.historia,
    verbos = FILAS.flatMap((fila) => fila.verbos),
    suyos = hechos.filter(
      ({ escena, verbo, args }) => escena && args[0] === estado.personaje && verbos.includes(verbo),
    ),
    columnas = orden
      .map(escenaDe)
      .filter(
        ({ id, presentes }) => presentes.includes(estado.personaje) || suyos.some((hecho) => hecho.escena === id),
      ),
    sinExplicar = lineasSinExplicar();
  const boton = (hecho, decir) =>
    el(
      'button',
      {
        class: sinExplicar.has(hecho.linea) ? 'aviso-g' : hecho.duda ? 'duda' : '',
        onclick: () => ir(hecho.escena, hecho.linea),
      },
      decir(hecho),
    );
  const fila = ({ titulo, verbos: deLaFila, decir }) =>
    el(
      'tr',
      {},
      el('th', { scope: 'row' }, titulo),
      ...columnas.map(({ id }) =>
        el(
          'td',
          {},
          ...suyos
            .filter((hecho) => hecho.escena === id && deLaFila.includes(hecho.verbo))
            .map((hecho) => boton(hecho, decir)),
        ),
      ),
    );
  return el(
    'div',
    { id: 'arco' },
    el('h2', {}, `Arco de ${estado.personaje}`),
    columnas.length
      ? el(
          'table',
          {},
          el(
            'thead',
            {},
            el('tr', {}, el('th'), ...columnas.map(({ id, titulo }) => el('th', { scope: 'col' }, `${id}. ${titulo}`))),
          ),
          el('tbody', {}, ...FILAS.map(fila)),
        )
      : el('p', { class: 'dato' }, 'No aparece en ninguna escena.'),
  );
}

const lineasSinExplicar = () =>
  new Set(
    estado.historia.avisos
      .filter((aviso) => aviso.clase === 'hueco')
      .flatMap((aviso) => aviso.hechos.map((hecho) => hecho.linea)),
  );
