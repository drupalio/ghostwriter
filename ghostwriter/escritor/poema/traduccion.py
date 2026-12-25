"""El plan de un libro de poemas (un JSON), llevado al lenguaje .ghost."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import lectura, sintaxis, versos
from ghostwriter.lenguaje.modelo import ErrorGhost

POCO = 8  # palabras: menos, y no dice de qué va
DE_LA_FORMA = re.compile(  # sin nombrar ninguna: «que rime», «elige tú la forma». «De otra forma no iría» no habla de ella
    r"\b(?:rima|rimen?\b|metric|silaba|estrofa|(?:elig|elij|escog|escoj|cambi|pon|dec[ií]d)\w*(?: tu)? (?:la|otra|una) forma\b(?! de)"
    r"|la forma que (?:quieras|mejor))"
)


def asentar(plan, idea, desde=None):
    """El plan que da el modelo, con lo que decide el autor y no él: cómo se llama su poema y qué forma lleva. La forma
    solo la elige el modelo si el autor ha hablado de ella."""
    poemas = plan.get("poemas") or []
    if idea.titulo and len(poemas) == 1:
        poemas[0]["titulo"] = idea.titulo
    if desde and _habla_de_la_forma(idea.peticiones[-1:]):
        return plan
    if desde:
        ya = [poema.get("forma") for poema in desde.get("poemas") or []]
    else:
        ya = [escena.forma.clave if escena.forma else None for escena in _lo_suyo(idea).escenas.values()]
    habla, del_libro = _habla_de_la_forma([idea.texto, *idea.peticiones]), _la_del_libro(_lo_suyo(idea))
    for poema, elegida in zip(poemas, [*ya, *[None] * len(poemas)]):
        poema["forma"] = elegida or del_libro or (poema.get("forma") if habla else versos.LIBRE)
    return plan


def _la_del_libro(historia):
    """La clave de la que llevan todos los poemas: la pide el autor, o es la de su género (un libro de sonetos)."""
    puesto = historia.genero.configuracion().valores.get("forma")
    return puesto and puesto.es


def _habla_de_la_forma(dichos):
    dicho = "\n".join(dichos)
    return bool(versos.nombrada(dicho) or DE_LA_FORMA.search(sintaxis.llano(dicho)))


def _lo_suyo(idea):
    return lectura.leer(idea.ghost or 'genero poema\nhistoria "?"')


def _linea(texto, tope=600):
    return sintaxis.limpio(str(texto or ""))[:tope]


class Traduccion:
    """El plan en lenguaje .ghost, con lo que está mal en él dicho de forma que el modelo lo pueda corregir."""

    def __init__(self, plan, idea, modelo, pedidas=None):
        """`pedidas`: cuántos poemas se pidieron, si se pidió un número."""
        plan = plan if isinstance(plan, dict) else {}
        self.suyo, self.errores = _lo_suyo(idea), []
        self.del_libro = _la_del_libro(self.suyo)
        decir = self.decir = self.suyo.genero.decir
        poemas = plan.get("poemas") or []
        if not poemas:
            self.errores.append(decir("El plan no tiene escenas."))
        if pedidas and poemas and len(poemas) != pedidas:
            self.errores.append(decir(f"El plan tiene {len(poemas)} escenas y tienen que ser {pedidas}."))
        titulo = _linea(plan.get("titulo"), 120) or self.suyo.titulo
        propias = [linea.strip() for linea in idea.ghost.splitlines() if linea.startswith("forma ")]  # las que inventó
        lineas = [
            f"# Plan del escritor local ({modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
            f"# idea: {_linea(idea.texto, 1000)}",
            f'historia "{titulo}"',
            *propias,
        ]
        titulos = set()
        for n, poema in enumerate(poemas, 1):
            suyo = _linea(poema.get("titulo"), 120) or decir(f"Escena {n}")
            if sintaxis.llano(suyo) in titulos:
                self.errores.append(decir(f"Hay más de una escena que se titula «{suyo}»: cámbiale el título."))
            titulos.add(sintaxis.llano(suyo))
            lineas += ["", f'escena {n} "{suyo}"', *self._forma(suyo, poema.get("forma"))]
            de_que_va = _linea(poema.get("de_que_va"))
            if len(de_que_va.split()) < POCO:
                self.errores.append(decir(f"La escena «{suyo}» no dice de qué va: cuéntalo en dos o tres frases."))
            lineas += [f"  # qué pasa: {de_que_va or '?'}", *self.lo_demas(poema, suyo)]
        self.ghost = "\n".join(lineas) + "\n"

    def lo_demas(self, _poema, _titulo):
        """Otras líneas suyas, si las lleva: una canción, lo que dice su estribillo."""
        return []

    def _forma(self, titulo, nombre):
        """La línea con su forma; ninguna si es la del libro, o si no hay ninguna y va en verso libre."""
        try:
            forma = versos.buscar(self.suyo, str(nombre or versos.LIBRE))
        except ErrorGhost as e:
            self.errores.append(self.decir(f"La forma de la escena «{titulo}» no existe: {e}."))
            return []
        clave = forma.clave if forma else versos.LIBRE
        return [] if clave == (self.del_libro or versos.LIBRE) else [f"  forma {sintaxis.entrecomillar(clave)}"]
