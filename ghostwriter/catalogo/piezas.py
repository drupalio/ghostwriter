"""De qué está hecho el catálogo: clases de texto, capacidades y reglas.

- Una Clase hereda de su madre, y solo de ella: un soneto es un poema, y un poema es literario.
- Una Capacidad es algo que se sabe hacer (narrar, citar) y sirve a muchas clases. No está en el árbol: ellas la usan.
- Una Regla es una instrucción suelta. Si es obligatoria, ni una clase más particular ni el autor la pueden quitar.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Lo que se puede decidir de un texto, además de su clase. Su nombre en español es para enseñarlo.
DIMENSIONES = {
    "proposito": "Propósito",
    "estilo": "Estilo",
    "tono": "Tono",
    "voz": "Voz",
    "registro": "Registro",
    "forma": "Forma",
    "partes": "Partes",
    "versos": "Versos",
    "palabras": "Palabras",
}
SE_CUENTAN = frozenset({"partes", "versos", "palabras"})  # las que son un número; versos y palabras, los de cada parte
# Para qué momento es una regla: planear, escribir una parte, cómo va cada una de sus frases o versos, arreglar unas
# frases, volver a escribir la parte y criticarla
PLANEAR, ESCRIBIR, FRASEAR = "planear", "escribir", "frasear"
PULIR, REESCRIBIR, CRITICAR = "pulir", "reescribir", "criticar"
CORTAR = "cortar"  # el verso libre: dónde acaba cada verso
# Lo que se sabe hacer. Cada una es una Capacidad de `arbol.py`
NARRAR, DIALOGAR, CITAR, ARGUMENTAR, VERSIFICAR = "narrar", "dialogar", "citar", "argumentar", "versificar"
INFORMAR, HABLAR = "informar", "hablar"
FECHAR, FIRMAR, ACTUAR = "fechar", "firmar", "actuar"
# Lo que se decide con palabras se le dice al modelo. La forma y lo que se cuenta, no: de eso se ocupa el programa
SE_DICEN = {
    "proposito": (PLANEAR, ESCRIBIR),
    "estilo": (FRASEAR,),
    "tono": (FRASEAR,),
    "voz": (FRASEAR,),
    "registro": (FRASEAR,),
}


@dataclass(frozen=True)
class Entre:
    """Una cantidad con sus límites: un microrrelato, entre 10 y 300 palabras; una décima, 10 versos, 20, 30…"""

    minimo: int
    maximo: int | None = None  # sin él, no hay tope
    cada: int = 1  # de cuántos en cuántos

    def __str__(self):
        if self.maximo is None:
            return f"{self.minimo} o más" + (f", de {self.cada} en {self.cada}" if self.cada > 1 else "")
        return str(self.minimo) if self.minimo == self.maximo else f"de {self.minimo} a {self.maximo}"

    def cabe(self, cuanto):
        """Si le vale una cantidad, u otros límites más estrechos."""
        otro = cuanto if isinstance(cuanto, Entre) else Entre(cuanto, cuanto, self.cada)
        dentro = self.maximo is None or otro.maximo is not None and otro.maximo <= self.maximo
        al_paso = otro.cada % self.cada == 0 and (otro.minimo - self.minimo) % self.cada == 0
        return otro.minimo >= self.minimo and dentro and al_paso


@dataclass(frozen=True)
class Regla:
    clave: str
    dice: str  # la instrucción, tal como la lee el modelo
    para: tuple = (ESCRIBIR,)
    obliga: bool = False
    anula: tuple = ()  # las claves de otras más generales que con esta no valen
    falta: tuple = ()  # para el crítico: (cómo se llama saltársela, en qué se nota)
    molde: str = ""  # cómo tiene que quedar, para decírselo al modelo lo último: entre las demás reglas se pierde
    se_ve: str = ""  # si el programa puede mirar si se cumple, en qué: una de las de textos/lo_pedido.py


@dataclass(frozen=True)
class Capacidad:
    clave: str
    reglas: tuple = ()


@dataclass(frozen=True)
class Clase:
    clave: str
    nombre: str
    de: str | None = None  # la clave de su madre; solo la raíz no tiene
    dice: str = ""  # en una línea, para quien la elige
    usa: tuple = ()  # las claves de sus capacidades
    valores: dict = field(default_factory=dict)  # dimensión -> lo que lleva de serie; el autor lo puede cambiar
    fija: dict = field(default_factory=dict)  # dimensión -> lo que lleva siempre
    reglas: tuple = ()
    parte: tuple = ()  # cómo se llama una de sus partes, y varias; sin decirlo, como en su madre
    masculino: bool = False  # si esa parte lo es: «el poema»
    es: str = ""  # qué es un texto suyo: «una novela de terror»; sin decirlo, lo que en su madre
    se_dice: tuple = ()  # otras maneras de pedirlo: «un tuit», «una canción de cuna»
    con_titulo: bool = True  # si el lector ve su título: una carta lo tiene solo para el autor
    agrupa: bool = False  # si solo reúne a otras: de esa clase no se escribe nada


class Catalogo:
    def __init__(self, clases, capacidades):
        self.clases, self.capacidades = _por_clave(clases), _por_clave(capacidades)

    def con(self, *clases):
        """Otro catálogo igual, con esas clases de más."""
        return Catalogo([*self.clases.values(), *clases], self.capacidades.values())

    def linaje(self, clave):
        """De la raíz a ella: [texto, literario, poema, soneto]."""
        linaje = []
        while clave is not None:
            clase = self.clases[clave]
            if clase in linaje:
                raise ValueError(f"«{clave}» desciende de sí misma")
            linaje.append(clase)
            clave = clase.de
        return linaje[::-1]

    def hijas(self, clave):
        """Las que descienden directamente de una clase; con None, la raíz."""
        return [clase for clase in self.clases.values() if clase.de == clave]


def _por_clave(piezas):
    tabla = {}
    for pieza in piezas:
        if pieza.clave in tabla:
            raise ValueError(f"«{pieza.clave}» está dos veces en el catálogo")
        tabla[pieza.clave] = pieza
    return tabla
