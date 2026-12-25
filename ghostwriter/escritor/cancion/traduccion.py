"""El plan de una canción, llevado al lenguaje .ghost: el de un poema y, además, lo que dice su estribillo."""

from __future__ import annotations

from ghostwriter.catalogo.reglas import EL_ESTRIBILLO
from ghostwriter.escritor.poema import traduccion
from ghostwriter.lenguaje import lectura, sintaxis

POCO = 3  # palabras: menos no es un estribillo


def lleva_estribillo(genero):
    """Un corrido, por ejemplo, no."""
    return EL_ESTRIBILLO.clave in genero.configuracion().reglas


def asentar(plan, idea, desde=None):
    if not lleva_estribillo(lectura.leer(idea.ghost).genero):
        for cancion in plan.get("poemas") or []:
            cancion.pop("estribillo", None)
    return traduccion.asentar(plan, idea, desde)


class Traduccion(traduccion.Traduccion):
    def lo_demas(self, poema, titulo):
        if not lleva_estribillo(self.suyo.genero):
            return []
        dice = sintaxis.limpio(str(poema.get("estribillo") or ""))[:300]
        if len(dice.split()) < POCO:
            self.errores.append(self.decir(f"La escena «{titulo}» no tiene estribillo: di en una frase qué se repite."))
        return [f"  # estribillo: {dice or '?'}"]
