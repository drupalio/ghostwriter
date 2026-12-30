/**
 * La vista «Escribir con IA»: cuentas la idea, la IA de este equipo escribe y tú apruebas el plan y cada escena.
 *
 * Aquí, lo que se pide y por dónde va. El plan se pinta en plan.js y las escenas por aprobar, en escenas.js. Cómo
 * trabaja está en ghostwriter/escritor/por_pasos.py: nada entra en la historia hasta que se aprueba.
 */

import { api } from '../base/api.js';
import { $, decir, el, plural } from '../base/dom.js';
import { editorSucio, estado } from '../base/estado.js';
import { argumenta, conSuNombre, segunGenero, versifica } from '../base/genero.js';
import { pintar } from '../base/pantalla.js';
import { anunciar, escuchar } from '../base/sucesos.js';
import { guardarEditor } from '../editor/guardar.js';
import { pintarComo } from './como.js';
import { laDiscusion } from './discusion.js';
import { pintarPorAprobar } from './escenas.js';
import { pintarPlan } from './plan.js';
import { pintarPlanDeEnsayo } from './plan_de_ensayo.js';
import { pintarPlanDePoemas } from './plan_de_poemas.js';
import { pintarPlanDeProsa } from './plan_de_prosa.js';
import { deUnAcuerdo, deUnaVida, pintarPlanRepartido } from './plan_repartido.js';
import { releerSiEs } from '../historia/abrir.js';
import { irEditor } from '../historia/ir.js';
import { seguir } from '../historia/tareas.js';

/** Lo que se está mirando. Se empieza de cero al abrir otra historia. */
let mesa = {};

const alEmpezar = (archivo) => ({
  archivo,
  va: null, // lo que contesta /api/escritura
  idea: { texto: estado.encargos[archivo] ?? '', escenas: null }, // escenas: null, las que suele tener un texto así
  cambios: {}, // lo que el autor ha tocado y aún no se ha guardado: { plan, textos: { escena: texto } }
});

export function pintarEscritor() {
  if (mesa.archivo !== estado.historia.archivo) mesa = alEmpezar(estado.historia.archivo);
  pintarLaMesa();
  cargar(); // la historia ha podido cambiar en otra vista, o al deshacer
}

function pintarLaMesa() {
  $('es-mando').replaceChildren(...(mesa.va ? elMando() : []));
  $('es-hoja').replaceChildren(...(mesa.va ? laHoja() : []));
}

// A la izquierda: lo que se pide y por dónde va

function elMando() {
  const { va } = mesa;
  if (va.no_puede) return leFalta(va.no_puede);
  if (va.partes.length) return [...porDondeVa(), ...losAjustes(), ...losBotones(), ...comoSeEscribe()];
  if (va.plan || pensando())
    return [
      el('h2', {}, 'La idea'),
      el('p', { class: 'es-idea' }, va.idea.texto),
      ...losAjustes(),
      ...losBotones(),
      ...comoSeEscribe(),
    ];
  return laIdea();
}

/** Por qué la IA no puede escribir, y dónde se arregla: en lo que se pide o, si a un ensayo le faltan documentos, en
 * Fuentes. */
function leFalta(motivo) {
  if (estado.historia.como.choques.length) return [el('h2', {}, 'No cabe todo lo que pides'), ...comoSeEscribe()];
  const sinDocumentos = argumenta() && !estado.historia.fuentes.length;
  return [
    el('h2', {}, sinDocumentos ? 'Antes, tus documentos' : 'La IA no puede escribir aquí'),
    el('p', {}, motivo),
    ...(sinDocumentos ? [el('button', { class: 'fuerte', onclick: irAFuentes }, 'Ir a Fuentes')] : []),
  ];
}

function irAFuentes() {
  estado.vista = 'fuentes';
  pintar();
}

const comoSeEscribe = () =>
  pintarComo(estado.historia.como, {
    poner: ponerComo,
    abierta: mesa.comoAbierta || !!estado.historia.como.choques.length,
    alAbrir: (abierta) => (mesa.comoAbierta = abierta),
  });

const EN_PROSA = {
  cuantas: 'Cuántas partes',
  porParte: 'Palabras de cada una, más o menos',
  largo: 'palabras',
  elPlan: 'De qué trata cada parte. Lo cambias a tu gusto.',
};
const DE_UNA_PIEZA = { ...EN_PROSA, porParte: 'Palabras, más o menos' };

