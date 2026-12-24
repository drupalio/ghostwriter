"""De qué aprende cada cadena, y qué textos cuentan para cada modelo.

Se aprende texto a texto (cada escena de una historia, cada trozo de un libro de referencia): al cambiar una escena solo
se vuelve a contar esa. Un modelo no se guarda: es una selección de textos y de una voz («la narración de Marta en esta
obra») que suma lo contado en ellos.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from ghostwriter.almacen import textos as guardados
from ghostwriter.markov import discurso, fichas, gramatica, hechos, voces
from ghostwriter.markov.cadena import Cadena, pasos
from ghostwriter.nucleo import perspectiva

VERSION = 1  # súbela al cambiar lo que se cuenta: así se vuelve a aprender todo
ORDEN = {"lexica": 4, "sintactica": 5, "semantica": 4, "discursiva": 4, "escenas": 3}
ASOCIA = "asocia"  # no es una cadena: qué va junto con qué
TROZO = 1500  # palabras de cada texto de un libro de referencia
REFERENCIA = "referencia:"


@dataclass(frozen=True)
class Seleccion:
    """Qué textos y qué voz. `donde`: ((etiqueta, valor), …), o vacío para todo lo aprendido."""

    donde: tuple = ()
    voz: str = voces.TODO

    @property
    def nombre(self):
        partes = [f"{etiqueta}:{valor}" for etiqueta, valor in self.donde] or ["todo"]
        return "/".join(partes + ([self.voz] if self.voz != voces.TODO else []))

    def incluye(self, texto):
        return all(texto["etiquetas"].get(etiqueta) == valor for etiqueta, valor in self.donde)

    def suena(self, voz):
        """«dice» son todos los personajes; «dice:Clara», solo Clara."""
        return voz == self.voz or voz.startswith(self.voz + ":")


def seleccion(nombre):
    """«obra:valdemora.ghost/dice:Clara» -> Seleccion. Las etiquetas: obra, corpus, autor, tipo, registro, capitulo."""
    donde, voz = [], voces.TODO
    for parte in filter(None, re.split(r"/(?=\w+(?::|$))", nombre)):
        etiqueta, _, valor = parte.partition(":")
        if etiqueta in (voces.NARRA, voces.DICE):
            voz = parte
        elif valor:
            donde.append((etiqueta, valor))
    return Seleccion(tuple(donde), voz)


class Corpus:
    """Lo aprendido en una carpeta de historias."""

    def __init__(self, almacen):
        self.almacen = almacen
        self._memoria = {}  # (selección, cadena) -> Cadena, de la última versión de los textos
        self._de = None

    # Aprender

    def aprender_historia(self, nombre, historia, prosas, etiquetas=None):
        """Las escenas de una historia: su texto y sus hechos. `prosas`: {escena: texto sin anotaciones}."""
        propios = fichas.propios("\n\n".join(prosas.values()), _nombres(historia))
        comunes = {"obra": nombre, "tipo": "novela", "nombres": _nombres(historia), **(etiquetas or {})}
        suyos = {}
        orden = list(historia.escenas.values())
        for puesto, escena in enumerate(orden):
            prosa, narrador = prosas.get(escena.id, ""), perspectiva.de_escena(historia, escena)
            narrador = narrador and narrador[0]
            lineas = [(verbo, args) for verbo, args, _ in escena.lineas]
            tramo = hechos.tramo(puesto, len(orden))
            suyos[escena.id] = _texto(
                {
                    **comunes,
                    "escena": escena.id,
                    "capitulo": escena.capitulo,
                    "narrador": narrador,
                    "hechos": hechos.de_escena(escena),
                },
                prosa,
                [lineas, tramo, sorted(historia.personajes), sorted(propios)],
                lambda prosa=prosa, narrador=narrador, escena=escena, tramo=tramo: (
                    contar_prosa(prosa, historia.personajes, narrador, propios) + _contar_hechos(escena, tramo)
                ),
            )
        suyos["#escenas"] = self._de_escena_en_escena(comunes, historia, prosas, propios)
        return guardados.poner(self.almacen, nombre, suyos)

    def aprender_texto(self, nombre, texto, etiquetas=None):
        """Un libro de referencia, en trozos."""
        propios, suyos = fichas.propios(texto), {}
        comunes = {"corpus": nombre, "obra": nombre, "tipo": "referencia", **(etiquetas or {})}
        for n, trozo in enumerate(_en_trozos(texto), 1):
            suyos[str(n)] = _texto(
                comunes, trozo, [sorted(propios)], lambda trozo=trozo: contar_prosa(trozo, (), None, propios)
            )
        return guardados.poner(self.almacen, REFERENCIA + nombre, suyos)

    def olvidar(self, corpus):
        return guardados.olvidar(self.almacen, corpus)

    def _de_escena_en_escena(self, comunes, historia, prosas, propios):
        """La cadena que va de una escena a la siguiente: necesita el libro entero."""

        def estados():
            salida, capitulo = [], None
            for escena in historia.escenas.values():
                if salida and escena.capitulo != capitulo:
                    salida.append("capítulo")
                capitulo = escena.capitulo
                como = discurso.de_escena(discurso.de_texto(fichas.de_texto(prosas.get(escena.id, ""), propios)))
                salida += [como] if como else []
            return salida

        firma = [[escena.id, escena.capitulo, prosas.get(escena.id, "")] for escena in historia.escenas.values()]
        return _texto(comunes, "", firma, lambda: _de_secuencia(voces.TODO, "escenas", estados()))

    # Lo aprendido

    def textos(self, cual=None):
        """Los textos de una selección (o todos), sin su contenido."""
        todos = guardados.lista(self.almacen)
        version = guardados.huella([[texto["id"], texto["huella"]] for texto in todos])
        if version != self._de:
            self._memoria, self._de = {}, version
        return [texto for texto in todos if cual is None or cual.incluye(texto)]

    def cadena(self, selecciones, nivel):
        """La cadena de un nivel. Con varias selecciones, de la más general a la más concreta: cada una se apoya en la
        de antes."""
        base = None
        for cual in selecciones:
            textos = self.textos(cual)
            clave = (cual, nivel, base and base.nombre)
            if clave not in self._memoria:
                cadena = Cadena(ORDEN[nivel], cual.nombre, base)
                for voz, contextos in guardados.cuentas(self.almacen, [t["id"] for t in textos], nivel).items():
                    if cual.suena(voz):
                        for contexto, siguen in contextos.items():
                            for estado, veces in siguen.items():
                                cadena.contar(contexto, estado, veces)
                self._memoria[clave] = cadena
            if self._memoria[clave].vistos:
                base = self._memoria[clave]
        return base or Cadena(ORDEN[nivel], "nada")

    def asociaciones(self, cual):
        """{entidad: Counter(verbo o entidad)}"""
        clave = (cual, ASOCIA)
        textos = self.textos(cual)
        if clave not in self._memoria:
            suyas = defaultdict(Counter)
            for contextos in guardados.cuentas(self.almacen, [t["id"] for t in textos], ASOCIA).values():
                for (entidad,), otras in contextos.items():
                    suyas[entidad].update(otras)
            self._memoria[clave] = suyas
        return self._memoria[clave]

    def propios(self):
        """Los nombres propios que salen en todo lo leído."""
        if "propios" not in self._memoria:
            textos = [texto for texto in self.textos() if texto["palabras"]]
            contenido = guardados.contenidos(self.almacen, [texto["id"] for texto in textos])
            dados = {nombre for texto in textos for nombre in texto["etiquetas"].get("nombres", ())}
            self._memoria["propios"] = fichas.propios("\n\n".join(contenido.values()), dados)
        return self._memoria["propios"]

    def fichas(self, cual):
        """[(texto, [párrafo: [frase: fichas]])] de una selección, con la voz que toque."""
        clave = (cual, "fichas")
        textos = [texto for texto in self.textos(cual) if texto["palabras"]]
        if clave not in self._memoria:
            contenido = guardados.contenidos(self.almacen, [texto["id"] for texto in textos])
            propios = self.propios()
            self._memoria[clave] = [(texto, self._de_voz(contenido[texto["id"]], cual, propios)) for texto in textos]
        return self._memoria[clave]

    def _de_voz(self, contenido, cual, propios):
        if cual.voz == voces.TODO:
            return fichas.de_texto(contenido, propios)
        personajes = [cual.voz.partition(":")[2]] if ":" in cual.voz else ()
        narra = cual.voz.startswith(voces.NARRA)
        trozos = [
            trozo
            for parrafo in fichas.parrafos(contenido)
            for voz, trozo in voces.de_parrafo(parrafo, personajes)
            if (voz.startswith(voces.NARRA) if narra else cual.suena(voz))
        ]
        return fichas.de_texto("\n\n".join(trozos), propios)


# Contar


def contar_prosa(prosa, personajes=(), narrador=None, propios=frozenset()):
    """Counter{(voz, cadena, contexto, estado)} de la prosa de un texto."""
    suyas = Counter()
    for parrafo in fichas.parrafos(prosa):
        for frase in fichas.de_texto(parrafo, propios)[0]:
            _contar_frase(suyas, voces.TODO, frase)
        for voz, trozo in voces.de_parrafo(parrafo, personajes, narrador):
            for frase in next(iter(fichas.de_texto(trozo, propios)), []):
                _contar_frase(suyas, voz, frase)
    suyas += _de_secuencia(voces.TODO, "discursiva", discurso.de_texto(fichas.de_texto(prosa, propios)))
    return suyas


def _contar_frase(suyas, voz, frase):
    suyas.update(_de_secuencia(voz, "lexica", frase))
    suyas.update(_de_secuencia(voz, "sintactica", gramatica.etiquetar(frase)))


def _contar_hechos(escena, tramo):
    suyas = _de_secuencia(voces.TODO, "semantica", [tramo, *hechos.de_escena(escena)])
    for (entidad, otra), veces in hechos.asociaciones(escena).items():
        suyas[voces.TODO, ASOCIA, (entidad,), otra] += veces
    return suyas


def _de_secuencia(voz, nivel, estados):
    if not estados:
        return Counter()
    return Counter((voz, nivel, contexto, estado) for contexto, estado in pasos(estados, ORDEN[nivel]))


def _texto(etiquetas, contenido, firma, contar):
    palabras = [ficha for parrafo in fichas.de_texto(contenido) for frase in parrafo for ficha in frase]
    etiquetas = {campo: valor for campo, valor in etiquetas.items() if valor}
    if palabras:
        etiquetas.setdefault("registro", gramatica.registro(palabras))
    huella = guardados.huella(VERSION, etiquetas, contenido, firma)
    return huella, etiquetas, contenido, sum(ficha[0].isalpha() for ficha in palabras), contar


def _en_trozos(texto):
    """Trozos de unas TROZO palabras, sin partir párrafos."""
    trozo, palabras = [], 0
    for parrafo in fichas.parrafos(texto):
        trozo.append(parrafo)
        palabras += len(parrafo.split())
        if palabras >= TROZO:
            yield "\n\n".join(trozo)
            trozo, palabras = [], 0
    if trozo:
        yield "\n\n".join(trozo)


def _nombres(historia):
    return [*historia.personajes, *historia.lugares, *historia.objetos, *historia.instituciones]
