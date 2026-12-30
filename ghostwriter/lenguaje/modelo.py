"""Lo que dice un archivo .ghost una vez leído: la historia, sus escenas y sus leyes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePath
from typing import NamedTuple

from ghostwriter.lenguaje.generos import NOVELA, Genero
from ghostwriter.verso.formas import Forma

# Dónde guarda la Historia lo declarado de cada clase
TABLAS = {
    "personaje": "personajes",
    "lugar": "lugares",
    "objeto": "objetos",
    "secreto": "secretos",
    "hilo": "hilos",
    "suceso": "posibles",
    "institucion": "instituciones",
    "tema": "temas",
    "nota": "notas",
    "idea": "ideas",
    "objecion": "objeciones",
}


# Cuánto se puede fiar uno de un hecho. Los nombres son los de los contratos entre motores.
CONFIRMADO = "CONFIRMED"  # lo escribió o lo aprobó el escritor
INFERIDO = "INFERRED"  # lo propone la IA y está por aprobar (#?)
DUDOSO = "UNCERTAIN"  # el escritor no lo tiene decidido (#??)
SIN_RESOLVER = "UNRESOLVED"  # un «pendiente»: falta el dato


class ErrorGhost(Exception):
    """Algo está mal escrito en un .ghost; el mensaje es para quien lo escribe."""


@dataclass
class Hecho:
    """Una línea del .ghost, con la frase del manuscrito que la respalda."""

    linea: int
    texto: str
    cita: str | None = None
    escena: str | None = None
    certeza: str = CONFIRMADO


class Fuente(NamedTuple):
    archivo: str  # el documento, junto a la historia
    referencia: str  # cómo se cita; vacía, por el nombre del archivo
    hecho: Hecho

    @property
    def como_se_cita(self):
        return self.referencia or PurePath(self.archivo).stem


class Nota(NamedTuple):
    """Una frase copiada de una fuente."""

    fuente: str
    texto: str
    hecho: Hecho
    quien: str = ""  # quién lo dice, si el documento cuenta lo que dijo alguien


class Idea(NamedTuple):
    """Algo que el texto afirma."""

    texto: str
    notas: list  # las que la apoyan
    propia: bool  # opinión del autor: no necesita fuente
    hecho: Hecho


class Objecion(NamedTuple):
    """Lo que le puede responder quien no está de acuerdo, y el autor ha decidido contestar."""

    contra: str  # una idea, por su nombre, o TESIS
    texto: str
    notas: list  # las que le dan la razón
    hecho: Hecho


class Vida(NamedTuple):
    """De quién es una biografía. Las fechas, como un periodo: (primer día, último día), o None."""

    quien: str
    nace: tuple | None
    muere: tuple | None
    hecho: Hecho


class Firmante(NamedTuple):
    """Uno de los que firman un contrato. Cómo se le llama en él es su clave en `Historia.firmantes`."""

    quien: str
    hecho: Hecho


@dataclass
class Escena:
    id: str
    titulo: str
    hecho: Hecho
    cuando: tuple | None = None  # (minuto mínimo, minuto máximo, hecho)
    sin_anio: tuple | None = None  # (mes, día, minuto inicial, minuto final, hecho)
    dia: tuple | None = None  # (0 lunes … 6 domingo, hecho)
    dura: int = 0
    lugar: tuple | None = None  # (nombre, hecho)
    presentes: list = field(default_factory=list)
    a_solas: list = field(default_factory=list)  # (verbo, personaje, secreto o None, hecho): soliloquios y apartes
    quienes: dict = field(default_factory=dict)  # personaje -> hecho que lo sitúa aquí
    tras: list = field(default_factory=list)  # (escena, mínimo, máximo, hecho)
    durante: list = field(default_factory=list)  # (escena, hecho): empieza mientras pasa esa otra
    edades: list = field(default_factory=list)  # (personaje, años, hecho)
    saberes: list = field(default_factory=list)  # (verbo, quién, secreto, [a], hecho)
    versiones: list = field(default_factory=list)  # (quién, secreto, lo que cuenta, [a], hecho): no es la verdad
    intencional: dict = field(default_factory=dict)  # tipo -> motivo
    capitulo: str | None = None  # solo agrupa: las comprobaciones van por escena
    debe: list = field(default_factory=list)  # (piezas, hecho): lo que el plan pide que cuente la escena
    lineas: list = field(default_factory=list)  # (verbo, piezas, hecho): todo lo que se afirma en ella
    narra: tuple | None = None  # (personaje, hecho): por los ojos de quién se cuenta
    temas: list = field(default_factory=list)  # (tema, hecho)
    fuera: bool = False  # un trasfondo: pasó, pero no está en el libro
    pide: dict = field(default_factory=dict)  # lo que pide el autor solo para ella: {dimensión: valor}
    encabezado: str | None = None  # el de un guion: «INT. COCINA – NOCHE»
    forma: Forma | None = None  # la que tiene que cumplir un poema; sin ella, verso libre


SIN_TITULO = "Sin título"


@dataclass
class Historia:
    genero: Genero = NOVELA
    titulo: str = SIN_TITULO
    manuscrito: tuple | None = None
    origen: str | None = None  # el Word del que sale el manuscrito: allí se escribe, aquí se sigue
    personajes: dict = field(default_factory=dict)  # nombre -> (min, max, hecho) | None
    lugares: dict = field(default_factory=dict)  # nombre -> lugar que lo contiene
    viajes: list = field(default_factory=list)  # (a, b, minutos)
    secretos: dict = field(default_factory=dict)
    sabidos: list = field(default_factory=list)  # (personaje, secreto, hecho)
    escenas: dict = field(default_factory=dict)
    pendientes: list = field(default_factory=list)  # (texto, hecho)
    datos: list = field(default_factory=list)  # (dato|cambia, de quién o de qué, cuál, valor, hecho)
    relaciones: list = field(default_factory=list)  # (a, relación, b, hecho)
    psique: list = field(default_factory=list)  # (personaje, tipo, texto, hecho)
    giros: list = field(default_factory=list)  # (supera|contradice, personaje, tipo, texto, porque, hecho)
    emociones: list = field(default_factory=list)  # (personaje, emoción, intensidad, hecho)
    vinculos: list = field(default_factory=list)  # (de, hacia, {afecto, confianza}, porque, hecho)
    hilos: dict = field(default_factory=dict)  # nombre -> promesa o pregunta
    objetos: dict = field(default_factory=dict)  # nombre -> ("persona"|"lugar", quién o dónde) | None
    fichas: dict = field(default_factory=dict)  # (hilo|secreto|objeto, nombre) -> hecho
    abiertos: dict = field(default_factory=dict)  # (hilo|secreto, nombre) -> por qué no se resuelve
    sucesos: list = field(default_factory=list)  # (verbo, [argumentos], porque, hecho)
    posibles: dict = field(default_factory=dict)  # nombre de suceso -> descripción
    instituciones: dict = field(default_factory=dict)  # nombre -> qué es
    temas: dict = field(default_factory=dict)  # nombre -> de qué trata
    narra: tuple | None = None  # (personaje, hecho): quién cuenta el libro, si no se dice otra cosa en la escena
    reglas: list = field(default_factory=list)  # ([causas], causa|puede|impide, efecto, explicación, hecho)
    capitulos: list = field(default_factory=list)  # (título, hecho), en el orden del libro
    trasfondos: dict = field(default_factory=dict)  # nombre -> Escena fuera de las páginas
    tipos: dict = field(default_factory=dict)  # Nombre -> [valores]
    propiedades: dict = field(default_factory=dict)  # nombre -> (dominio, tipo, cambia sola, hecho)
    valores: list = field(default_factory=list)  # (propiedad, de quién, valor, porque, es un cambio, hecho)
    leyes: list = field(default_factory=list)  # Ley
    identidades: list = field(default_factory=list)  # (a, b, hecho): eran la misma persona, y se descubre ahí
    aportado: list = field(default_factory=list)  # (texto, hecho): los datos que da el autor de una carta o un manual
    vida: Vida | None = None  # la de quien trata una biografía
    firmantes: dict = field(default_factory=dict)  # cómo se le llama en el contrato -> Firmante
    tesis: str | None = None  # lo que defiende un ensayo
    fuentes: dict = field(default_factory=dict)  # nombre -> Fuente
    notas: dict = field(default_factory=dict)  # nombre -> Nota
    ideas: dict = field(default_factory=dict)  # nombre -> Idea
    objeciones: dict = field(default_factory=dict)  # nombre -> Objecion
    formas: dict = field(default_factory=dict)  # nombre -> Forma: las propias de un poemario

    @property
    def su_titulo(self):
        """El que le ha puesto el autor, o None."""
        return self.titulo if self.titulo != SIN_TITULO else None

    def nombres_de(self, clase):
        """La tabla de lo declarado de una clase: «personaje», «lugar», «objeto», «secreto», «hilo» o «suceso»."""
        return getattr(self, TABLAS[clase])


@dataclass
class Ley:
    """ley NOMBRE : ∀ x y, CONDICIÓN → CONCLUSIÓN [antes de DURACIÓN | durante DURACIÓN] ["explicación"]"""

    nombre: str
    variables: dict  # variable -> clase (personaje, objeto, lugar, secreto)
    condicion: list  # [(negada, átomo)]; átomo = (predicado, [argumentos], operador, valor)
    conclusion: tuple  # (negada, átomo)
    modo: str | None  # None, "antes" o "durante"
    plazo: int | None
    explicacion: str | None
    hecho: Hecho
