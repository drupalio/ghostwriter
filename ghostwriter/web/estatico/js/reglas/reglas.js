/** La vista «Reglas»: cómo funciona el mundo de la historia, qué viene ahora y qué pasaría si ocurriera algo. */

import { $, el, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';
import { problemasDe } from '../historia/problemas.js';
import { queViene, siOcurriera } from './futuro.js';
import { grafoDeReglas } from './grafo.js';
import { reglaNueva } from './nueva.js';
import { sugerencias } from './sugerencias.js';
import { suponer } from './suponer.js';

/** Los hechos de los que se ocupa esta vista. */
const DE_REGLAS = ['ocurre', 'evita', 'regla', 'suceso', 'ley'];

export function pintarReglas() {
  const { orden, posibles, momentos } = estado.historia,
    sucesos = Object.keys(posibles),
    final = orden.length - 1,
    momento = estado.momento == null ? final : Math.min(estado.momento, final),
    ahora = momentos[momento + 1];
  if (!sucesos.includes(estado.caso)) estado.caso = null;
  if (!sucesos.length) {
    $('red').replaceChildren(cabecera(momento, false), sinReglas());
    $('futuro').replaceChildren(el('h1', {}, 'Qué viene ahora'), ...sugerencias(momento));
    return;
  }
  const activos = new Set(ahora.activos.map(({ suceso }) => suceso)),
    supuesto = estado.caso ? suponer(estado.caso, activos) : null;
  $('red').replaceChildren(
    cabecera(momento, true),
    el(
      'p',
      { class: 'dato', style: 'margin:8px 0 4px' },
      'Cada caja es algo que puede pasar en tu historia; las flechas, qué provoca qué. Pulsa una caja para ver qué pasaría si ocurriera en ese momento.',
    ),
    clave(),
    grafoDeReglas({ ahora, activos, supuesto, elegir }),
    enPalabras(ahora, activos),
  );
  $('futuro').replaceChildren(
    ...(supuesto ? siOcurriera(supuesto, activos, elegir) : queViene(ahora, momento, elegir)),
  );
}

function elegir(suceso) {
  estado.caso = suceso;
  pintarReglas();
}

// Arriba

function cabecera(momento, haySucesos) {
  const { leyes } = estado.historia,
    verboDe = (linea) => estado.historia.hechos.find((hecho) => hecho.linea === linea)?.verbo,
    esDeReglas = ({ motivo, hechos }) =>
      motivo.includes('ley «') || hechos.some((hecho) => DE_REGLAS.includes(verboDe(hecho.linea)));
  return el(
    'div',
    {},
    el(
      'div',
      { class: 'titular' },
      el('h1', {}, '¿Cómo funciona tu mundo?'),
      el('button', { onclick: () => reglaNueva() }, 'Añadir regla…'),
    ),
    el(
      'p',
      { class: 'dato guia' },
      'Tus reglas dicen qué provoca qué: «si hiela, el reloj se para». Ghostwriter sigue lo que ocurre en cada escena y te dice qué debería pasar después, o qué ha pasado sin motivo.',
    ),
    haySucesos || leyes.length
      ? problemasDe(
          esDeReglas,
          leyes.length
            ? 'Todo lo que ocurre tiene su causa y se cumplen tus reglas y tus leyes.'
            : 'Todo lo que ocurre tiene su causa y ninguna regla se contradice.',
        )
      : '',
    el('label', { class: 'momento' }, 'Ver cómo está todo después de ', elegirMomento(momento)),
  );
}

function elegirMomento(momento) {
  const { orden } = estado.historia,
    campo = el(
      'select',
      {
        'aria-label': 'Momento de la historia',
        onchange: (evento) => {
          estado.momento = +evento.target.value;
          pintarReglas();
        },
      },
      el('option', { value: -1 }, 'antes de empezar el libro'),
      ...orden.map((id, i) =>
        el(
          'option',
          { value: i },
          `la escena ${id}. ${escenaDe(id).titulo}${i === orden.length - 1 ? ' (el final)' : ''}`,
        ),
      ),
    );
  campo.value = momento;
  return campo;
}

const sinReglas = () =>
  el(
    'p',
    { class: 'dato' },
    'Escribe cómo funciona tu mundo: «Si alguien usa magia, pierde un recuerdo». También vale para personas: «Si Marta descubre el soborno, puede romper con Luis». Después marca en las escenas lo que ocurre, y aquí verás qué debería pasar.',
  );

function clave() {
  const muestra = (clase, texto) => el('span', {}, el('i', { class: 'sw ' + clase }), texto);
  return el(
    'p',
    { class: 'clave' },
    muestra('causa', 'Lo provoca'),
    muestra('puede', 'Puede provocarlo'),
    muestra('impide', 'Lo impide'),
    muestra('activo', 'Ya ha pasado'),
    muestra('seguro', 'Debería pasar'),
  );
}

// Las reglas y las leyes, en palabras

const ENTONCES = { causa: 'entonces', puede: 'entonces puede que', impide: 'entonces no puede ocurrir que' };

function enPalabras(ahora, activos) {
  const { reglas, leyes } = estado.historia;
  return el(
    'section',
    { class: 'palabras' },
    ...(reglas.length ? [el('h2', {}, 'Tus reglas, en palabras')] : []),
    el('ul', {}, ...reglas.map((regla) => reglaEnPalabras(regla, ahora, activos))),
    ...(leyes.length
      ? [
          el('h2', {}, 'Tus leyes'),
          el(
            'p',
            { class: 'dato' },
            'Valen para todos a la vez: el núcleo las prueba con cada personaje, objeto o lugar, escena a escena.',
          ),
          el('ul', {}, ...leyes.map(leyEnPalabras)),
        ]
      : []),
  );
}

const separado = (...dichos) => el('small', {}, dichos.filter(Boolean).join(' · '));

function reglaEnPalabras({ linea, causas, efecto, suceso, porque }, ahora, activos) {
  const { posibles } = estado.historia,
    leToca = ahora.predicciones.some((prediccion) => prediccion.suceso === suceso && prediccion.seguro),
    si = causas.map((causa) => posibles[causa]).join(' y además ');
  let comoVa = leToca ? 'debería pasar ya' : '';
  if (activos.has(suceso)) comoVa = 'ya ha pasado';
  return el(
    'li',
    {},
    el('button', { onclick: () => ir(null, linea) }, `Si ${si}, ${ENTONCES[efecto]} ${posibles[suceso]}.`),
    separado(porque, comoVa),
  );
}

function leyEnPalabras({ nombre, linea, frase, porque }) {
  const incumplida = estado.historia.avisos.filter((aviso) => aviso.motivo.includes(`ley «${nombre}»`)).length;
  return el(
    'li',
    { class: incumplida ? 'rota' : '' },
    el('button', { onclick: () => ir(null, linea) }, el('b', {}, nombre + ': '), frase),
    separado(porque, incumplida ? plural(incumplida, 'aviso', 'avisos') : 'se cumple'),
  );
}