/** Lo que se pregunta para empezar, en cada género. `largo`: con qué se mide lo que ocupa cada parte. */
const EMPEZAR = {
  novela: {
    pregunta: 'Cuenta la idea: quién, dónde y qué pasa',
    ejemplo:
      'Por ejemplo: Una cartógrafa vuelve al pueblo donde nació para vender la casa de sus padres y descubre que su ' +
      'hermano mintió sobre la noche de la riada.',
    cuantas: 'Cuántas escenas',
    porParte: 'Palabras por escena, más o menos',
    largo: 'palabras',
    elPlan: 'Quién sale, qué se oculta y qué pasa en cada escena. Lo cambias a tu gusto.',
  },
  relato: {
    pregunta: 'Cuenta la idea: quién, dónde y qué pasa',
    ejemplo:
      'Por ejemplo: Una cigarra canta todo el verano y en invierno llama a la puerta de la hormiga, que ese año ' +
      'también tiene el granero vacío.',
    cuantas: 'Cuántas escenas',
    porParte: 'Palabras por escena, más o menos',
    largo: 'palabras',
    elPlan: 'Quién sale y qué pasa. Lo cambias a tu gusto.',
  },
  guion: {
    pregunta: 'Cuenta la idea: quién, dónde y qué pasa. Solo cuenta lo que se ve y lo que se oye',
    ejemplo:
      'Por ejemplo: Un revisor de tren encuentra en el último vagón a su hermana, que hace diez años que no le habla. ' +
      'Ella viaja sin billete.',
    cuantas: 'Cuántas escenas',
    porParte: 'Palabras por escena, más o menos (unas 180 por minuto)',
    largo: 'palabras',
    elPlan: 'Quién sale, dónde y qué pasa en cada escena. Lo cambias a tu gusto.',
  },
  ensayo: {
    pregunta: 'De qué va, qué quieres defender y quién lo va a leer',
    ejemplo:
      'Por ejemplo: La ciudad debería arreglar las fugas de su red antes de pagar un trasvase. Es para concejales que ' +
      'no son técnicos.',
    cuantas: 'Cuántas secciones',
    porParte: 'Palabras por sección, como mucho',
    largo: 'palabras',
    elPlan: 'Qué defiende, con qué ideas y qué frase de tus documentos respalda cada una. Lo cambias a tu gusto.',
  },
  poema: {
    pregunta: 'De qué va: quién habla, dónde está y qué mira',
    ejemplo:
      'Por ejemplo: Alguien vuelve a la casa de su abuela, ya vacía, a dejar las llaves al comprador. Que sea un romance.',
    cuantas: 'Cuántos poemas',
    porParte: 'Versos por poema, si no lo dice su forma',
    largo: 'versos',
    elPlan: 'De qué va cada poema y con qué forma. Lo cambias a tu gusto.',
  },
  cancion: {
    pregunta: 'De qué va: quién canta, a quién y qué ha pasado',
    ejemplo:
      'Por ejemplo: Alguien espera en la parada del autobús a una persona que ya no va a venir, y se le enfría el café.',
    cuantas: 'Cuántas canciones',
    porParte: 'Versos por canción, sin contar cuando se repite el estribillo',
    largo: 'versos',
    elPlan: 'De qué va, qué dice el estribillo y con qué forma. Lo cambias a tu gusto.',
  },
  tesis: {
    pregunta: 'Qué investigas, qué crees que es verdad y qué hiciste para saberlo',
    ejemplo:
      'Por ejemplo: Si abrir la biblioteca de noche sirve a los estudiantes que trabajan. Creo que sí. Tengo dos encuestas ' +
      'y las cuentas del ayuntamiento.',
    cuantas: 'Cuántas secciones, entre todos los capítulos',
    porParte: 'Palabras por sección, como mucho',
    largo: 'palabras',
    elPlan: 'Qué capítulos tiene y qué frase de tus documentos respalda cada idea. Lo cambias a tu gusto.',
  },
  informe: {
    pregunta: 'Qué hay que averiguar y quién lo va a leer',
    ejemplo:
      'Por ejemplo: En qué estado está la red de agua y cuánto cuesta arreglarla. Es para concejales que no son técnicos.',
    cuantas: 'Cuántas secciones',
    porParte: 'Palabras por sección, como mucho',
    largo: 'palabras',
    elPlan: 'Qué secciones tiene y qué frase de tus documentos respalda cada idea. Lo cambias a tu gusto.',
  },
  carta: {
    pregunta: 'A quién escribes, qué ha pasado y qué quieres. Con tus datos: nombres, fechas, cantidades',
    ejemplo:
      'Por ejemplo: El 3 de marzo el Banco Sol me cobró 45 euros por una transferencia que es gratis. Llamé dos veces y ' +
      'no me hacen caso. Quiero que me los devuelvan. Me llamo Ana Ruiz.',
    ...DE_UNA_PIEZA,
    elPlan: 'Qué va a decir. Lo cambias a tu gusto.',
  },
  noticia: {
    pregunta: 'Qué ha pasado o va a pasar: quién, qué, cuándo, dónde y por qué',
    ejemplo:
      'Por ejemplo: La biblioteca de Vallecas abrirá hasta las 2 de la madrugada desde el 15 de enero. Es una prueba de ' +
      'tres meses. Lo pidieron 1.200 vecinos.',
    ...DE_UNA_PIEZA,
    elPlan: 'Qué se cuenta. Lo cambias a tu gusto.',
  },
  discurso: {
    pregunta: 'Quién habla, ante quién, para qué y qué recuerdos o datos quieres que salgan',
    ejemplo:
      'Por ejemplo: Hablo en la boda de mi hermano Jorge con Irene. De niños me enseñó a montar en bici y me ' +
      'soltó sin avisar.',
    ...DE_UNA_PIEZA,
    porParte: 'Palabras, más o menos (unas 130 por minuto)',
    elPlan: 'Qué vas a decir. Lo cambias a tu gusto.',
  },
  anuncio: {
    pregunta: 'Qué ofreces, a quién, cuánto cuesta y qué tiene que hacer quien lo quiera',
    ejemplo:
      'Por ejemplo: Clases de guitarra en mi casa, en el centro de Granada, para adultos que empiezan de cero. 15 euros ' +
      'la hora. Se me escribe al 600 111 222.',
    ...DE_UNA_PIEZA,
    elPlan: 'Qué va a decir. Lo cambias a tu gusto.',
  },
  biografia: {
    pregunta: 'De quién es la vida y lo que sabes de ella: fechas, sitios, nombres, lo que hizo',
    ejemplo:
      'Por ejemplo: La vida de mi abuela Carmen Ruiz. Nació en Úbeda en 1931. A los 14 años entró en un taller de costura. ' +
      'En 1960 abrió una mercería en Jaén y la cerró en 1996.',
    ...EN_PROSA,
    cuantas: 'Cuántas partes',
    elPlan: 'En qué etapa va cada cosa que has contado. Lo cambias a tu gusto.',
  },
  contrato: {
    pregunta: 'Quiénes firman y qué habéis acordado: qué, cuánto, cuándo y hasta cuándo',
    ejemplo:
      'Por ejemplo: Alquilo mi piso de la calle Luna 14 a Leo Paz. Yo soy Ana Ruiz. Son 800 euros al mes, un año desde el 1 ' +
      'de marzo de 2026. La fianza es de 1.600 euros.',
    ...EN_PROSA,
    cuantas: 'Cuántas cláusulas',
    porParte: 'Palabras por cláusula, más o menos',
    elPlan: 'Quiénes firman y qué dice cada cláusula. Lo que falte por decidir queda como un hueco.',
  },
  video: {
    pregunta: 'De qué va, para quién es y lo que quieres que se diga: datos, pasos, nombres',
    ejemplo:
      'Por ejemplo: Un vídeo de un minuto para enseñar a hacer pan sin amasar. 400 gramos de harina, 300 de agua, 12 horas de ' +
      'espera y 40 minutos de horno.',
    ...EN_PROSA,
    porParte: 'Palabras de cada una, más o menos (unas 130 por minuto)',
  },
  articulo: {
    pregunta: 'Primero, de qué va y para quién es. Después, lo que sabes tú: nombres, fechas, cantidades',
    ejemplo:
      'Por ejemplo: Un artículo para el blog de mi bar, sobre por qué cerramos los lunes. Lo llevamos mi mujer y yo desde ' +
      '2011. En 2023 el médico le dijo que parara.',
    ...EN_PROSA,
    elPlan: 'Qué explica cada parte y qué datos tuyos lleva. Lo cambias a tu gusto.',
  },
  manual: {
    pregunta: 'Primero, qué se va a hacer y para quién es. Después, lo que sabes tú: medidas, materiales, avisos',
    ejemplo:
      'Por ejemplo: Cómo montar un gallinero para cuatro gallinas, para alguien que no lo ha hecho nunca. El patio mide 6 ' +
      'por 4 metros. Hay zorros en la zona.',
    ...EN_PROSA,
    elPlan: 'Qué se hace en cada parte y qué datos tuyos lleva. Lo cambias a tu gusto.',
  },
  prosa: {
    pregunta: 'De qué va, para quién es y lo que sabes tú: nombres, fechas, cantidades',
    ejemplo: 'Por ejemplo: Una carta a los vecinos para avisarles de que el sábado cortan el agua de 9 a 14.',
    ...EN_PROSA,
  },
};
const preguntas = () => segunGenero(EMPEZAR);

