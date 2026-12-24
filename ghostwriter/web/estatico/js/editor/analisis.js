/**
 * El texto en números, sin IA (ghostwriter/revision/analisis.py): cómo alternan las frases, qué palabras se repiten y
 * qué tropieza al leerlo en voz alta. De un poema, sus versos uno a uno.
 */

import { api } from '../base/api.js';
import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre, cuenta } from '../base/genero.js';
import { buscarPalabra } from './buscar.js';
import { irACita } from './cita.js';
import { irAlSitio } from './ir.js';
import { escenaDelCursor, textosDeAhora } from './textos.js';
import { enSilabas } from './verso.js';

let pintado = null, // de qué escena y de qué texto es lo que se ve
  peticion = 0;

export async function pintarAnalisis() {
  const caja = $('ed-p-analisis'),
    { archivo, md, escenas, comprobado } = estado.editor,
    escena = escenaDelCursor() ?? escenas.md[0]?.id,
    esta = [archivo, escena, comprobado?.md, comprobado?.ghost.length].join('|');
  if (esta === pintado) return;
  pintado = esta;
  if (!md || !escena) return caja.replaceChildren(dato('Aquí sale el análisis de lo que escribas.'));
  const esMia = ++peticion;
  try {
    const analisis = await api('analizar', { ...textosDeAhora(), escena });
    if (esMia !== peticion) return;
    caja.replaceChildren(
      titulo(analisis),
      ...(analisis.medidas ? deProsa(analisis) : deVerso(analisis)).filter(Boolean),
    );
  } catch (error) {
    if (esMia === peticion) caja.replaceChildren(dato(error.message));
  }
}

const dato = (...dicho) => el('p', { class: 'dato' }, ...dicho);
const titulo = ({ escena, titulo: suyo }) => el('h2', {}, suyo ? `«${suyo}»` : conSuNombre(`Escena ${escena}`));
const conComa = (numero) => numero.toLocaleString('es');

// La prosa

function deProsa(analisis) {
  return [
    ...elRitmo(analisis),
    ...losNumeros(analisis),
    ...lasPalabras(analisis),
    ...elSonido(analisis),
    porEscenas(analisis),
  ];
}

const LARGA = 40; // palabras
const TOPE = 60; // palabras: las más largas llenan toda la altura
const MONOTONO = 0.35; // cuánto varían de largo; por debajo, suenan iguales
const POCAS = 6; // con menos frases no se puede decir nada del ritmo

function elRitmo({ frases, medidas }) {
  const largos = frases.map(({ palabras }) => palabras);
  return [
    el('h3', {}, 'El ritmo de las frases'),
    dato('Cada barra es una frase: más alta, más larga. Pulsa una para ir a ella.'),
    el(
      'div',
      { class: 'an-frases', role: 'group', 'aria-label': 'Largo de cada frase' },
      ...frases.map(({ palabras, cita }) => {
        const dice = `${plural(palabras, 'palabra', 'palabras')}: ${acortar(cita)}`;
        return el(
          'button',
          {
            class: palabras >= LARGA ? 'larga' : '',
            title: dice,
            'aria-label': dice,
            onclick: () => irACita(cita),
          },
          el('span', { style: `height:${Math.max(4, Math.round((100 * Math.min(palabras, TOPE)) / TOPE))}%` }),
        );
      }),
    ),
    dato(
      largos.length
        ? `De ${Math.min(...largos)} a ${plural(Math.max(...largos), 'palabra', 'palabras')}; ${conComa(medidas.media_frase)} de media. `
        : '',
      comoAlternan(medidas),
    ),
  ];
}

function comoAlternan({ frases, variacion }) {
  if (frases < POCAS) return '';
  return variacion < MONOTONO
    ? 'Casi todas miden lo mismo, y eso suena monótono: prueba a cortar alguna.'
    : 'Alternan cortas y largas.';
}

const acortar = (cita) => (cita.length > 90 ? cita.slice(0, 90) + '…' : cita);

/** Cada medida, qué es y de dónde sale. `cuenta`: solo en lo que tiene personajes que hablan. */
const MEDIDAS = [
  { nombre: 'Cómo se lee', dice: 'Por lo largas que son sus palabras y sus frases', de: (m) => m.se_lee },
  { nombre: 'Tiempo de lectura', dice: 'En silencio', de: (m) => minutos(m.minutos) },
  { nombre: 'Diálogo', dice: 'Cuánto del texto es hablado', de: (m) => `${m.dialogo} %`, cuenta: true },
  { nombre: 'Vocabulario', dice: 'Palabras distintas de cada cien', de: (m) => m.distintas },
  { nombre: 'Frases muy largas', dice: `De ${LARGA} palabras o más`, de: (m) => m.largas },
  { nombre: 'Acaban en -mente', dice: 'De cada mil palabras', de: (m) => m.mente },
  { nombre: 'Gerundios', dice: 'De cada mil palabras', de: (m) => m.gerundios },
  { nombre: 'Verbos comodín', dice: 'Es, hay, tiene, hace… de cada mil palabras', de: (m) => m.comodines },
];

const minutos = (cuantos) => (cuantos < 1 ? 'menos de 1 min' : `${Math.round(cuantos)} min`);

