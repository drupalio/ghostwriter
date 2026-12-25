"""El plan de una tesis, llevado al lenguaje .ghost: el de un ensayo, con sus secciones dentro de capítulos."""

from __future__ import annotations

from ghostwriter.escritor.ensayo import traduccion
from ghostwriter.escritor.tesis.textos import CAPITULOS
from ghostwriter.lenguaje import sintaxis


class Traduccion(traduccion.Traduccion):
    MARGEN = 2  # como en una novela: que cuadren los capítulos importa más que la cuenta justa

    def por_capitulos(self):
        salida, titulos = [], set()
        capitulos = [uno for uno in self.plan.get("capitulos") or [] if uno.get("secciones")]
        if len(capitulos) < CAPITULOS:
            self.errores.append(
                f"El plan tiene {len(capitulos)} capítulos con secciones, y al menos hacen falta {CAPITULOS}."
            )
        for n, capitulo in enumerate(capitulos, 1):
            titulo = sintaxis.limpio(str(capitulo.get("titulo") or ""))[:120] or f"Capítulo {n}"
            if sintaxis.llano(titulo) in titulos:
                self.errores.append(
                    f"Hay dos capítulos que se titulan «{titulo}»: júntalos o cámbiale el título a uno."
                )
            titulos.add(sintaxis.llano(titulo))
            salida += [(titulo, seccion) for seccion in capitulo["secciones"]]
        return salida
