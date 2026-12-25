"""Los avisos de una historia, en el orden en que los enseña la app."""

from __future__ import annotations

from ghostwriter.nucleo import cumplimiento
from ghostwriter.saga import referencias
from ghostwriter.textos.avisos import CLASES


def avisos(nucleo, frases_de, resueltos, citas_perdidas, del_texto=()):
    """`frases_de`: {línea: su hecho, en español}. `resueltos`: lo que explican otros libros de la saga, que no se
    avisa. `citas_perdidas`: los hechos cuya cita ya no está en el texto. `del_texto`: lo que dice
    la comprobación de su género (textos/avisos.py)."""
    redaccion = _Redaccion(nucleo, frases_de)
    pendientes = nucleo.libro.pendientes
    return [
        *(redaccion.del_texto(aviso) for aviso in del_texto),
        *(
            redaccion.aviso(
                "choque", choque.regla.tipo, choque.regla.motivo, choque.hechos, choque.regla.pista, _primera(choque)
            )
            for choque in nucleo.conflictos
        ),
        *(
            redaccion.aviso("hueco", "sin explicar", texto, [hecho])
            for texto, hecho in nucleo.sin_explicar
            if texto not in resueltos
        ),
        *(redaccion.aviso("cita", "cita", "Esta cita no está en el manuscrito", [hecho]) for hecho in citas_perdidas),
        *(
            redaccion.aviso("cita", "sin resolver", f"No se pudo decidir: {regla.motivo}", regla.hechos)
            for regla in nucleo.sin_resolver
        ),
        *(
            redaccion.aviso("abierto", "abierto", texto, [hecho])
            for texto, hecho in nucleo.abiertos
            if texto not in resueltos
        ),
        *(redaccion.aviso("pendiente", "pendiente", texto, [hecho]) for texto, hecho in pendientes),
        *(
            redaccion.aviso(
                "abierto", "plan", cumplimiento.decir(escena, texto, nucleo.historia), [hecho], escena=escena
            )
            for escena, texto, hecho in nucleo.por_escribir
        ),
        *(
            redaccion.aviso(
                "intencional",
                choque.regla.tipo,
                f"{choque.regla.motivo}. Motivo: {motivo}",
                choque.hechos,
                escena=escena,
            )
            for choque, escena, motivo in nucleo.intencionales
        ),
    ]


def _primera(choque):
    return choque.regla.escenas[0] if choque.regla.escenas else None


class _Redaccion:
    def __init__(self, nucleo, frases_de):
        self.frases_de = frases_de
        self.trasfondos = {ident: f"«{escena.titulo}»" for ident, escena in nucleo.historia.trasfondos.items()}

    def aviso(self, clase, tipo, motivo, hechos, pista="", escena=None):
        return {
            "clase": clase,
            "tipo": tipo,
            "motivo": referencias.con_trasfondos(motivo, self.trasfondos),
            "hechos": [
                {
                    "linea": hecho.linea,
                    "escena": hecho.escena,
                    "cita": hecho.cita,
                    "frase": self.frases_de.get(hecho.linea, hecho.texto),
                }
                for hecho in hechos
            ],
            "pista": pista,
            "escena": escena or next((hecho.escena for hecho in reversed(hechos) if hecho.escena), None),
        }

    def del_texto(self, aviso):
        clase = CLASES[aviso.clase]
        dicho = self.aviso(clase.como, "texto", aviso.motivo, aviso.hechos, escena=aviso.parte)
        if aviso.sitio:  # lo que no está anotado no tiene hecho: se enseña la frase, y dónde está
            frase = f"«{aviso.frase}»" if aviso.frase else "al final"
            dicho["hechos"] = [
                {"linea": None, "escena": aviso.parte, "cita": None, "frase": frase, "sitio": aviso.sitio}
            ]
        return {**dicho, "nombre": clase.nombre, "que": aviso.clase, "cosas": aviso.cosas}
