"""Con qué se escribe un texto: lo que hereda su clase, de lo general a lo particular, y al final lo que pide el autor.

De cada cosa se sabe quién la puso, si obliga y a quién tapó. No se guarda en ningún sitio: se calcula cada vez, y así no
se queda vieja. Lo que no cabe junto no se arregla en silencio: sale en `choques`, con lo que se puede hacer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.piezas import DIMENSIONES, SE_CUENTAN, Entre

AUTOR = "tú"  # quien pide, si no se dice otra cosa
SALIDAS = 3  # clases que se proponen, como mucho, en lugar de la que no puede ser


@dataclass(frozen=True)
class Puesto:
    """Un valor o una regla, y de dónde ha salido."""

    es: object
    de: str
    obliga: bool = False
    tapa: tuple = ()  # los que había antes, del más viejo al último


@dataclass(frozen=True)
class Choque:
    motivo: str
    entre: tuple  # quiénes: (el que llega, el que ya estaba)
    salidas: tuple = ()


@dataclass
class Configuracion:
    linaje: list  # sus clases, de la raíz a la suya
    capacidades: dict = field(default_factory=dict)  # clave -> quién la trae
    valores: dict = field(default_factory=dict)  # dimensión -> Puesto
    reglas: dict = field(default_factory=dict)  # clave -> Puesto de una Regla
    anuladas: dict = field(default_factory=dict)  # clave -> quién la quitó
    choques: list = field(default_factory=list)

    @property
    def clase(self):
        return self.linaje[-1]

    @property
    def parte(self):
        """Cómo se llama una de sus partes, y varias."""
        return self._quien_la_nombra().parte

    @property
    def masculino(self):
        return self._quien_la_nombra().masculino

    def _quien_la_nombra(self):
        return next(clase for clase in reversed(self.linaje) if clase.parte)

    def para(self, momento):
        """Las reglas de un momento (planear, escribir, criticar): las obligatorias primero; luego, de lo general a lo
        particular."""
        suyas = [puesta for puesta in self.reglas.values() if momento in puesta.es.para]
        return [puesta.es for puesta in sorted(suyas, key=lambda puesta: not puesta.obliga)]


def configurar(clave, *peticiones, capacidades=(), catalogo=CATALOGO):
    """La Configuracion de una clase. `peticiones`: lo que quiere el autor, {dimensión: valor}; si hay varias (la de todo el
    texto y la de una parte), manda la última. `capacidades`: las que añade él a las de su clase."""
    montaje = _Montaje(catalogo, clave)
    for clase in montaje.suya.linaje:
        montaje.heredar(clase)
    for capacidad in capacidades:
        montaje.usar(capacidad, AUTOR)
    for peticion in peticiones:
        for dimension, valor in peticion.items():
            montaje.pedir(dimension, valor)
    return montaje.suya


class _Montaje:
    def __init__(self, catalogo, clave):
        self.catalogo = catalogo
        self.suya = Configuracion(catalogo.linaje(clave))
        self.exigido = {}  # dimensión -> el Puesto que obliga: lo que venga después tiene que caber en él

    def heredar(self, clase):
        for capacidad in clase.usa:
            self.usar(capacidad, clase.nombre)
        for dimension, valor in clase.valores.items():
            self._poner(dimension, valor, clase.nombre)
        for dimension, valor in clase.fija.items():
            self._poner(dimension, valor, clase.nombre, obliga=True)
        for regla in clase.reglas:
            self._entra(regla, clase.nombre)

    def usar(self, clave, quien):
        self.suya.capacidades.setdefault(clave, quien)
        for regla in self.catalogo.capacidades[clave].reglas:
            self._entra(regla, quien)

    def pedir(self, dimension, valor):
        if dimension in SE_CUENTAN and (not isinstance(valor, int) or valor < 1):
            raise ValueError(f"{DIMENSIONES[dimension].lower()} tiene que ser un número, y es «{valor}»")
        self._poner(dimension, valor, AUTOR)

    def _poner(self, dimension, valor, quien, obliga=False):
        if dimension not in DIMENSIONES:
            raise ValueError(f"«{dimension}» no se puede elegir. Se puede: {', '.join(DIMENSIONES)}")
        exige, antes = self.exigido.get(dimension), self.suya.valores.get(dimension)
        if exige and not _cabe(valor, exige.es):
            self.suya.choques.append(self._no_cabe(dimension, valor, quien, exige))
            return
        tapa = (*antes.tapa, (antes.es, antes.de)) if antes else ()
        self.suya.valores[dimension] = Puesto(valor, quien, obliga, tapa)
        if obliga:
            self.exigido[dimension] = self.suya.valores[dimension]

    def _entra(self, regla, quien):
        """Una regla más. La que anula otra la quita, venga antes o después; si aquella obligaba, chocan."""
        reglas, anuladas = self.suya.reglas, self.suya.anuladas
        if regla.clave in reglas and reglas[regla.clave].es != regla:
            raise ValueError(f"hay dos reglas distintas que se llaman «{regla.clave}»")
        firmes = [reglas[otra] for otra in regla.anula if otra in reglas and reglas[otra].obliga]
        if firmes:
            self.suya.choques.extend(_se_excluyen(regla, quien, firme) for firme in firmes)
            return
        for otra in regla.anula:
            if reglas.pop(otra, None):
                anuladas[otra] = quien
        quita = next((puesta for puesta in reglas.values() if regla.clave in puesta.es.anula), None)
        if quita is None:
            reglas.setdefault(regla.clave, Puesto(regla, quien, regla.obliga))
        elif regla.obliga:
            self.suya.choques.append(_se_excluyen(regla, quien, quita))
        else:
            anuladas[regla.clave] = quita.de

    def _no_cabe(self, dimension, valor, quien, exige):
        nombre = DIMENSIONES[dimension]
        otras = [
            f"cambiar a «{hermana.nombre}»"
            for hermana in self.catalogo.hijas(self.suya.clase.de)
            if hermana is not self.suya.clase and _cabe(valor, hermana.fija.get(dimension, valor))
        ]
        return Choque(
            f"{nombre}: {'pides' if quien == AUTOR else f'«{quien}» pone'} {_dicho(valor)}, y «{exige.de}» exige "
            f"{_dicho(exige.es)}",
            (quien, exige.de),
            (f"dejar {_dicho(exige.es)}", *otras[:SALIDAS]),
        )


def _se_excluyen(regla, quien, puesta):
    return Choque(f"«{regla.dice}» ({quien}) no puede ir con «{puesta.es.dice}» ({puesta.de})", (quien, puesta.de))


def _cabe(valor, exige):
    if isinstance(exige, Entre):
        return isinstance(valor, (int, Entre)) and exige.cabe(valor)
    return valor == exige


def _dicho(valor):
    return f"«{valor}»" if isinstance(valor, str) else str(valor)
