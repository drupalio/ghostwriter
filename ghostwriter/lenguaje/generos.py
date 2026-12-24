"""Qué clase de texto es cada historia: una novela, un ensayo o informe con fuentes, o un poema.

Todos los géneros siguen el mismo camino (encargo, plan, parte por parte, revisión) y usan el mismo lenguaje. Lo que
cambia de uno a otro está en su Genero: cómo se llaman sus partes y qué órdenes admite. Sale de su clase en el catálogo
(`catalogo/arbol.py`): cómo se llama, de cuál desciende y qué sabe hacer. El núcleo no necesita saber de géneros: solo
comprueba lo que se le dice, y donde no hay personajes no hay edades que revisar.

Dentro del programa una parte se llama siempre «escena» y un grupo de partes, «capítulo», sean lo que sean para quien
escribe; `decir` le pone su nombre a lo que se enseña. Cómo planea y redacta la IA cada género está en
`escritor/oficios.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ghostwriter.catalogo.arbol import CITAR, NARRAR, VERSIFICAR
from ghostwriter.catalogo.configuracion import configurar
from ghostwriter.lenguaje.vocabulario import ARGUMENTOS, VERSOS

DEL_AUTOR = re.compile(r"(«[^»]*»|“[^”]*”|\"[^\"]*\")")  # lo que un mensaje cita: no es nuestro
# Los mensajes hablan de «la escena». Si la parte es en masculino, lo que va pegado a ella tiene que concordar: «la
# escena nueva», «el poema nuevo». Lo que va más lejos no se cambia: ese mensaje, mejor escribirlo de otra manera.
AL_MASCULINO = {
    "la": "el",
    "una": "un",
    "ninguna": "ningún",
    "alguna": "algún",
    "primera": "primer",
    **{
        femenino: femenino[:-1] + "o"
        for femenino in (
            "otra", "última", "próxima", "misma", "sola", "nueva", "vieja", "escrita", "abierta", "entera", "cambiada",
            "elegida", "concreta", "declarada",
        )
    },
    "esta": "este",
    "esa": "ese",
    **{
        femenino: femenino[:-2] + "os"
        for femenino in (
            "las", "unas", "algunas", "primeras", "otras", "últimas", "próximas", "mismas", "nuevas", "escritas",
            "enteras", "seguidas", "sueltas", "quitadas", "estas", "esas", "todas", "cuántas", "muchas",
        )
    },
}  # fmt: skip
_VECINA = "|".join(AL_MASCULINO)
NOMBRA_LA_PARTE = re.compile(
    rf"\b(?P<antes>(?:(?:de|a) (?=la ))?(?:(?:{_VECINA}) )*)(?P<parte>escena)(?P<varias>s?)\b(?P<despues>(?: (?:{_VECINA})\b)*)",
    re.I,
)


@dataclass(frozen=True)
class Genero:
    clave: str  # como se escribe en el .ghost: genero novela
    nombre: str
    parte: tuple = ("escena", "escenas")
    ordenes: frozenset | None = None  # las que admite; sin decirlo, todas las de contar una historia
    para: str = ""  # en una línea, para quien elige qué va a escribir
    masculino: bool = False  # si su parte lo es: «el poema»

    def admite(self, orden):
        return orden not in ARGUMENTOS | VERSOS if self.ordenes is None else orden in self.ordenes

    @property
    def cuenta(self):
        """Si cuenta una historia: personajes, lugares, secretos."""
        return self.admite("personaje")

    @property
    def argumenta(self):
        """Si lo que dice se tiene que apoyar en fuentes."""
        return self.admite("cita")

    @property
    def versifica(self):
        """Si está en verso."""
        return self.admite("forma")

    def decir(self, mensaje):
        """Un mensaje del programa, con el nombre que este género da a sus partes."""
        if self.parte[0] == "escena":
            return mensaje
        trozos = DEL_AUTOR.split(mensaje)
        return "".join(
            trozo if n % 2 else NOMBRA_LA_PARTE.sub(self._con_su_nombre, trozo) for n, trozo in enumerate(trozos)
        )

    def _con_su_nombre(self, m):
        suya = self.parte[bool(m["varias"])]
        dicho = m["antes"] + (suya.capitalize() if m["parte"][0] == "E" else suya) + m["despues"]
        if not self.masculino:
            return dicho
        dicho = re.sub(rf"\b(?:{_VECINA})\b", _al_masculino, dicho, flags=re.I)
        return re.sub(r"\b([Dd]e|[Aa]) el\b", r"\1l", dicho)


def _al_masculino(m):
    suyo = AL_MASCULINO[m[0].lower()]
    return suyo.capitalize() if m[0][0].isupper() else suyo


ESTRUCTURA = frozenset({"historia", "manuscrito", "capitulo", "escena", "sigue", "pendiente", "debe"})  # las de todos
DE_CADA_CAPACIDAD = {CITAR: ARGUMENTOS, VERSIFICAR: VERSOS}  # las órdenes que trae cada una


def _del_catalogo(clave):
    suya = configurar(clave)
    ordenes = ESTRUCTURA.union(*(DE_CADA_CAPACIDAD.get(capacidad, ()) for capacidad in suya.capacidades))
    return Genero(
        clave,
        suya.clase.nombre,
        suya.parte,
        None if NARRAR in suya.capacidades else ordenes,
        suya.clase.dice,
        suya.masculino,
    )


NOVELA, ENSAYO, POEMA = map(_del_catalogo, ("novela", "ensayo", "poema"))
GENEROS = {genero.clave: genero for genero in (NOVELA, ENSAYO, POEMA)}  # los que ya se saben escribir
