"""De un texto .ghost a una Historia, línea a línea.

Cada línea empieza por una palabra (el verbo) que dice cómo se lee el resto. Las que ordenan el libro (escena,
capitulo, sigue…) se leen aquí; las demás, en `declaraciones`, `escena`, `sucesos`, `interior`, `datos` y `leyes`.
"""

from __future__ import annotations

import re
from pathlib import Path

from ghostwriter.lenguaje import (
    aportado,
    argumentos,
    datos,
    declaraciones,
    escena,
    generos,
    interior,
    leyes,
    peticiones,
    sintaxis,
    sucesos,
    versos,
)
from ghostwriter.lenguaje.modelo import SIN_RESOLVER, ErrorGhost, Escena, Hecho, Historia
from ghostwriter.lenguaje.vocabulario import (
    APORTADO,
    ARGUMENTOS,
    ARGUMENTOS_EN_PARTE,
    EN_ESCENA,
    ESCENARIO,
    FIRMANTES,
    FUERA_NO,
    NOMBRES_DEBE,
    RESERVADAS,
    SUCESOS,
    VERSOS,
    VIDA,
)

PRIMERA = re.compile(r"(?:\s*#.*\n|\s*\n)*[ \t]*genero[ \t]+(\S+)")  # la primera línea, sin contar los comentarios
SOLO_EN_ESCENA = {
    "version": "«version» va dentro de la escena en la que se cuenta",
    "mismo": "«mismo» va dentro de la escena en la que se descubre",
}


def leer(texto):
    lector = _Lector()
    for numero, linea in enumerate(texto.splitlines(), 1):
        try:
            lector.leer_linea(numero, linea)
        except ErrorGhost as e:
            raise ErrorGhost(f"línea {numero}: {e}") from None
    lector.comprobar_final()
    return lector.historia


def genero_de(texto):
    """El género de una historia, aunque el resto no se pueda leer."""
    try:
        return leer(texto).genero
    except ErrorGhost:
        m = PRIMERA.match(texto)
        return _de_los_que_hay(m[1]) or generos.NOVELA if m else generos.NOVELA


def _de_los_que_hay(nombre):
    """El Genero que se llama así, con tildes o sin ellas; None si no hay ninguno."""
    llanas = {sintaxis.llano(clave): genero for clave, genero in generos.GENEROS.items()}
    return llanas.get(sintaxis.llano(nombre))