function losNumeros({ medidas, de_todo: deTodo, escenas }) {
  const varias = escenas.length > 1,
    valor = (que) => (typeof que === 'number' ? conComa(que) : (que ?? '—'));
  return [
    el('h3', {}, 'En números'),
    el(
      'table',
      { class: 'an-tabla' },
      el('thead', {}, el('tr', {}, el('th', {}), el('th', {}, 'Aquí'), varias ? el('th', {}, 'Todo') : null)),
      el(
        'tbody',
        {},
        ...MEDIDAS.filter((medida) => !medida.cuenta || cuenta()).map(({ nombre, dice, de }) =>
          el(
            'tr',
            {},
            el('th', { scope: 'row' }, nombre, el('small', {}, dice)),
            el('td', {}, valor(de(medidas))),
            varias ? el('td', {}, valor(de(deTodo))) : null,
          ),
        ),
      ),
    ),
    varias ? dato('No hay números buenos ni malos: sirven para ver en qué se aparta esta parte del resto.') : null,
  ];
}

const lasPalabras = ({ mas_usadas: masUsadas }) =>
  masUsadas.length
    ? [
        el('h3', {}, 'Lo que más repites'),
        el(
          'div',
          { class: 'fichas' },
          ...masUsadas.map(({ palabra, veces }) =>
            el(
              'button',
              { class: 'ficha ri-palabra', title: 'Buscarla en el texto', onclick: () => buscarPalabra(palabra) },
              palabra,
              el('small', {}, `×${veces}`),
            ),
          ),
        ),
      ]
    : [];

const A_LA_VISTA = 8;

function elSonido({ sonido }) {
  const fila = ({ motivo, cita }) =>
    el('li', {}, el('button', { class: 'ir', title: cita, onclick: () => irACita(cita) }, motivo));
  return [
    el('h3', {}, 'Cómo suena'),
    sonido.length
      ? el('ul', {}, ...sonido.slice(0, A_LA_VISTA).map(fila))
      : dato('Nada que tropiece al leerlo en voz alta.'),
    sonido.length > A_LA_VISTA
      ? el(
          'details',
          {},
          el('summary', {}, `Otras ${sonido.length - A_LA_VISTA}`),
          el('ul', {}, ...sonido.slice(A_LA_VISTA).map(fila)),
        )
      : null,
  ];
}

function porEscenas({ escena: esta, escenas, titulos }) {
  if (escenas.length < 2) return null;
  const columnas = [
    ['Palabras', (una) => conComa(una.palabras)],
    ['Por frase', (una) => conComa(una.media_frase)],
    ...(cuenta() ? [['Diálogo', (una) => `${una.dialogo} %`]] : []),
  ];
  return el(
    'details',
    { class: 'an-partes' },
    el('summary', {}, conSuNombre('Escena por escena')),
    el(
      'table',
      { class: 'an-tabla' },
      el('thead', {}, el('tr', {}, el('th', {}), ...columnas.map(([nombre]) => el('th', {}, nombre)))),
      el(
        'tbody',
        {},
        ...escenas.map((una) =>
          el(
            'tr',
            { class: una.escena === esta ? 'esta' : '' },
            el(
              'th',
              { scope: 'row' },
              el(
                'button',
                { class: 'ir', onclick: () => irAEscena(una.escena) },
                `${una.escena}. ${titulos[una.escena] ?? ''}`,
              ),
            ),
            ...columnas.map(([, de]) => el('td', {}, de(una))),
          ),
        ),
      ),
    ),
  );
}

const irAEscena = (id) =>
  irAlSitio({ fichero: 'md', linea: estado.editor.escenas.md.find((escena) => escena.id === id).linea });

// El verso

function deVerso({ poema, mas_usadas: masUsadas }) {
  if (!poema) return [dato('Este poema aún no tiene versos.')];
  const { versos, forma, parece } = poema,
    estrofas = new Set(versos.map(({ estrofa }) => estrofa)).size;
  return [
    dato(
      [plural(versos.length, 'verso', 'versos'), plural(estrofas, 'estrofa', 'estrofas')].join(' en ') + '. ',
      forma ? `Forma: ${forma.nombre}.` : parece ? `Mide y rima como «${parece.nombre}».` : 'Verso libre.',
    ),
    dato(lasMedidas(versos)),
    dato('Verso a verso, con las sílabas que suenan fuerte en negrita. Pulsa un número para ir a él.'),
    el('ol', { class: 'an-versos' }, ...versos.map(unVerso)),
    ...lasPalabras({ mas_usadas: masUsadas }),
  ];
}

/** «13 versos de 11 sílabas, 1 de 12.» */
function lasMedidas(versos) {
  const veces = new Map();
  for (const { silabas } of versos) veces.set(silabas, (veces.get(silabas) ?? 0) + 1);
  const deMasAMenos = [...veces].sort(([, una], [, otra]) => otra - una);
  return (
    deMasAMenos
      .map(([silabas, van], i) =>
        i ? `${van} de ${silabas}` : `${plural(van, 'verso', 'versos')} de ${silabas} sílabas`,
      )
      .join(', ') + '.'
  );
}

const unVerso = (verso, i, todos) =>
  el(
    'li',
    { class: i && verso.estrofa !== todos[i - 1].estrofa ? 'otra-estrofa' : '' },
    el(
      'button',
      {
        class: 'ir' + (verso.fallos.length ? ' mal' : ''),
        title: verso.fallos.map(({ motivo }) => motivo).join('. ') || 'Ir al verso',
        onclick: () => irAlSitio({ fichero: 'md', linea: verso.linea }),
      },
      `${verso.silabas}${verso.letra === '-' ? '' : ' ' + verso.letra}`,
    ),
    enSilabas(verso),
    verso.ritmo ? el('small', {}, verso.ritmo) : null,
  );
