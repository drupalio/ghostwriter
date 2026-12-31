"""El que intenta echar abajo lo que defiende un ensayo, con sus mismos documentos en la mano.

No bloquea nada ni cambia nada: da objeciones, y el autor decide cuáles contesta. Para que no moleste por molestar, cada una
tiene que ir contra una afirmación concreta, no puede traer datos que no estén en los documentos y otra pregunta, con la
afirmación y sus pruebas delante, tiene que darle la razón.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from ghostwriter.escritor.adversario import textos
from ghostwriter.fuentes import cifras
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.argumentos import TESIS
from ghostwriter.manuscrito import anotaciones, prosa

HACE_DANO = 0.5  # por debajo, la segunda pregunta cree que la afirmación aguanta
CITA_BIEN = 0.5  # por debajo, les hace decir a los documentos lo que no dicen
YA_CONTESTADA = 0.6  # por encima, cree que el texto ya le responde
MISMA = 0.55  # palabras en común: a partir de aquí, dos objeciones dicen lo mismo
MISMA_PRUEBA = 0.15  # y si se apoyan en la misma prueba, con menos basta
DE_UNA_VEZ = 1200  # palabras del texto que lee de una vez: junto, ve si una parte contradice a otra, y tarda menos
LARGO = (6, 90)  # palabras: menos no dice nada, más ya no es una objeción
MUY_CORTA = 6  # palabras: una frase más corta no afirma gran cosa
INTENTOS = 3  # de dar una réplica: al juntar dos pruebas, a veces lee mal una, o acaba defendiendo al autor
DEL_OTRO_LADO = 0.1  # casi ninguna de las que se cambian de bando pasa de 0.05
PRUEBA_NUMERADA = re.compile(r"(\b(?:documento|prueba|nota))?\s*\[\d+(?:, ?\d+)*\]")  # el número solo lo ve él
QUIEN_LO_DICE = re.compile(r"^Quien prefiere .*?dirá que,? ")
COMO_MUCHO = 6  # objeciones que se enseñan: con más, nadie las lee


@dataclass(frozen=True)
class Afirmacion:
    """Algo que el texto da por bueno y se puede atacar."""

    contra: str  # TESIS, o el nombre de una idea
    texto: str
    escena: str | None = None
    pruebas: tuple = ()  # los puestos de sus notas en la lista
    cita: str | None = None  # la frase, tal como está en el texto


@dataclass(frozen=True)
class Objecion:
    contra: Afirmacion
    texto: str
    por_donde: str  # una de textos.POR_DONDE
    pruebas: tuple = ()  # los puestos de las notas que le dan la razón
    peso: float = field(default=0.0, compare=False)  # cuánto daño hace, de 0 a 1


class Adversario:
    def __init__(self, modelo, notas, decir=lambda dicho: None):
        """`notas`: [{fuente, texto}], lo que dicen los documentos. Es lo único que puede usar."""
        self.modelo, self.notas, self.decir = modelo, notas, decir

    def contra_un_plan(self, historia, semilla=1):
        """[Objecion] contra la tesis y las ideas, antes de escribir nada."""
        afirmaciones = self._del_plan(historia)
        lineas = ["AFIRMACIONES"]
        for n, una in enumerate(afirmaciones, 1):
            apoyo = f" (se apoya en {_marcas(una.pruebas)})" if una.pruebas else ""
            lineas.append(f"{n}. {'[lo que defiende el texto] ' if una.contra == TESIS else ''}{una.texto}{apoyo}")
        dichas = self._atacar(textos.ATACA_UN_PLAN, lineas, afirmaciones, semilla)
        return self._las_que_pesan([*self._la_replica(historia, semilla), *dichas])

    def contra_un_texto(self, historia, escritas, semilla=1):
        """[Objecion] contra lo que ya está escrito: cada una, contra una frase suya. `escritas`: {escena: su texto}."""
        dichas, trozos = self._la_replica(historia, semilla), _de_una_vez(escritas)
        for n, trozo in enumerate(trozos, 1):
            self.decir("El tribunal lee el texto" + (f": parte {n} de {len(trozos)}…" if len(trozos) > 1 else "…"))
            defiende = historia.tesis or historia.titulo
            afirmaciones, lineas = [Afirmacion(TESIS, defiende)], [f"1. [lo que defiende el texto] {defiende}"]
            for escena in trozo:
                lineas += ["", f"SECCIÓN «{historia.escenas[escena].titulo}»"]
                for una in self._de_una_parte(historia, escena, escritas[escena]):
                    afirmaciones.append(una)
                    lineas.append(f"{len(afirmaciones)}. {una.texto}")
            dichas += self._atacar(textos.ATACA_UN_TEXTO, lineas, afirmaciones, semilla)
        return [una for una in self._las_que_pesan(dichas) if not self._ya_contestada(una, escritas)]

    def tesis_que_aguanta(self, tesis, objeciones, semilla=1):
        """{"tesis", "que_cambia"}: lo que defiende el texto, dicho de manera que las objeciones no lo tumben. None si no hace
        falta tocarla, o si para eso se ha inventado algo."""
        if not tesis or not objeciones:
            return None
        lineas = [f"LO QUE DEFIENDE EL TEXTO: {tesis}", "", "OBJECIONES", *(f"- {una.texto}" for una in objeciones)]
        dice = self.modelo.datos(self._mensajes(textos.AGUANTA, lineas), textos.TESIS_NUEVA, 300, 0.3, semilla)
        nueva = sintaxis.limpio(str(dice.get("tesis") or ""))
        if (
            len(nueva.split()) < MUY_CORTA
            or sintaxis.llano(nueva) == sintaxis.llano(tesis)
            or self._inventa(nueva, tesis)
        ):
            return None
        return {"tesis": nueva, "que_cambia": sintaxis.limpio(str(dice.get("que_cambia") or ""))}

    # Qué se ataca

    def _del_plan(self, historia):
        puestos = {(nota["fuente"], nota["texto"]): n for n, nota in enumerate(self.notas, 1)}
        donde = {
            piezas[1]: parte.id
            for parte in historia.escenas.values()
            for piezas, _ in parte.debe
            if piezas[0] == "sostiene"
        }
        suyos = lambda idea: tuple(
            puestos[clave] for clave in (historia.notas[nota][:2] for nota in idea.notas) if clave in puestos
        )
        ideas = [
            Afirmacion(nombre, idea.texto, donde.get(nombre), suyos(idea)) for nombre, idea in historia.ideas.items()
        ]
        return [*([Afirmacion(TESIS, historia.tesis)] if historia.tesis else []), *ideas]

    @staticmethod
    def _de_una_parte(historia, escena, escrito):
        ideas = [piezas[1] for piezas, _ in historia.escenas[escena].debe if piezas[0] == "sostiene"]
        ideas += [args[0] for verbo, args, _ in historia.escenas[escena].lineas if verbo == "sostiene"]
        frases = [
            frase for renglon in anotaciones.limpiar(escrito).split("\n") for frase in prosa.frases(renglon)
            if len(frase.split()) >= MUY_CORTA
        ]  # fmt: skip
        return [Afirmacion(_de_que_idea(frase, ideas, historia), frase, escena, (), frase) for frase in frases]

    # El ataque

    def _mensajes(self, que_hace, lineas):
        pruebas = [f"[{n}] «{nota['texto']}» ({nota['fuente']})" for n, nota in enumerate(self.notas, 1)]
        # lo que no cambia de una petición a otra va delante: Ollama no lo vuelve a leer
        return [
            {"role": "system", "content": que_hace},
            {"role": "user", "content": "\n".join(["PRUEBAS", *pruebas, "", *lineas])},
        ]

    def _atacar(self, que_hace, lineas, afirmaciones, semilla):
        dice = self.modelo.datos(self._mensajes(que_hace, lineas), textos.esquema(len(afirmaciones)), 900, 0.4, semilla)
        halladas = [
            self._si_vale(una, afirmaciones[una["contra"] - 1])
            for una in dice.get("objeciones") or []
            if isinstance(una.get("contra"), int) and 1 <= una["contra"] <= len(afirmaciones)
        ]
        return [una for una in halladas if una]

    def _la_replica(self, historia, semilla):
        """[Objecion], o nada: la que da quien defiende lo contrario, comparando las dos opciones. Va aparte porque al buscar puntos
        débiles frase a frase no junta dos pruebas que están lejos: que una obra tarda sesenta años, y la otra, siete."""
        if not historia.tesis or not self.notas:
            return []
        lineas = [f"LO QUE DEFIENDE EL TEXTO: {historia.tesis}"]
        mensajes = self._mensajes(textos.REPLICA, lineas)
        for n in range(INTENTOS):
            dice = self.modelo.datos(mensajes, textos.UNA_REPLICA, 700, 0.4, semilla + n)
            suya = self._si_vale({**dice, "por_donde": "olvido"}, Afirmacion(TESIS, historia.tesis))
            if suya and self._cita_bien(suya) and self._no_cambia_de_bando(suya):
                return [suya]
        return []

    def _no_cambia_de_bando(self, una):
        """«Quien prefiere el trasvase dirá que agravaría las averías»: con eso, le da la razón al autor."""
        razon = QUIEN_LO_DICE.sub("", una.texto)
        return self.modelo.lleva_la_contraria(razon[:1].upper() + razon[1:], una.contra.texto) >= DEL_OTRO_LADO

    def _si_vale(self, dicha, contra):
        """La Objecion que ha dicho el modelo, o None si no dice nada, se enrolla o se inventa una cifra."""
        texto = sintaxis.limpio(PRUEBA_NUMERADA.sub(r"\1", str(dicha.get("objecion") or "")))
        pruebas = [n for n in dicha.get("pruebas") or [] if isinstance(n, int) and 1 <= n <= len(self.notas)]
        if not LARGO[0] <= len(texto.split()) <= LARGO[1] or self._inventa(texto, contra.texto):
            return None
        return Objecion(contra, texto, dicha.get("por_donde") or "salto", tuple(dict.fromkeys(pruebas)))

    def _inventa(self, texto, de_que_habla):
        """Si lleva una cifra que no está en los documentos ni en lo que ataca."""
        hay = cifras.valores_de(" ".join([de_que_habla, *(nota["texto"] for nota in self.notas)]))
        return any(not cifra.valores & hay for cifra in cifras.en(texto) if cifra.es_dato or cifra.es_fecha)

    # Con cuáles se queda

    def _las_que_pesan(self, dichas):
        """Las que hacen daño, de más a menos, sin dos que digan lo mismo y sin las que tergiversan los documentos."""
        pesadas = [
            replace(una, peso=self.modelo.hace_dano(una.contra.texto, self._pruebas_de(una), una.texto))
            for una in dichas
        ]
        quedan = []
        for una in sorted((una for una in pesadas if una.peso >= HACE_DANO), key=lambda una: -una.peso):
            if len(quedan) == COMO_MUCHO:
                break
            if not any(self._es_la_misma(una, otra) for otra in quedan) and self._cita_bien(una):
                quedan.append(una)
        return quedan

    def _cita_bien(self, una):
        suyas = [self.notas[n - 1]["texto"] for n in una.pruebas]
        return not suyas or self.modelo.cita_bien(una.texto, suyas) >= CITA_BIEN

    @staticmethod
    def dicen_lo_mismo(una, otra, tope=MISMA):
        menos = min(len(citas.palabras(una)), len(citas.palabras(otra))) or 1
        return _en_comun(una, otra) / menos >= tope

    def _es_la_misma(self, una, otra):
        suyas, las_otras = set(una.pruebas), set(otra.pruebas)
        if suyas and suyas == las_otras:
            return True
        return self.dicen_lo_mismo(una.texto, otra.texto, MISMA_PRUEBA if suyas & las_otras else MISMA)

    def _pruebas_de(self, una):
        """Las de los dos: la afirmación, con las suyas, y la objeción, con las que trae."""
        return [self.notas[n - 1]["texto"] for n in dict.fromkeys([*una.contra.pruebas, *una.pruebas])]

    def _ya_contestada(self, una, escritas):
        """Si el texto ya le responde, en su parte o en la que más se parece a ella."""
        parecida = max(escritas, key=lambda escena: _en_comun(una.texto, escritas[escena]))
        partes = dict.fromkeys([una.contra.escena, parecida])
        return any(
            self.modelo.ya_contesta(anotaciones.limpiar(escritas[parte]), una.texto) >= YA_CONTESTADA
            for parte in partes
            if parte in escritas
        )


def _marcas(numeros):
    return ", ".join(f"[{n}]" for n in numeros)


def _de_una_vez(escritas):
    """[[escena, …], …]: las partes seguidas que caben en DE_UNA_VEZ. Una más larga va sola."""
    trozos, van = [], 0
    for escena, escrito in escritas.items():
        palabras = len(anotaciones.limpiar(escrito).split())
        if not trozos or van + palabras > DE_UNA_VEZ:
            trozos.append([])
            van = 0
        trozos[-1].append(escena)
        van += palabras
    return trozos


def _de_que_idea(frase, ideas, historia):
    """La idea de su parte a la que más se parece una frase; si la parte no sostiene ninguna, va contra la tesis."""
    return max(ideas, key=lambda idea: _en_comun(historia.ideas[idea].texto, frase), default=TESIS)


def _en_comun(una, otra):
    return len(citas.palabras(una) & citas.palabras(otra))