class _Lector:
    """Lo que hay que recordar de una línea a la siguiente: en qué escena estamos y si acaba de empezar un capítulo."""

    def __init__(self):
        self.historia = Historia()
        self.empezada = False
        self.escena = None
        self.capitulo_sin_escenas = None
        self.estructura = {
            "capitulo": self._capitulo,
            "escena": self._escena,
            "trasfondo": self._trasfondo,
            "sigue": self._sigue,
        }

    def leer_linea(self, numero, linea):
        piezas = sintaxis.trocear(linea)
        if not piezas:
            return
        piezas, cita = _separar_cita(piezas)
        verbo, args = piezas[0][0], [texto for texto, _ in piezas[1:]]
        if verbo == "genero" and not self.empezada:
            return self._genero(args)
        self.empezada = True
        self._exigir_del_genero(verbo, args)
        visible = " ".join(f'"{texto}"' if entre_comillas else texto for texto, entre_comillas in piezas)
        hecho = Hecho(numero, visible, cita, self.escena.id if self.escena else None)
        hecho.certeza = SIN_RESOLVER if verbo == "pendiente" else sintaxis.certeza(linea)
        if self.capitulo_sin_escenas and verbo != "escena":
            raise ErrorGhost("después de «capitulo» va una escena")
        if verbo in self.estructura:
            self.estructura[verbo](piezas, args, hecho)
        elif verbo == "debe":
            self._debe(args, hecho)
        else:
            self._apuntar_en_escena(verbo, args, hecho)
            if verbo == "ley":
                sintaxis.exigir(self.escena is None, "las leyes van en la teoría, fuera de las escenas")
                leyes.leer_ley(self.historia, linea, hecho)
            else:
                self._afirmacion(verbo, args, hecho)

    def _apuntar_en_escena(self, verbo, args, hecho):
        if self.escena is None:
            return
        if self.escena.fuera and verbo in FUERA_NO:
            raise ErrorGhost(f"«{verbo}» no va en un trasfondo: lo que vive el lector va en las escenas")
        self.escena.lineas.append((verbo, tuple(args), hecho))

    def _afirmacion(self, verbo, args, hecho):
        """Todo lo que no ordena el libro: elige quién sabe leerlo."""
        historia, actual = self.historia, self.escena
        if verbo == "pide" and verbo not in historia.propiedades:
            peticiones.leer(historia, actual, args)
        elif verbo in APORTADO | VIDA | FIRMANTES and historia.genero.informa:
            aportado.leer(historia, actual, verbo, args, hecho)
        elif verbo in ARGUMENTOS and historia.genero.admite(verbo):
            argumentos.leer(historia, actual, verbo, args, hecho)
        elif verbo in VERSOS and historia.genero.admite(verbo):
            versos.leer(historia, actual, verbo, args)
        elif verbo in ESCENARIO and historia.genero.admite(verbo):
            escena.leer_encabezado(actual, args)
        elif verbo in declaraciones.EN_CUALQUIER_SITIO:
            declaraciones.EN_CUALQUIER_SITIO[verbo](historia, args, hecho)
        elif verbo in interior.VERBOS:
            interior.leer(historia, actual, verbo, args, hecho)
        elif verbo == "cambia" and args and args[0] in historia.propiedades:
            datos.leer_propiedad(historia, actual, args[0], args[1:], hecho, cambio=True)
        elif verbo in historia.propiedades:
            datos.leer_propiedad(historia, actual, verbo, args, hecho)
        elif verbo in ("dato", "cambia"):
            datos.leer_dato(historia, actual, verbo, args, hecho)
        elif verbo in SUCESOS:
            sucesos.leer(historia, actual, verbo, args, hecho)
        elif actual is not None:
            escena.leer(historia, actual, verbo, args, hecho)
        elif verbo in SOLO_EN_ESCENA:
            raise ErrorGhost(SOLO_EN_ESCENA[verbo])
        else:
            declaraciones.leer(historia, verbo, args, hecho)

    # De qué clase es el texto

    def _genero(self, args):
        """La primera línea, si la hay. No es una palabra reservada: una novela puede tener una propiedad «genero»."""
        sintaxis.exigir(len(args) == 1, "genero NOMBRE")
        suyo = _de_los_que_hay(args[0])
        if suyo is None:
            sintaxis.conocido(args[0], generos.GENEROS, "género")
        self.historia.genero, self.empezada = suyo, True

    def _exigir_del_genero(self, verbo, args):
        genero = self.historia.genero
        pedido = args[0] if verbo == "debe" and args else verbo
        if verbo == "genero" and verbo not in self.historia.propiedades:
            raise ErrorGhost("«genero» va una vez y en la primera línea")
        if not genero.admite(pedido) and pedido in RESERVADAS | generos.DE_OTROS:
            raise ErrorGhost(f"«{pedido}» no se usa en este género ({genero.nombre.lower()})")

    # Lo que ordena el libro

    def _capitulo(self, piezas, args, hecho):
        sintaxis.exigir(len(args) == 1 and piezas[1][1], 'capitulo "título"')
        self.capitulo_sin_escenas, hecho.escena = args[0], None
        self.historia.capitulos.append((args[0], hecho))

    def _escena(self, _piezas, args, hecho):
        sintaxis.exigir(len(args) == 2, 'escena ID "título"')
        ident, titulo = args
        capitulos = self.historia.capitulos
        self._reservar(ident, "escena", hecho)
        self.escena = self.historia.escenas[ident] = Escena(
            ident, titulo, hecho, capitulo=capitulos[-1][0] if capitulos else None
        )
        self.capitulo_sin_escenas = None

    def _trasfondo(self, piezas, args, hecho):
        sintaxis.exigir(len(args) == 2 and piezas[2][1], 'trasfondo NOMBRE "qué pasó"')
        ident, titulo = args
        sintaxis.exigir(
            not ident.isdecimal(),
            "un trasfondo se nombra con letras (trasfondo venta …): los números son de las escenas",
        )
        self._reservar(ident, "escena o trasfondo", hecho)
        self.escena = self.historia.trasfondos[ident] = Escena(ident, titulo, hecho, fuera=True)

    def _reservar(self, ident, clase, hecho):
        sintaxis.nuevo(ident, {**self.historia.escenas, **self.historia.trasfondos}, clase)
        hecho.escena = ident

    def _sigue(self, _piezas, args, _hecho):
        """Vuelve a una escena ya declarada: así se añaden las anotaciones del texto."""
        sintaxis.exigir(len(args) == 1, "sigue ESCENA")
        sintaxis.conocido(args[0], self.historia.escenas, "escena")
        self.escena = self.historia.escenas[args[0]]

    def _debe(self, args, hecho):
        """El plan: lo que la escena tiene que contar. No es cierto hasta que el texto lo diga."""
        historia = self.historia
        sintaxis.exigir(self.escena is not None, "«debe» va dentro de una escena")
        sintaxis.exigir(
            args and (args[0] in EN_ESCENA or args[0] in historia.propiedades or self._es_argumento(args[0])),
            "debe HECHO, con un hecho de escena: debe muere Andrés",
        )
        verbo, nombres = args[0], args[1:]
        clases = ["personaje"] * len(nombres) if verbo == "presentes" else NOMBRES_DEBE.get(verbo, [])
        for nombre, clase in zip(nombres, clases):
            sintaxis.conocido(nombre, historia.nombres_de(clase), clase)
        self.escena.debe.append((tuple(args), hecho))

    def _es_argumento(self, verbo):
        return verbo in ARGUMENTOS_EN_PARTE and self.historia.genero.admite(verbo)

    # Lo que solo se puede comprobar con todo leído

    def comprobar_final(self):
        historia = self.historia
        if self.capitulo_sin_escenas:
            linea = historia.capitulos[-1][1].linea
            raise ErrorGhost(f"línea {linea}: el capítulo «{self.capitulo_sin_escenas}» no tiene escenas")
        _comprobar_giros(historia)
        _comprobar_referencias(historia)
        peticiones.poner_formas(historia)
        argumentos.comprobar_nombres(historia)
        for trasfondo in historia.trasfondos.values():
            if not (trasfondo.cuando or trasfondo.sin_anio or trasfondo.tras or trasfondo.durante):
                raise ErrorGhost(
                    f"línea {trasfondo.hecho.linea}: el trasfondo «{trasfondo.id}» necesita «cuando» o «tras»: "
                    "pasó en un momento"
                )


