"""Con qué se escribe un texto: lo que hereda su clase, de lo general a lo particular, y al final lo que pide el autor.

De cada cosa se sabe quién la puso, si obliga y a quién tapó. No se guarda en ningún sitio: se calcula cada vez, y así no
se queda vieja. Lo que no cabe junto no se arregla en silencio: sale en `choques`, con lo que se puede hacer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.piezas import (
    CRITICAR,
    DIMENSIONES,
    PLANEAR,
    PULIR,
    REESCRIBIR,
    SE_CUENTAN,
    SE_DICEN,
    Entre,
    Regla,
)

AUTOR = "tú"  # quien pide, si no se dice otra cosa
SALIDAS = 3  # clases que se proponen, como mucho, en lugar de la que no puede ser
SIEMPRE = (PLANEAR, PULIR, REESCRIBIR, CRITICAR)  # lo que pide el autor se recuerda también aquí: que nadie se lo quite


@dataclass(frozen=True)
class Puesto:
    """Un valor o una regla, y de dónde ha salido."""

    es: object
    de: str
    obliga: bool = False
    tapa: tuple = ()  # los que había antes, del más viejo al último
    nivel: int = 0  # a cuántos pasos de la raíz está quien lo puso
    limite: object = None  # si una clase lo limita, entre qué: un Entre, o el único que vale
    quien_limita: str = ""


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
        return self._quien_dice("parte").parte

    def se_llama(self, dimension):
        """En una novela no se piden «partes», sino escenas; y las palabras son las de cada una."""
        una, varias = self.parte
        return {"partes": varias.capitalize(), "palabras": f"Palabras por {una}"}.get(dimension, DIMENSIONES[dimension])

    @property
    def masculino(self):
        return self._quien_dice("parte").masculino

    @property
    def es(self):
        """«una fábula»"""
        return self._quien_dice("es").es

    def _quien_dice(self, que):
        return next((clase for clase in reversed(self.linaje) if getattr(clase, que)), self.clase)

    def limites(self, dimension, minimo, maximo):
        """Entre cuánto y cuánto puede ir algo que se cuenta, si en cualquier texto va de `minimo` a `maximo`."""
        puesto = self.valores.get(dimension)
        if puesto and puesto.de == AUTOR:
            return puesto.es, puesto.es
        if not puesto or not puesto.limite:
            return minimo, maximo
        return puesto.limite.minimo, maximo if puesto.limite.maximo is None else puesto.limite.maximo

    def cuantas(self, dimension, elegidas, de_serie):
        """Cuántas palabras, versos o partes: lo que pide el autor; si no, `elegidas` esta vez, o lo que es normal en su
        clase, sin salirse de lo que admite."""
        puesto = self.valores.get(dimension)
        normal = puesto.es if puesto and isinstance(puesto.es, int) else de_serie
        cuantas = elegidas or normal
        minimo, maximo = self.limites(dimension, 1, max(cuantas, normal))
        return max(minimo, min(maximo, cuantas))

    def para(self, *momentos):
        """Las reglas de unos momentos (planear, escribir…), cada una en su Puesto y en el orden en que se le dicen al
        modelo: las obligatorias, las más particulares y al final las de todos los textos. Medido: con lo general delante,
        el crítico deja pasar más fallos."""
        todas = [*self._valores_dichos(), *self.reglas.values()]
        suyas = [puesta for puesta in todas if set(momentos) & set(puesta.es.para)]
        return sorted(suyas, key=lambda puesta: (not puesta.obliga, -puesta.nivel))

    def _valores_dichos(self):
        """El tono, la voz… como reglas."""
        for dimension, para in SE_DICEN.items():
            if puesto := self.valores.get(dimension):
                del_autor = puesto.de == AUTOR
                dice = f"{DIMENSIONES[dimension]}: {puesto.es}." + (" Lo ha pedido el autor." if del_autor else "")
                regla = Regla(dimension, dice, (*para, *SIEMPRE) if del_autor else para)
                yield Puesto(regla, puesto.de, puesto.obliga, puesto.tapa, puesto.nivel)


def configurar(clave, *peticiones, capacidades=(), catalogo=CATALOGO):
    """La Configuracion de una clase. `peticiones`: lo que quiere el autor, {dimensión: valor}; si hay varias (la de todo el
    texto y la de una parte), manda la última. `capacidades`: las que añade el autor a las de su clase."""
    montaje = _Montaje(catalogo, clave)
    for nivel, clase in enumerate(montaje.suya.linaje):
        montaje.heredar(clase, nivel)
    formas = [peticion["forma"] for peticion in peticiones if "forma" in peticion]
    if formas:
        montaje.dar_forma(formas[-1])
    montaje.nivel = len(montaje.suya.linaje) + 1  # lo del autor, por encima de todo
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
        self.nivel = 0
        self.exigido = {}  # dimensión -> (el Puesto que obliga, su clase): lo que venga después tiene que caber en él

    def heredar(self, clase, nivel):
        self.nivel = nivel
        for capacidad in clase.usa:
            self.usar(capacidad, clase.nombre)
        for dimension, valor in clase.fija.items():
            self._poner(dimension, valor, clase.nombre, clase)
        for dimension, valor in clase.valores.items():
            self._poner(dimension, valor, clase.nombre)
        for regla in clase.reglas:
            self._entra(regla, clase.nombre)

    def dar_forma(self, clave):
        """La forma que se pide trae lo de su clase: un soneto, aunque el libro sea de elegías, tiene 14 versos."""
        clase = self.catalogo.clases.get(clave)
        if clase is None or clase.fija.get("forma") != clave:
            return  # una propia del autor
        if "forma" not in self.exigido and clase not in self.suya.linaje:  # si se exige otra, el choque lo ve `pedir`
            self.heredar(clase, len(self.suya.linaje))

    def usar(self, clave, quien):
        self.suya.capacidades.setdefault(clave, quien)
        for regla in self.catalogo.capacidades[clave].reglas:
            self._entra(regla, f"{quien}, al {clave}")

    def pedir(self, dimension, valor):
        if dimension in SE_CUENTAN and (not isinstance(valor, int) or valor < 1):
            raise ValueError(f"{DIMENSIONES[dimension].lower()} tiene que ser un número, y es «{valor}»")
        self._poner(dimension, valor, AUTOR)

    def _poner(self, dimension, valor, quien, exigente=None):
        """`exigente`: la clase, si ese valor es obligatorio en ella."""
        if dimension not in DIMENSIONES:
            raise ValueError(f"«{dimension}» no se puede elegir. Se puede: {', '.join(DIMENSIONES)}")
        antes = self.suya.valores.get(dimension)
        if dimension in self.exigido and not _cabe(valor, self.exigido[dimension][0].es):
            self.suya.choques.append(self._no_cabe(dimension, valor, quien, *self.exigido[dimension]))
            return
        if exigente:
            self.exigido[dimension] = Puesto(valor, quien), exigente
        exige, de_quien = self.exigido.get(dimension, (None, None))
        limita = (exige.es, de_quien.nombre) if exige else ()
        tapa = (*antes.tapa, (antes.es, antes.de)) if antes else ()
        self.suya.valores[dimension] = Puesto(valor, quien, exigente is not None, tapa, self.nivel, *limita)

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
            reglas.setdefault(regla.clave, Puesto(regla, quien, regla.obliga, nivel=self.nivel))
        elif regla.obliga:
            self.suya.choques.append(_se_excluyen(regla, quien, quita))
        else:
            anuladas[regla.clave] = quita.de

    def _no_cabe(self, dimension, valor, quien, exige, exigente):
        """Se puede dejar lo que se exige, o cambiar a otra clase en la que quepa: una hermana que diga algo de esa
        dimensión, o la madre."""
        nombre, madre = self.suya.se_llama(dimension), self.catalogo.clases[exigente.de]
        candidatas = [hermana for hermana in self.catalogo.hijas(madre.clave) if dimension in hermana.fija]
        if not madre.agrupa:
            candidatas.append(madre)
        otras = [
            f"cambiar a «{otra.nombre}»"
            for otra in candidatas
            if otra is not exigente and _cabe(valor, otra.fija.get(dimension, valor))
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