function laIdea() {
  const { idea, va } = mesa;
  if (!idea.texto && va.idea) Object.assign(idea, { texto: va.idea.texto, escenas: va.idea.escenas });
  const texto = el('textarea', {
    id: 'es-texto',
    rows: 7,
    placeholder: preguntas().ejemplo,
    oninput: (evento) => (idea.texto = evento.target.value),
  });
  texto.value = idea.texto;
  return [
    el('h2', {}, '¿Qué quieres escribir?'),
    el('label', {}, preguntas().pregunta, texto),
    ...cuanto(preguntas().cuantas, va.cuanto.partes, idea.escenas, (escenas) => (idea.escenas = escenas)),
    ...losAjustes(),
    el('div', { class: 'acciones' }, el('button', { class: 'fuerte', onclick: empezar }, 'Proponer un plan')),
    ...comoSeEscribe(),
    el('p', { class: 'es-nota' }, 'La IA trabaja en este equipo, con Ollama. Lo que escribas no sale de aquí.'),
  ];
}

const PARADAS = {
  parte: 'Al acabar cada escena',
  capitulo: 'Al acabar cada capítulo',
  duda: 'Solo si tiene dudas (algo se le escapará)',
};
const DONDE_SE_PARA = {
  novela: ['parte', 'capitulo', 'duda'],
  relato: ['parte', 'duda'],
  guion: ['parte', 'duda'],
  ensayo: ['parte', 'capitulo', 'duda'],
  poema: ['parte', 'duda'],
  prosa: ['parte', 'duda'],
};

