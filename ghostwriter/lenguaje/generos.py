"""Qué clase de texto es cada historia: una novela, una fábula, un ensayo con fuentes, un soneto.

Todos los géneros siguen el mismo camino (encargo, plan, parte por parte, revisión) y usan el mismo lenguaje. Lo que
cambia de uno a otro está en su Genero: cómo se llaman sus partes, qué órdenes admite y qué ha pedido el autor. Sale de su
clase en el catálogo (`catalogo/`): cómo se llama, de cuál desciende y qué sabe hacer. El núcleo no necesita saber de géneros: solo
comprueba lo que se le dice, y donde no hay personajes no hay edades que revisar.

Dentro del programa una parte se llama siempre «escena» y un grupo de partes, «capítulo», sean lo que sean para quien
escribe; `decir` le pone su nombre a lo que se enseña. Cómo planea y redacta la IA cada género está en
`escritor/oficios.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.configuracion import configurar
from ghostwriter.catalogo.piezas import (
    ACTUAR,
    ARGUMENTAR,
    CITAR,
    FECHAR,
    FIRMAR,
    HABLAR,
    INFORMAR,
    NARRAR,
    VERSIFICAR,
)
from ghostwriter.lenguaje.vocabulario import APORTADO, ARGUMENTOS, ESCENARIO, FIRMANTES, FUENTES, VERSOS, VIDA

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
    pide: tuple = ()  # lo que quiere el autor, ((dimensión, valor), …): una tanda para todo el texto y otra para la parte

    def configuracion(self):
        """Con qué se escribe: lo que hereda su clase y lo que ha pedido el autor."""
        return configurar(self.clave, *map(dict, self.pide))

    @property
    def de_una_pieza(self):
        """Si su clase no se parte nunca: una carta, una fábula."""
        partes = self.configuracion().valores.get("partes")
        return bool(partes and partes.limite and partes.limite.maximo == 1)

    @property
    def con_titulo(self):
        """Si el lector ve el título: el de una carta es solo para el autor."""
        return all(clase.con_titulo for clase in CATALOGO.linaje(self.clave))

    @property
    def linaje(self):
        """Las claves de sus clases, de la suya a la más general."""
        return [clase.clave for clase in reversed(CATALOGO.linaje(self.clave))]

    @property
    def pedido(self):
        """Lo que pide el autor para todo el texto: {dimensión: valor}."""
        return dict(self.pide[0]) if self.pide else {}

    def con(self, dimension, valor):
        """El mismo, con algo más pedido para todo el texto."""
        return replace(self, pide=(tuple({**self.pedido, dimension: valor}.items()),))

    def en(self, escena):
        """El de una sola parte: con lo que se pide en ella."""
        return replace(self, pide=(tuple(self.pedido.items()), tuple(escena.pide.items()))) if escena.pide else self

    def admite(self, orden):
        if self.ordenes is not None:
            return orden in self.ordenes
        return orden not in DE_OTROS or orden in ESCENARIO and self.se_representa

    @property
    def cuenta(self):
        """Si cuenta una historia: personajes, lugares, secretos."""
        return self.admite("personaje")

    @property
    def argumenta(self):
        """Si lo que dice se tiene que apoyar en fuentes."""
        return self.admite("cita")

    @property
    def defiende(self):
        """Si tiene una tesis que defender. Un informe se apoya en fuentes y no la tiene."""
        return self.admite("tesis")

    @property
    def informa(self):
        """Si lo que dice sale de los datos que da el autor, sin documentos ni personajes: una carta, un manual."""
        return not self.cuenta and self.admite("dato")

    @property
    def cuenta_una_vida(self):
        """Si es la vida de alguien de verdad: sus fechas y sus edades tienen que cuadrar."""
        return self.admite("vida")

    @property
    def se_firma(self):
        """Si es un acuerdo entre varios."""
        return self.admite("firmante")

    @property
    def se_representa(self):
        """Si es un guion: lo que se ve y quién dice qué."""
        return ACTUAR in self.configuracion().capacidades

    @property
    def empieza(self):
        """Con qué se empieza a escribir: es por lo que se pregunta al crear el texto."""
        return next(con for con, lo_es in self._empieza_con() if lo_es)

    def _empieza_con(self):
        return ("forma", self.versifica), ("documentos", self.argumenta), ("datos", self.informa), ("historia", True)

    @property
    def se_oye(self):
        """Si se escribe para decirlo en voz alta: importa lo que dura."""
        return HABLAR in self.configuracion().capacidades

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


DE_OTROS = ARGUMENTOS | VERSOS | VIDA | FIRMANTES | ESCENARIO  # las que no son de contar una historia
ESTRUCTURA = frozenset(
    {"historia", "manuscrito", "capitulo", "escena", "sigue", "pendiente", "debe", "pide"}
)  # de todos
DE_CADA_CAPACIDAD = {  # las órdenes que trae cada una
    CITAR: FUENTES,
    ARGUMENTAR: ARGUMENTOS - FUENTES,
    INFORMAR: APORTADO,
    FECHAR: VIDA,
    FIRMAR: FIRMANTES,
    VERSIFICAR: VERSOS,
}


def del_catalogo(clave):
    """El Genero de una clase de texto."""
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


# Todos los que se pueden escribir: las clases que solo reúnen a otras no son un texto
GENEROS = {clave: del_catalogo(clave) for clave, clase in CATALOGO.clases.items() if not clase.agrupa}
NOVELA, ENSAYO, POEMA = (GENEROS[clave] for clave in ("novela", "ensayo", "poema"))


def para_elegir():
    """[{clave, nombre, para, tipos, empieza…}]: los géneros, cada uno con sus subgéneros. Las formas de un poema no salen:
    se eligen aparte, y así una elegía puede ser un soneto."""
    return [
        {
            **_ficha(clase),
            "tipos": [_ficha(hija) for hija in CATALOGO.hijas(clase.clave) if "forma" not in hija.fija],
            "empieza": GENEROS[clase.clave].empieza,
            "de_una_pieza": GENEROS[clase.clave].de_una_pieza,
        }
        for clase in CATALOGO.clases.values()
        if not clase.agrupa and CATALOGO.clases[clase.de].agrupa
    ]


def _ficha(clase):
    return {"clave": clase.clave, "nombre": clase.nombre, "para": clase.dice}
