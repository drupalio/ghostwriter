"""Qué clase de texto es cada historia: una novela, o un ensayo o informe con fuentes.

Todos los géneros siguen el mismo camino (encargo, plan, parte por parte, revisión) y usan el mismo lenguaje. Lo que
cambia de uno a otro está en su Genero: cómo se llaman sus partes y qué órdenes admite. El núcleo no necesita saber de
géneros: solo comprueba lo que se le dice, y donde no hay personajes no hay edades que revisar.

Dentro del programa una parte se llama siempre «escena» y un grupo de partes, «capítulo», sean lo que sean para quien
escribe; `decir` le pone su nombre a lo que se enseña. Cómo planea y redacta la IA cada género está en
`escritor/oficios.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ghostwriter.lenguaje.vocabulario import ARGUMENTOS

DEL_AUTOR = re.compile(r"(«[^»]*»|“[^”]*”|\"[^\"]*\")")  # lo que un mensaje cita: no es nuestro


@dataclass(frozen=True)
class Genero:
    clave: str  # como se escribe en el .ghost: genero novela
    nombre: str
    parte: tuple = ("escena", "escenas")  # en femenino, como «escena»: así valen los artículos de los mensajes
    ordenes: frozenset | None = None  # las que admite; sin decirlo, todas las de contar una historia
    para: str = ""  # en una línea, para quien elige qué va a escribir

    def admite(self, orden):
        return orden not in ARGUMENTOS if self.ordenes is None else orden in self.ordenes

    @property
    def argumenta(self):
        """Si lo que dice se tiene que apoyar en fuentes."""
        return self.admite("cita")

    def decir(self, mensaje):
        """Un mensaje del programa, con el nombre que este género da a sus partes."""
        if self.parte[0] == "escena":
            return mensaje
        trozos = DEL_AUTOR.split(mensaje)
        return "".join(trozo if n % 2 else self._con_su_nombre(trozo) for n, trozo in enumerate(trozos))

    def _con_su_nombre(self, trozo):
        def nombre(m):
            suyo = self.parte[bool(m[2])]
            return suyo.capitalize() if m[1] == "E" else suyo

        return re.sub(r"\b([Ee])scena(s?)\b", nombre, trozo)


ESTRUCTURA = frozenset({"historia", "manuscrito", "capitulo", "escena", "sigue", "pendiente", "debe"})  # las de todos
NOVELA = Genero("novela", "Novela", para="Personajes, escenas y trama. Vigila que nada se contradiga.")
ENSAYO = Genero(
    "ensayo",
    "Ensayo o informe",
    ("sección", "secciones"),
    ESTRUCTURA | ARGUMENTOS,
    "Defiende algo con tus documentos. Vigila que cada cita y cada dato tengan su fuente.",
)
GENEROS = {genero.clave: genero for genero in (NOVELA, ENSAYO)}