/** Un número entre los que admite este texto. Si solo cabe uno, no se pregunta: lo dice «Así se va a escribir». */
function cuanto(pregunta, { es, de, a }, elegido, alElegir) {
  if (de === a) return [];
  const numero = el('input', {
    type: 'number',
    min: de,
    max: a,
    value: elegido ?? es,
    onchange: () => alElegir(+numero.value),
  });
  return [el('label', {}, pregunta, numero)];
}

/** Con un solo modelo no hay nada que elegir. */
const quienEscribe = (escriben) =>
  escriben.length < 2
    ? []
    : [
        el(
          'label',
          {},
          'Quién escribe',
          el(
            'select',
            { onchange: (evento) => ajustar({ modelo: evento.target.value }) },
            ...escriben.map(({ modelo, dice, este }) => el('option', { value: modelo, selected: este }, dice)),
          ),
        ),
      ];

function losAjustes() {
  const { ajustes, cuanto: caben } = mesa.va,
    { porParte, largo } = preguntas();
  return [
    ...cuanto(porParte, caben[largo], null, (cuantas) => ajustar({ [largo]: cuantas })),
    el(
      'label',
      {},
      'Se para',
      el(
        'select',
        { onchange: (evento) => ajustar({ parar: evento.target.value }) },
        ...segunGenero(DONDE_SE_PARA).map((valor) =>
          el('option', { value: valor, selected: valor === ajustes.parar }, conSuNombre(PARADAS[valor])),
        ),
      ),
    ),
    ...quienEscribe(mesa.va.escriben),
  ];
}

const MARCAS = { escrita: '✓', cambiada: '●', 'por aprobar': '●', falta: '○' };
const DICHO = {
  escrita: 'ya en tu texto',
  cambiada: 'ya en tu texto, con un cambio por aprobar',
  'por aprobar': 'por aprobar',
  falta: 'por escribir',
};

