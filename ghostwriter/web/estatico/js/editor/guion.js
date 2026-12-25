/** Un guion en la vista previa: quien habla, en negrita; debajo, cómo lo dice y lo que dice. La misma forma de escribirlo la
 * lee ghostwriter/manuscrito/dialogos.py. */

const MAYUSCULA = 'A-ZÁÉÍÓÚÜÑ',
  NOMBRE = `[${MAYUSCULA}][${MAYUSCULA}0-9'’-]*(?: [${MAYUSCULA}0-9][${MAYUSCULA}0-9'’.-]*){0,3}`,
  HABLA = new RegExp(`^(${NOMBRE})\\s*(\\([^()\\n]*\\))?\\s*:\\s*(\\([^()\\n]*\\))?\\s*(.*)$`, 'gm');

export const deGuion = (texto) =>
  texto.replace(HABLA, (_, quien, antes, despues, dice) =>
    [`\n**${quien}**`, antes ?? despues, `${dice}\n`].filter(Boolean).join('  \n'),
  );
