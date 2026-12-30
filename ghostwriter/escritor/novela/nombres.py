"""Los nombres del plan del modelo, llevados a los que admite el .ghost: «Don Tomás Ruiz» es «Tomás»."""

from __future__ import annotations

import re
import unicodedata

from ghostwriter.lenguaje.vocabulario import RESERVADAS

TITULOS = set("don doña dona señor señora sr sra tío tía doctor doctora fray sor el la los las".split())
PARTICULAS = set("a y de en porque desde como mucho al menos o e".split())
CLASES = {
    "personaje": "los personajes",
    "lugar": "los lugares",
    "secreto": "los secretos",
    "pregunta": "las preguntas",
    "objeto": "los objetos",
}


def identificador(crudo, clase):
    """El nombre que usa el .ghost: una palabra (o varias unidas con «_»), sin títulos ni palabras reservadas."""
    palabras = re.findall(r"\w+", str(crudo or ""))
    if not palabras:
        return ""
    if clase == "personaje":
        sin_titulos = [palabra for palabra in palabras if palabra.casefold() not in TITULOS]
        nombre = (sin_titulos or palabras)[0]
    else:
        nombre = "_".join(palabras)
    if clase in ("personaje", "lugar"):
        nombre = nombre[0].upper() + nombre[1:]
    else:
        nombre = nombre.lower()
    reservado = nombre in RESERVADAS or nombre.casefold() in PARTICULAS or nombre[0].isdigit()
    return f"{nombre}_" if reservado else nombre


def de_pila(nombre):
    """«Julián», de «Don Julián Reyes»; «Mateo», de «Mateo 'El Mudo'». Nada, si solo hay un tratamiento."""
    sin_mote = re.sub(r"[«\"'“‘(].*", "", str(nombre or ""))
    palabras = [palabra for palabra in re.findall(r"\w+", sin_mote) if palabra.casefold() not in TITULOS]
    return palabras[0] if palabras else ""


def plano(texto):
    """Sin mayúsculas ni tildes, para que «Inés» e «ines» sean lo mismo."""
    letras = unicodedata.normalize("NFD", str(texto or "").casefold().strip())
    return "".join(letra for letra in letras if unicodedata.category(letra) != "Mn")


def clave_de(crudo, clase):
    """Para saber si dos nombres del plan son el mismo."""
    return plano(identificador(crudo, clase))


def fichas_de(datos, clave):
    """Las de una lista del plan, sin lo que el modelo haya puesto de otra forma."""
    return [uno for uno in datos.get(clave) or [] if isinstance(uno, dict)]


def escenas_de(plan):
    return [escena for capitulo in fichas_de(plan, "capitulos") for escena in fichas_de(capitulo, "escenas")]


class Nombres:
    """Lo que el plan declara. Los `errores` se dicen de forma que el modelo los pueda corregir."""

    def __init__(self, errores):
        self.errores = errores
        self.tablas = {clase: {} for clase in CLASES}  # clase -> {como lo escribe el modelo: su identificador}

    def registrar(self, clase, crudo):
        """El identificador de algo que se declara, o None si no vale."""
        ident, tabla = identificador(crudo, clase), self.tablas[clase]
        if not ident:
            self.errores.append(f"Hay {CLASES[clase].split()[1]} sin nombre.")
            return None
        if plano(ident) in tabla:
            self.errores.append(f"«{crudo}» está dos veces entre {CLASES[clase]}: cada nombre, una vez.")
            return None
        tabla[plano(ident)] = tabla[plano(crudo)] = ident
        return ident

    def exacto(self, clase, crudo):
        return self.tablas[clase].get(plano(crudo))

    def buscar(self, clase, crudo, donde):
        """El identificador de algo ya declarado. `donde`: en qué parte del plan se nombra, para el error."""
        ident = self.exacto(clase, crudo) or self.exacto(clase, identificador(crudo, clase))
        if not ident:
            hay = ", ".join(sorted(set(self.tablas[clase].values()))) or "ninguno"
            self.errores.append(f"{donde}: «{crudo}» no está entre {CLASES[clase]} declarados ({hay}).")
        return ident