function porDondeVa() {
  const { partes, ahora } = mesa.va,
    escritas = partes.filter(({ como }) => como === 'escrita' || como === 'cambiada').length,
    lista = [];
  let capitulo = null;
  for (const parte of partes) {
    if (parte.capitulo && parte.capitulo !== capitulo) lista.push(el('li', { class: 'es-capitulo' }, parte.capitulo));
    capitulo = parte.capitulo;
    lista.push(unaDelIndice(parte, parte.escena === ahora));
  }
  return [
    el('h2', {}, conSuNombre(`${escritas} de ${plural(partes.length, 'escena escrita', 'escenas escritas')}`)),
    el('ol', { class: 'es-indice' }, ...lista),
  ];
}

function unaDelIndice({ escena, titulo, como }, escribiendose) {
  const marca = el('span', { class: 'es-marca', 'aria-hidden': 'true' }, escribiendose ? '…' : MARCAS[como]),
    dice = escribiendose ? 'escribiéndose' : DICHO[como],
    nombre = `${escena}. ${titulo}`;
  return el(
    'li',
    { class: escribiendose ? 'ahora' : como.replace(' ', '-') },
    marca,
    como === 'escrita'
      ? el('button', { class: 'es-enlace', title: 'Ver en tu texto', onclick: () => irEditor(escena) }, nombre)
      : el('span', { title: dice }, nombre),
    el('span', { class: 'es-oculto' }, ` (${dice})`),
  );
}

function losBotones() {
  const { va } = mesa;
  if (pensando())
    return [
      el(
        'div',
        { class: 'acciones' },
        el(
          'button',
          { onclick: parar, disabled: mesa.parando },
          mesa.parando ? 'Parando… (acaba la frase que está diciendo)' : 'Parar',
        ),
      ),
    ];
  const esperaAlAutor = va.plan || va.por_aprobar.length,
    seguirSinAprobar = va.por_aprobar.length && va.como === 'parada';
  if (!falta() || (esperaAlAutor && !seguirSinAprobar)) return [];
  const empezada = va.partes.some(({ como }) => como !== 'falta');
  return [
    el(
      'div',
      { class: 'acciones' },
      el(
        'button',
        { class: seguirSinAprobar ? '' : 'fuerte', onclick: () => hacer('seguir') },
        empezada ? 'Seguir escribiendo' : 'Empezar a escribir',
      ),
    ),
  ];
}

const pensando = () => mesa.va.como === 'pensando';
const falta = () => mesa.va.partes.some(({ como }) => como === 'falta');

// A la derecha: lo que hace la IA, o lo que espera tu aprobación

function laHoja() {
  const { va } = mesa;
  if (va.no_puede) return [];
  if (pensando()) return loQueHace();
  const loQueToca = va.plan
    ? elPlan()
    : va.por_aprobar.length
      ? pintarPorAprobar(va.por_aprobar, mesa.cambios, { ...acciones, falta: falta() })
      : va.partes.length
        ? [...enBlanco(), ...loQueDiscuten()]
        : [...comoFunciona(), ...loQueDiscuten()];
  return [...loQueFallo(), ...loQueToca];
}

const DE_UN_ARTICULO = 'Qué cambiarías: «empieza por lo que pasó», «no expliques lo que ya se sabe»…';
const DE_UN_MANUAL = 'Qué cambiarías: «las herramientas, al principio», «en menos pasos»…';
const PLANES = {
  novela: () => pintarPlan(mesa.va.plan, mesa.cambios, acciones),
  relato: () => pintarPlan(mesa.va.plan, mesa.cambios, acciones, { conCapitulos: false }),
  guion: () => pintarPlan(mesa.va.plan, mesa.cambios, acciones, { conCapitulos: false }),
  ensayo: () => pintarPlanDeEnsayo(mesa.va.plan, mesa.va.material.notas, mesa.cambios, acciones),
  poema: () => pintarPlanDePoemas(mesa.va.plan, mesa.cambios, acciones),
  biografia: () =>
    pintarPlanRepartido(mesa.va.plan, mesa.cambios, acciones, {
      cabeza: deUnaVida,
      ejemplo: 'Qué cambiarías: «junta los dos primeros», «que empiece por la tienda»…',
    }),
  contrato: () =>
    pintarPlanRepartido(mesa.va.plan, mesa.cambios, acciones, {
      cabeza: deUnAcuerdo,
      ejemplo: 'Qué cambiarías: «añade qué pasa si se retrasa», «la fianza, aparte»…',
    }),
  video: () =>
    pintarPlanRepartido(mesa.va.plan, mesa.cambios, acciones, {
      ejemplo: 'Qué cambiarías: «empieza por el resultado», «en dos bloques»…',
    }),
  articulo: () => pintarPlanRepartido(mesa.va.plan, mesa.cambios, acciones, { ejemplo: DE_UN_ARTICULO }),
  manual: () => pintarPlanRepartido(mesa.va.plan, mesa.cambios, acciones, { ejemplo: DE_UN_MANUAL }),
  prosa: () => pintarPlanDeProsa(mesa.va.plan, mesa.cambios, acciones),
};
const elPlan = () => segunGenero(PLANES)();

