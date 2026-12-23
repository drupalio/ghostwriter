/** El calendario: cada escena en su día. Se arrastra a otro para cambiarle la fecha. */

import { decir, el, icono } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { cambiar } from '../historia/cambios.js';
import { escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';

const MINUTOS_DEL_DIA = 1440;
const DIA_DE_1970 = 719163; // los días se cuentan desde el año 1, como en Python
const HUECO = 21; // días sin nada a partir de los que ya es otra época

export function calendario() {
  const { escenas, avisos } = estado.historia,
    conFecha = escenas
      .filter((escena) => escena.momento)
      .map(fechar)
      .sort((una, otra) => una.escena.momento.minuto - otra.escena.momento.minuto),
    sinFecha = escenas.filter((escena) => !escena.momento).map((escena) => ({ escena })),
    seguidas = laEpocaPrincipal(conFecha),
    aparte = conFecha.filter((cita) => !seguidas.includes(cita)),
    chocan = new Set(
      avisos.filter(({ clase }) => clase === 'choque').flatMap(({ hechos }) => hechos.map(({ escena }) => escena)),
    );
  const tarjetas = (citas, detalle) => citas.map((cita) => tarjeta(cita, chocan.has(cita.escena.id), detalle));
  return el(
    'section',
    {},
    el('h2', { style: 'display:flex;gap:6px;align-items:center' }, icono('calendario'), '¿Qué día pasa cada escena?'),
    el(
      'p',
      { class: 'dato', style: 'margin:0 0 8px' },
      seguidas.length
        ? 'Cada escena en su día. Arrastra una a otro día para cambiar su fecha; si alguien no llega a tiempo, se marca en rojo.'
        : 'Ninguna escena tiene fecha todavía. Ponle una con «Cuándo…» en Escribir y aparecerá aquí.',
    ),
    el(
      'div',
      { class: 'cal' },
      sinFecha.length || !conFecha.length
        ? columna(
            'Sin fecha',
            { vacia: !sinFecha.length, aparte: true },
            ...tarjetas(sinFecha),
            pieDeSinFecha(sinFecha),
          )
        : null,
      aparte.length
        ? columna('Otras fechas', { vacia: true, aparte: true }, el('div', {}, ...tarjetas(aparte, fechaYHora)))
        : null,
      ...losDiasDe(seguidas).map((dia) => {
        const suyas = seguidas.filter((cita) => cita.dia === dia);
        return dondeSoltar(dia, columna(decirDia(dia), { vacia: !suyas.length }, ...tarjetas(suyas)));
      }),
    ),
  );
}

/** { escena, dia, minuto (del día), precision: exacta, deducida o dia } */
function fechar(escena) {
  const { minuto, precision } = escena.momento;
  return { escena, dia: Math.floor(minuto / MINUTOS_DEL_DIA), minuto: minuto % MINUTOS_DEL_DIA, precision };
}

/** El grupo más grande de escenas seguidas. Las de otras épocas dejarían cientos de columnas vacías: van aparte. */
function laEpocaPrincipal(citas) {
  const epocas = [];
  for (const cita of citas) {
    const ultima = epocas.at(-1);
    if (ultima && cita.dia - ultima.at(-1).dia <= HUECO) ultima.push(cita);
    else epocas.push([cita]);
  }
  return epocas.reduce((mayor, epoca) => (epoca.length > mayor.length ? epoca : mayor), []);
}

/** De un día antes de la primera a un día después de la última, para poder moverlas. */
function losDiasDe(citas) {
  if (!citas.length) return [];
  const primero = citas[0].dia - 1;
  return Array.from({ length: citas.at(-1).dia + 2 - primero }, (_, i) => primero + i);
}

// Decir las fechas

const fechaDe = (dia) => new Date((dia - DIA_DE_1970) * MINUTOS_DEL_DIA * 60000);

const enNumeros = (dia) => fechaDe(dia).toISOString().slice(0, 10);

const decirDia = (dia) =>
  fechaDe(dia).toLocaleDateString('es-ES', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });

const hora = (minuto) => [Math.floor(minuto / 60), minuto % 60].map((n) => String(n).padStart(2, '0')).join(':');

const fechaYHora = ({ dia, minuto, precision }) => enNumeros(dia) + (precision === 'exacta' ? ' ' + hora(minuto) : '');

function horaYLugar({ escena, minuto, precision }) {
  const cuando = { exacta: () => hora(minuto), deducida: () => 'fecha deducida', dia: () => 'a lo largo del día' };
  return [cuando[precision]?.(), escena.lugar].filter(Boolean).join(' · ') || 'sin lugar';
}

// Pintar

const columna = (titulo, { vacia, aparte }, ...dentro) =>
  el(
    'div',
    { class: 'cal-dia' + (vacia ? ' vacio' : '') + (aparte ? ' aparte' : '') },
    el('h3', {}, titulo),
    ...dentro,
  );

const pieDeSinFecha = ({ length: cuantas }) =>
  el(
    'p',
    { class: 'dato', style: 'margin:0;font-size:12px' },
    cuantas ? 'Arrástralas a un día.' : 'Todas tienen fecha.',
  );

function tarjeta(cita, choca, detalle = horaYLugar) {
  const { id, titulo } = cita.escena;
  return el(
    'button',
    {
      class: 'tarjeta' + (choca ? ' choque' : ''),
      draggable: 'true',
      title: 'Arrástrala a otro día para cambiar su fecha. Pulsa para abrirla.',
      onclick: () => ir(id),
      ondragstart: ({ dataTransfer, currentTarget }) => {
        estado.arrastrada = id;
        dataTransfer.setData('text/plain', titulo);
        dataTransfer.effectAllowed = 'move';
        currentTarget.classList.add('levantada');
      },
      ondragend: ({ currentTarget }) => {
        estado.arrastrada = null;
        currentTarget.classList.remove('levantada');
      },
    },
    icono('agarre', 'ico agarre'),
    el('span', {}, `${id}. ${titulo}`, el('small', {}, detalle(cita))),
  );
}

// Arrastrar

function dondeSoltar(dia, caja) {
  caja.ondragover = (evento) => {
    if (!estado.arrastrada) return;
    evento.preventDefault();
    caja.classList.add('soltar');
  };
  caja.ondragleave = ({ relatedTarget }) => {
    if (!caja.contains(relatedTarget)) caja.classList.remove('soltar');
  };
  caja.ondrop = (evento) => {
    evento.preventDefault();
    caja.classList.remove('soltar');
    if (estado.arrastrada) pasarA(dia, escenaDe(estado.arrastrada));
  };
  return caja;
}

/** Cambia el día y conserva la hora, si la tenía. Se escribe donde estuviera su «cuando». */
async function pasarA(dia, escena) {
  const cita = escena.momento && fechar(escena);
  if (cita?.dia === dia) return;
  const aLas = cita?.precision === 'exacta' ? hora(cita.minuto) : null;
  if (!(await cambiar({ accion: 'fecha', escena: escena.id, fecha: enNumeros(dia), hora: aLas }))) return;
  decir(
    `«${escena.titulo}» pasa ahora el ${decirDia(dia)}${aLas ? ' a las ' + aLas : ''}. «Deshacer» lo devuelve.`,
    true,
  );
}
