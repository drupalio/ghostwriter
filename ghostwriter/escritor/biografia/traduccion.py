"""El plan de una biografía, llevado al lenguaje .ghost: de quién es la vida y qué se cuenta en cada etapa."""

from __future__ import annotations

import re

from ghostwriter.escritor.prosa import reparto
from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.textos import cronologia

QUIEN_LO_CUENTA = "quien lo cuenta"  # unas memorias en las que no se dice el nombre
EJEMPLO = {
    "quien": "Julián Ferrer",
    "nace": "1921-05-09",
    "muere": "1998",
    "titulo": "Julián Ferrer, el relojero de la plaza",
    "partes": [
        {"datos": [2, 3], "titulo": "Un taller en el portal"},
        {"datos": [5, 4, 6], "titulo": "Los relojes de la estación"},
    ],
    "fuera": [1],
}


LE_VALE_A_CUALQUIERA = re.compile(
    r"\b(infancia|niñez|juventud|madurez|vejez|legado|herencia|primeros (?:años|pasos)|[úu]ltimos años|independencia|trayectoria)\b",
    re.I,
)


class Traduccion(reparto.Traduccion):
    def cabeza(self):
        if self.suyo.vida:
            return [self.suyo.vida.hecho.texto]
        cuando = [f"{verbo} {fecha}" for verbo in ("nace", "muere") if (fecha := self._fecha(verbo))]
        quien = reparto.limpio(self.plan.get("quien"), 80)
        if quien and not self.lo_ha_dicho(f"Es {quien}"):
            self.errores.append(f"El autor no ha hablado de «{quien}»: en «quien» pon el nombre que da él, o nada.")
        if not quien and not cuando:
            return []
        return [" ".join([f'vida "{quien or QUIEN_LO_CUENTA}"', *cuando])]

    def _fecha(self, cual):
        """La que ha puesto el modelo, si la ha dicho el autor."""
        fecha = reparto.limpio(self.plan.get(cual), 10)
        if not fecha:
            return None
        try:
            anio = fechas.leer_fecha(fecha)[0].year
        except ErrorGhost as e:
            self.errores.append(f"En «{cual}»: {e}")
            return None
        if str(anio) not in self.dicho:
            self.errores.append(f"El autor no dice «{anio}»: en «{cual}» pon solo la fecha que da él, o nada.")
            return None
        return fecha

    def comprobar(self, partes):
        """Las etapas van en el orden en que pasaron."""
        anterior = None
        self.dudas += [
            f"El título «{parte.get('titulo')}» le vale a cualquiera: pon lo que pasó, con un nombre o una cosa de sus datos."
            for parte in partes
            if len(partes) > 1 and LE_VALE_A_CUALQUIERA.search(str(parte.get("titulo")))
        ]
        for parte in partes:
            anios = cronologia.anios("\n".join(parte.get("dicen") or []))
            if not anios:
                continue
            if anterior and min(anios) < anterior[0]:
                self.errores.append(
                    f"«{parte.get('titulo')}» empieza en {min(anios)} y va detrás de «{anterior[1]}», que empieza en "
                    f"{anterior[0]}: ponlas en el orden en que pasaron."
                )
            anterior = min(anios), parte.get("titulo")