/** Con algo por aprobar no hace falta «Volver a intentarlo»: al aprobarlo, sigue; y se puede pedir otra cosa. */
function loQueFallo() {
  if (mesa.va.como === 'parada')
    return [el('p', { class: 'es-aviso' }, 'Está parada. Lo que has aprobado sigue en su sitio.')];
  if (mesa.va.como !== 'error') return [];
  return [
    el(
      'p',
      { class: 'es-aviso mal' },
      `La IA no ha podido seguir: ${mesa.va.error} `,
      mesa.va.por_aprobar.length ? null : el('button', { onclick: () => hacer('seguir') }, 'Volver a intentarlo'),
    ),
  ];
}

function loQueHace() {
  const { ahora, partes, diario } = mesa.va,
    parte = partes.find(({ escena }) => escena === ahora),
    sinParte = partes.length ? 'Intentando refutarlo' : 'Pensando el plan';
  return [
    el('h1', {}, parte ? conSuNombre(`Escribiendo la escena ${ahora}, `) + `«${parte.titulo}»` : sinParte),
    el('p', { class: 'es-nota' }, 'Tarda unos minutos. Puedes seguir con otra cosa: te avisa al acabar.'),
    el('ol', { class: 'es-diario' }, ...diario.map((dicho) => el('li', {}, dicho))),
  ];
}

const comoFunciona = () =>
  [
    el('h1', {}, 'La IA escribe, tú decides'),
    el(
      'ol',
      { class: 'es-pasos' },
      el('li', {}, el('b', {}, 'Cuentas la idea. '), 'Con dos o tres frases basta.'),
      el('li', {}, el('b', {}, 'Apruebas el plan. '), preguntas().elPlan),
      el(
        'li',
        {},
        el('b', {}, conSuNombre('Apruebas cada escena. ')),
        'Corriges lo que quieras, pides cambios con tus palabras o pides otra versión.',
      ),
    ),
    versifica() ? el('p', {}, 'La IA propone los versos; las sílabas y las rimas las cuenta Ghostwriter.') : null,
    el('p', {}, 'Nada entra en tu texto hasta que lo apruebas, y siempre lo puedes deshacer.'),
  ].filter(Boolean);

/** Un texto que defiende algo se puede poner a prueba en cuanto haya algo que discutir. */
function loQueDiscuten() {
  const { discusion, partes } = mesa.va,
    hayAlgo = partes.some(({ como }) => como === 'escrita') || estado.historia.tesis || estado.historia.ideas?.length;
  return discusion && hayAlgo ? laDiscusion(discusion, hacer) : [];
}

/** Desde otra vista: viene aquí y le pide a la IA que intente refutarlo. */
async function ponerAPrueba() {
  estado.vista = 'escritor';
  pintar();
  await hacer('refutar');
}

function enBlanco() {
  if (falta()) {
    const faltan = mesa.va.partes.filter(({ como }) => como === 'falta').length;
    return [
      el('h1', {}, conSuNombre(`${faltan === 1 ? 'Falta una escena' : `Faltan ${faltan} escenas`} por escribir`)),
      el(
        'p',
        {},
        'La IA escribe lo que falta siguiendo tu plan y lo que ya hay. Se para donde le digas a la izquierda.',
      ),
    ];
  }
  return [
    el('h1', {}, conSuNombre('No falta ninguna escena')),
    el('p', {}, 'Lo que escribe la IA es un primer borrador: ahora te toca hacerlo tuyo.'),
    el(
      'div',
      { class: 'acciones' },
      el('button', { class: 'fuerte', onclick: () => irEditor(mesa.va.partes[0].escena) }, 'Leerlo desde el principio'),
    ),
  ];
}

// Hacer

/** Con cada cosa que se pide va lo que el autor haya corregido. */
const pedir = (accion, datos, { archivo, cambios } = mesa) =>
  api('escribir', { archivo, accion, ...cambios, ...datos });

