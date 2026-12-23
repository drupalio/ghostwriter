import { estado } from '../base/estado.js';

/**
 * Supone que algo ocurre y sigue las reglas del mundo, sumándolo a lo que ya ha pasado (`activos`).
 *
 *   pasaria   suceso → { seguro, paso }: lo que vendría después, y a cuántas reglas de distancia
 *   impediria las reglas que harían imposible algo
 *   faltaria  las reglas en las que participa, pero a las que les falta otra causa
 */
export function suponer(supuesto, activos) {
  const { reglas } = estado.historia,
    pasaria = new Map([[supuesto, { seguro: true, paso: 0 }]]),
    haPasado = (suceso) => pasaria.has(suceso) || activos.has(suceso),
    esSeguro = (suceso) => activos.has(suceso) || !!pasaria.get(suceso)?.seguro,
    leAfecta = (regla) => regla.causas.some((causa) => pasaria.has(causa)) && regla.causas.every(haPasado),
    estaImpedido = (suceso) =>
      reglas.some((regla) => regla.efecto === 'impide' && regla.suceso === suceso && regla.causas.every(esSeguro));
  let hayMas = true;
  while (hayMas) {
    hayMas = false;
    for (const regla of reglas) {
      const { efecto, suceso, causas } = regla;
      if (efecto === 'impide' || !leAfecta(regla) || activos.has(suceso) || estaImpedido(suceso)) continue;
      const seguro = efecto === 'causa' && causas.every(esSeguro),
        ya = pasaria.get(suceso);
      if (ya && (ya.seguro || !seguro)) continue;
      const paso = Math.max(...causas.map((causa) => pasaria.get(causa)?.paso ?? 0)) + 1;
      pasaria.set(suceso, { seguro, paso });
      hayMas = true;
    }
  }
  const impediria = reglas.filter((regla) => regla.efecto === 'impide' && leAfecta(regla)),
    faltaria = reglas.filter(
      ({ efecto, causas }) => efecto !== 'impide' && causas.includes(supuesto) && !causas.every(haPasado),
    );
  pasaria.delete(supuesto);
  return { pasaria, impediria, faltaria };
}