def _separar_cita(piezas):
    """hecho … | "cita del manuscrito" -> (piezas del hecho, cita)"""
    if ("|", False) not in piezas or piezas[0] == ("tipo", False):  # en «tipo», | separa los valores
        return piezas, None
    corte = piezas.index(("|", False))
    sintaxis.exigir(len(piezas) == corte + 2 and piezas[-1][1], '… | "cita del manuscrito"')
    sintaxis.exigir(corte, "un hecho antes de la cita")
    return piezas[:corte], piezas[-1][0]


def _comprobar_giros(historia):
    """Solo se supera o se contradice lo que se ha declarado con «psique»."""
    declarada = {rasgo[:3] for rasgo in historia.psique}
    for _, personaje, tipo, texto, _, hecho in historia.giros:
        if (personaje, tipo, texto) not in declarada:
            raise ErrorGhost(f'línea {hecho.linea}: falta declarar antes: psique {personaje} {tipo} "{texto}"')


def _comprobar_referencias(historia):
    """«tras» y «durante» pueden nombrar una escena que se declara más adelante."""
    todas = {**historia.escenas, **historia.trasfondos}
    for una in todas.values():
        for referencia in una.tras + una.durante:
            otra, hecho = referencia[0], referencia[-1]
            try:
                sintaxis.exigir(otra != una.id, "una escena no puede ir respecto a sí misma")
                sintaxis.conocido(otra, todas, "escena")
            except ErrorGhost as e:
                raise ErrorGhost(f"línea {hecho.linea}: {e}") from None


def es_paquete_ghost(ruta):
    """Un paquete de GHOST Novel Engine también acaba en .ghost, pero es un ZIP, no una historia de texto."""
    try:
        with open(ruta, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except OSError:
        return False


def leer_archivo(ruta):
    """El texto de una historia; si es un paquete ZIP, un error que lo dice en vez de un fallo de codificación."""
    if es_paquete_ghost(ruta):
        raise ErrorGhost(
            "es un paquete de GHOST Novel Engine (un archivo ZIP), no una historia de Ghostwriter; "
            "para ver lo que contiene, descomprímelo como un ZIP"
        )
    return Path(ruta).read_text(encoding="utf-8")