/** Pide algo y enseña cómo queda. Lo que se aprueba cambia la historia: se vuelve a leer. */
async function hacer(accion, datos = {}) {
  if (mesa.ocupado) return;
  mesa.ocupado = true;
  clearTimeout(mesa.guardar);
  try {
    if (editorSucio()) await guardarEditor(); // la IA sigue lo guardado: lo escrito cuenta
    alDia(await pedir(accion, datos));
    mesa.cambios = {};
    if (accion === 'aprobar') {
      anunciar('guardado');
      await releerSiEs(mesa.archivo);
    }
    decir('');
    if (pensando()) seguir();
  } catch (error) {
    decir(error.message);
  } finally {
    mesa.ocupado = false;
  }
  pintarSiSeVe();
}

const CADA_CUANTO = 900;

/** Lo que se corrige se guarda solo, sin repintar: el autor está escribiendo ahí. */
function corregir(cambio) {
  mesa.cambios = { ...mesa.cambios, ...cambio, textos: { ...mesa.cambios.textos, ...cambio.textos } };
  clearTimeout(mesa.guardar);
  mesa.guardar = setTimeout(guardarLoCorregido, CADA_CUANTO, mesa);
}

async function guardarLoCorregido(suya) {
  const { cambios, va } = suya,
    haPasadoAlgo = () => mesa !== suya || suya.ocupado || suya.va !== va;
  try {
    const queda = await pedir('corregir', {}, suya);
    if (haPasadoAlgo()) return;
    suya.va = queda;
    if (suya.cambios === cambios) suya.cambios = {}; // si no, ha seguido escribiendo
    decir('');
  } catch (error) {
    if (!haPasadoAlgo()) decir(error.message);
  }
}

const acciones = { hacer, corregir };

function alDia(va) {
  Object.assign(mesa, { va, parando: mesa.parando && va.como === 'pensando' });
}

function pintarSiSeVe() {
  if (estado.vista !== 'escritor') return;
  const antes = $('es-hoja').scrollTop;
  pintarLaMesa();
  $('es-hoja').scrollTop = pensando() ? antes : 0;
}

function empezar() {
  const { texto, escenas } = mesa.idea;
  if (!texto.trim()) return $('es-texto').focus();
  hacer('empezar', { idea: texto, escenas: escenas ?? mesa.va.cuanto.partes.es });
}

async function parar() {
  mesa.parando = true;
  pintarSiSeVe();
  try {
    await pedir('parar');
  } catch (error) {
    decir(error.message);
  }
}

async function ajustar(ajuste) {
  try {
    const { ajustes, cuanto: caben } = await pedir('ajustar', ajuste);
    Object.assign(mesa.va, { ajustes, cuanto: caben });
  } catch (error) {
    decir(error.message);
  }
}

/** Cambia de qué tipo es el texto o lo que se pide para él: se escribe en su .ghost y cuenta desde lo próximo. */
async function ponerComo(cambio) {
  const { archivo } = mesa;
  mesa.comoAbierta = true;
  try {
    if (editorSucio()) await guardarEditor();
    const historia = await api('como', { archivo, ...cambio });
    if (mesa.archivo !== archivo || estado.historia.archivo !== archivo) return;
    Object.assign(estado, { historia, editor: null });
    anunciar('guardado');
    decir('');
  } catch (error) {
    decir(error.message);
  }
  const { id } = document.activeElement; // quizá ya está en la casilla siguiente
  pintar();
  if (id) $(id)?.focus();
}

async function cargar() {
  if (mesa.ocupado) return;
  const { archivo } = mesa;
  try {
    const va = await api('escritura?' + new URLSearchParams({ archivo: mesa.archivo })),
      igual = JSON.stringify(va) === JSON.stringify(mesa.va);
    if (igual || mesa.archivo !== archivo) return;
    alDia(va);
    pintarSiSeVe();
  } catch (error) {
    decir(error.message);
  }
}

/** La IA ha dado un paso, o ha acabado. */
async function alEscribir() {
  if (mesa.archivo !== estado.historia?.archivo) return;
  const estaba = mesa.va && pensando();
  await cargar();
  if (estaba && !pensando()) await releerSiEs(mesa.archivo); // si le has dicho que siga sola, ha cambiado el texto
}

export function preparar() {
  escuchar('escribiendo', alEscribir);
  escuchar('poner a prueba', ponerAPrueba);
}
