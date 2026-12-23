/** «Cuándo ocurre…»: la fecha, la duración y el orden de la escena abierta. */

import { preguntar } from '../base/dialogos.js';
import { decir, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { cambiar } from '../historia/cambios.js';
import { deEscena } from '../historia/datos.js';

const DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'];
const FECHA_COMPLETA = /^\d{4}-\d\d-\d\d$|^\d\d-\d\d$/;
const FECHA_APROXIMADA = /^(hacia|antes|después|despues|entre)$/i;

export async function cuandoOcurre() {
  const tiempo = leerTiempo(),
    campos = crearCampos(tiempo);
  const guardar = await preguntar(
    'Cuándo ocurre',
    'Guardar',
    pareja(['Fecha', campos.fecha], ['Hora', campos.hora]),
    el('label', {}, 'Día de la semana', campos.dia),
    el('label', {}, 'Duración', campos.dura),
    el('label', {}, 'Ocurre después de', campos.tras),
    pareja(['Pasan al menos', campos.alMenos], ['Pasan como mucho', campos.comoMucho]),
  );
  if (!guardar) return;
  const dicho = Object.fromEntries(Object.entries(campos).map(([nombre, campo]) => [nombre, campo.value.trim()]));
  if (dicho.hora && !FECHA_COMPLETA.test(dicho.fecha))
    return decir('Para indicar la hora hace falta la fecha completa.');
  if ((dicho.alMenos || dicho.comoMucho) && !dicho.tras) return decir('Indica después de qué escena ocurre.');
  cambiar({ accion: 'tiempo', escena: estado.escena, lineas: [...escribirTiempo(dicho), ...tiempo.otrosTras] });
}

const pareja = (...campos) =>
  el('div', { class: 'pareja' }, ...campos.map(([nombre, campo]) => el('label', {}, nombre, campo)));

/** Lo que ya dicen los hechos de la escena. El diálogo solo enseña el primer «tras»; los demás se conservan. */
function leerTiempo() {
  const hechos = deEscena(estado.escena),
    argumentos = (verbo) => hechos.filter((hecho) => hecho.verbo === verbo).map((hecho) => hecho.args),
    [cuando = []] = argumentos('cuando'),
    [tras = [], ...otros] = argumentos('tras'),
    margen = (nombre) => tras.join(' ').match(new RegExp(nombre + ' (\\S+)'))?.[1],
    esAproximada = FECHA_APROXIMADA.test(cuando[0] || '');
  return {
    fecha: esAproximada ? cuando.join(' ') : cuando[0],
    hora: esAproximada ? '' : cuando[1],
    dia: DIAS.find((dia) => dia === argumentos('dia')[0]?.[0]),
    dura: argumentos('dura').at(-1)?.[0],
    tras: tras[0],
    alMenos: margen('al menos'),
    comoMucho: margen('como mucho'),
    otrosTras: otros.map((argumentos) => 'tras ' + argumentos.join(' ')),
  };
}

function crearCampos(tiempo) {
  const escribir = (placeholder) => el('input', { placeholder }),
    elegir = (opciones) =>
      el(
        'select',
        {},
        el('option', { value: '' }, 'No lo indico'),
        ...opciones.map(([valor, texto]) => el('option', { value: valor }, texto)),
      ),
    otras = estado.historia.escenas.filter((escena) => escena.id !== estado.escena);
  const campos = {
    fecha: escribir('1998-03-12, 1998, 03-12, hacia 1998, antes de 1998…'),
    hora: escribir('22:00'),
    dia: elegir(DIAS.map((dia) => [dia, dia])),
    dura: escribir('45m, 2h o 1d'),
    tras: elegir(otras.map(({ id, titulo }) => [id, `${id}. ${titulo}`])),
    alMenos: escribir('2h'),
    comoMucho: escribir('3d'),
  };
  for (const [nombre, campo] of Object.entries(campos)) campo.value = tiempo[nombre] || '';
  return campos;
}

function escribirTiempo({ fecha, hora, dia, dura, tras, alMenos, comoMucho }) {
  const lineas = [];
  if (fecha) lineas.push(`cuando ${fecha}${hora ? ' ' + hora : ''}`);
  if (dia) lineas.push('dia ' + dia);
  if (dura) lineas.push('dura ' + dura);
  if (tras)
    lineas.push(`tras ${tras}${alMenos ? ' al menos ' + alMenos : ''}${comoMucho ? ' como mucho ' + comoMucho : ''}`);
  return lineas;
}
