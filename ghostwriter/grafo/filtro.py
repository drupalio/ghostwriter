"""Qué parte del grafo se enseña: un periodo y las capas ocultas."""

from __future__ import annotations

from ghostwriter.grafo.elementos import CAPAS, TIPOS, ErrorGrafo
from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.modelo import ErrorGhost


def leer_fecha(texto, fin=False):
    """«1990», «2004-03» o «2024-03-01»: el primer día del periodo (o el último, con fin)."""
    try:
        a, b = fechas.leer_fecha(str(texto).strip())
    except ErrorGhost as e:
        raise ErrorGrafo(str(e)) from None
    return b if fin else a


class Filtro:
    """Lo que se enseña: un periodo de la historia y las capas o tipos de nodo que se ocultan."""

    def __init__(self, desde=None, hasta=None, ocultar=(), profundidad=1):
        self.desde = leer_fecha(desde) if desde else None
        self.hasta = leer_fecha(hasta, fin=True) if hasta else None
        if self.desde and self.hasta and self.desde > self.hasta:
            raise ErrorGrafo("el periodo acaba antes de empezar")
        ocultar = [x for x in (ocultar.split(",") if isinstance(ocultar, str) else ocultar or []) if x]
        raros = [x for x in ocultar if x not in CAPAS and x not in TIPOS]
        if raros:
            raise ErrorGrafo(
                f"no sé ocultar «{raros[0]}»: puedes ocultar capas ({', '.join(CAPAS)}) o tipos "
                f"({', '.join(t for t in TIPOS if t not in ('historia', 'capa'))})"
            )
        self.ocultar = set(ocultar)
        try:
            self.profundidad = int(profundidad or 1)
        except ValueError:
            self.profundidad = 0
        if not 1 <= self.profundidad <= 3:
            raise ErrorGrafo("la profundidad es un número del 1 al 3")

    def periodo(self):
        return bool(self.desde or self.hasta)

    def como_dict(self):
        return {
            k: v
            for k, v in {
                "desde": self.desde and self.desde.isoformat(),
                "hasta": self.hasta and self.hasta.isoformat(),
                "ocultar": sorted(self.ocultar),
                "profundidad": self.profundidad if self.profundidad > 1 else None,
            }.items()
            if v
        }
