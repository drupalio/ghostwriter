/**
 * «Tus datos», en una carta, una biografía o un contrato: lo que cuenta el autor y la IA puede dar por cierto. Lo demás que
 * salga en el texto (una fecha, un nombre) se avisa.
 */

import { el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre, segunGenero } from '../base/genero.js';
import { soltar } from '../base/pantalla.js';
import { actuar, cambiar } from './cambios.js';

const DE_TUS_DATOS = ['dato', 'vida', 'firmante'];

export const susDatos = () => estado.historia.hechos.filter(({ verbo }) => DE_TUS_DATOS.includes(verbo));

/** Los de todo el texto y, si se está en una parte que tiene los suyos, los de esa parte primero. */
export function tusDatos(parte = null) {
  const datos = susDatos().filter(({ verbo }) => verbo === 'dato'),
    deAqui = datos.filter(({ escena }) => parte && escena === parte.id),
    deOtras = datos.filter(({ escena }) => escena && escena !== parte?.id),
    generales = datos.filter(({ escena }) => !escena);
  return [
    ...segunGenero(ADEMAS)(),
    ...(deAqui.length
      ? [el('h2', {}, conSuNombre('Lo que cuenta esta escena')), ...deAqui.map(unDato), otroDato(parte.id)]
      : []),
    el('h2', {}, 'Tus datos'),
    el('p', { class: 'dato', style: 'margin:0 0 4px' }, PARA_QUE),
    ...generales.map(unDato),
    ...(parte ? [] : deOtras.map(unDato)),
    otroDato(null),
  ];
}

const PARA_QUE = 'Nombres, fechas, cantidades. La IA solo da por cierto lo que pongas aquí.';

const unDato = (hecho) => unaFila(hecho, hecho.args[0]);

const unaFila = (hecho, dice) =>
  el(
    'div',
    { class: 'hecho' },
    el('div', { class: 't' }, dice),
    el(
      'button',
      { title: 'Quitarlo de tus datos', onclick: () => trasSoltar(() => actuar(hecho, 'rechazar')) },
      'Quitar',
    ),
  );

const otroDato = (escena) =>
  formulario([{ rotulo: 'Otro dato', ejemplo: 'El 3 de marzo me cobraron 45 €' }], ([dicho]) => darDato(dicho, escena));

/** Unos campos en fila y «Añadir». Los que llevan `opcional` se pueden dejar vacíos. */
function formulario(campos, hacer) {
  const entradas = campos.map(({ rotulo, ejemplo }) =>
      el('input', {
        placeholder: ejemplo,
        'aria-label': rotulo,
        onkeydown: ({ key }) => {
          if (key === 'Enter') anadir();
        },
      }),
    ),
    anadir = () => {
      const falta = entradas.find((entrada, i) => !campos[i].opcional && !entrada.value.trim());
      if (falta) falta.focus();
      else hacer(entradas.map(({ value }) => value));
    };
  return el('div', { class: 'otro-dato' }, ...entradas, el('button', { onclick: anadir }, 'Añadir'));
}

const entreComillas = (dicho) => `"${dicho.replaceAll('"', "'").trim()}"`;

export const darDato = (dicho, escena = null) => anadirLinea(`dato ${entreComillas(dicho)}`, escena);

const anadirLinea = (texto, escena = null) => trasSoltar(() => cambiar({ accion: 'anadir', escena, texto }));

/** Lo que va en un hueco del texto, [número de contrato]. */
export const rellenar = (hueco, valor) => trasSoltar(() => cambiar({ accion: 'rellenar', hueco, valor }));

const trasSoltar = async (hacer) => (await soltar()) && hacer();

// Lo que piden una biografía y un contrato, además

const deVerbo = (verbo) => estado.historia.hechos.filter((hecho) => hecho.verbo === verbo);

function deQuienEs() {
  const [vida] = deVerbo('vida');
  return [
    el('h2', {}, 'De quién es la vida'),
    vida
      ? unaFila(vida, vida.frase)
      : formulario(
          [
            { rotulo: 'De quién es la vida', ejemplo: 'Carmen Ruiz' },
            { rotulo: 'Cuándo nació', ejemplo: 'Nació: 1931-04-02', opcional: true },
            { rotulo: 'Cuándo murió', ejemplo: 'Murió: 2009', opcional: true },
          ],
          ([quien, nace, muere]) =>
            anadirLinea(
              [
                `vida ${entreComillas(quien)}`,
                nace.trim() && `nace ${nace.trim()}`,
                muere.trim() && `muere ${muere.trim()}`,
              ]
                .filter(Boolean)
                .join(' '),
            ),
        ),
  ];
}

const quienesFirman = () => [
  el('h2', {}, 'Quiénes firman'),
  ...deVerbo('firmante').map((firmante) => unaFila(firmante, `${firmante.args[0]}: ${firmante.args[1]}`)),
  formulario(
    [
      { rotulo: 'Cómo se le llama', ejemplo: 'Arrendador' },
      { rotulo: 'Quién es y su documento', ejemplo: 'Ana Ruiz, con DNI 12345678Z' },
    ],
    ([papel, quien]) => anadirLinea(`firmante ${entreComillas(papel)} ${entreComillas(quien)}`),
  ),
];

const ADEMAS = { biografia: deQuienEs, contrato: quienesFirman, prosa: () => [] };
