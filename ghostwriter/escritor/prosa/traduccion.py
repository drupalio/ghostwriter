"""El plan de lo que sale de los datos del autor (una carta, una noticia, un anuncio…), del JSON al lenguaje .ghost."""

from __future__ import annotations

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.manuscrito import prosa
from ghostwriter.textos import los_datos

POCO = 8  # palabras: menos, y no dice qué cuenta


def _linea(texto, tope=800):
    return sintaxis.limpio(str(texto or ""))[:tope]


class Traduccion:
    """El plan en lenguaje .ghost, con lo que está mal en él dicho de forma que el modelo lo pueda corregir. Lo que el
    autor ha contado con un dato dentro (una fecha, un nombre) se declara como tal, y en una carta, todo lo que ha contado:
    contra eso se comprueba el texto."""

    def __init__(self, plan, idea, modelo, pedidas=None):
        """`pedidas`: cuántas partes se pidieron, si se pidió un número."""
        plan = plan if isinstance(plan, dict) else {}
        suyo, self.errores = lectura.leer(idea.ghost), []
        partes = plan.get("partes") or []
        if not partes:
            self.errores.append("El plan no tiene partes.")
        if pedidas and partes and len(partes) != pedidas:
            self.errores.append(f"El plan tiene {len(partes)} partes y tienen que ser {pedidas}.")
        titulo = _linea(plan.get("titulo"), 120) or suyo.titulo
        datos = [dato for dato, _ in suyo.aportado]
        dichas = [_linea(frase) for dicho in (idea.texto, *idea.peticiones) for frase in prosa.frases(dicho)]
        vale = str if los_datos.sale_todo_del_autor(suyo.genero) else los_datos.tiene_algo
        datos += [frase for frase in dict.fromkeys(dichas) if frase not in datos and vale(frase)]
        cabecera = [
            f"# Plan del escritor local ({modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
            f"# idea: {_linea(idea.texto, 1000)}",
            f'historia "{titulo}"',
            *([f'tesis "{suyo.tesis}"'] if suyo.tesis else []),
            *(f'dato "{dato}"' for dato in datos),
        ]
        lineas, titulos = [], set()
        for n, parte in enumerate(partes, 1):
            suya = titulo if len(partes) == 1 else _linea(parte.get("titulo"), 120) or f"Parte {n}"
            if sintaxis.llano(suya) in titulos:
                self.errores.append(f"Hay dos partes que se titulan «{suya}»: cada una tiene que tratar de otra cosa.")
            titulos.add(sintaxis.llano(suya))
            que_cuenta = _linea(parte.get("que_cuenta"))
            if len(que_cuenta.split()) < POCO:
                self.errores.append(f"«{suya}» no dice qué cuenta: ponlo en dos frases, con lo concreto.")
            lineas += ["", f'escena {n} "{suya}"', f"  # qué pasa: {que_cuenta or '?'}"]
        self.ghost = "\n".join([*cabecera, *lineas]) + "\n"
        self._exigir_cifras(f"genero {suyo.genero.clave}\n{self.ghost}", partes)

    def _exigir_cifras(self, ghost, partes):
        """Una cifra del plan que el autor no ha dado se la ha inventado el modelo, y acabaría en el texto."""
        historia = lectura.leer(ghost)
        if los_datos.la_ia_propone(historia.genero):
            return
        for parte in partes:
            for cifra in los_datos.cifras_nuevas(historia, _linea(parte.get("que_cuenta"))):
                self.errores.append(f"El plan dice «{cifra}», y el autor no lo ha dicho: quítalo.")
