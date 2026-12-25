"""El plan de un guion, llevado al lenguaje .ghost: el de un relato y, en cada escena, su encabezado."""

from __future__ import annotations

from ghostwriter.escritor.guion.textos import DENTRO
from ghostwriter.escritor.novela import traduccion
from ghostwriter.lenguaje import lectura
from ghostwriter.textos import guion


class Escena(traduccion.Escena):
    def _quien_esta(self):
        """También quien hace algo en ella y se le ha olvidado apuntar: «Lola la sigue». Sin eso, no podría hablar."""
        nombres = [ficha.get("nombre") for ficha in self.traduccion.plan.get("personajes") or []]
        hacen = [quien for quien in nombres if quien and guion.hace_algo(quien, self.datos.get("que_pasa"))]
        self.datos = {**self.datos, "presentes": [*self._lista("presentes"), *hacen]}
        super()._quien_esta()

    def lo_demas(self, lugar):
        if not lugar:
            return
        hora = str(self.datos.get("hora") or "").partition(":")[0]
        dentro = None if self.traduccion.en_el_escenario else self.datos.get("donde_es") == DENTRO
        dicho = guion.hacer_encabezado(lugar, int(hora) if hora.isdigit() else None, dentro)
        self.lineas.append(f'  encabezado "{dicho}"')


class Traduccion(traduccion.Traduccion):
    ESCENA = Escena

    def __init__(self, plan, idea, modelo, pedidas=None):
        self.en_el_escenario = guion.en_el_escenario(lectura.leer(idea.ghost).genero)
        super().__init__(plan, idea.texto, modelo, pedidas, es_un_relato=True)
