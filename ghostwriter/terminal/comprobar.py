"""revisar, estado y exportar: lo que se hace con una historia ya escrita."""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

from ghostwriter.fuentes import publicar, respaldo
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.sintaxis import conocido
from ghostwriter.lenguaje.vocabulario import MARCA
from ghostwriter.manuscrito import anotaciones, citas, epub, escribir_word
from ghostwriter.nucleo import cumplimiento, mentiras
from ghostwriter.nucleo.nucleo import Nucleo

DE_FUENTES = {
    respaldo.FALSO: ("✗", "no está en la fuente"),
    respaldo.SIN_FUENTE: ("?", "sin fuente"),
    respaldo.SUELTO: ("…", "suelto"),
}


def anadir(ordenes):
    orden = ordenes.add_parser("revisar", help="busca contradicciones")
    orden.add_argument("archivo")
    orden.set_defaults(hacer=lambda opciones: con_historia(opciones, revisar))
    orden = ordenes.add_parser("estado", help="muestra qué es cierto al empezar una escena")
    orden.add_argument("archivo")
    orden.add_argument("escena")
    orden.set_defaults(hacer=lambda opciones: con_historia(opciones, mostrar_estado))
    orden = ordenes.add_parser("exportar", help="saca el libro sin anotaciones ni notas, en EPUB (o Word)")
    orden.add_argument("archivo")
    orden.add_argument("--como", choices=["epub", "word"], default="epub")
    orden.add_argument("--autor", default="", help="el nombre que sale en la portada del EPUB")
    orden.add_argument("--salida", help="dónde guardarlo (por defecto, junto a la historia)")
    orden.set_defaults(hacer=lambda opciones: con_historia(opciones, exportar))


class HistoriaEnDisco:
    """Una historia y su manuscrito, con lo que hace falta para decir dónde está cada línea."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.manuscrito = None  # el nombre del .md, si tiene
        self.origen = {}  # línea -> su sitio en el manuscrito, si se anotó allí
        texto = lectura.leer_archivo(self.ruta)
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', texto)
        if m and (self.ruta.parent / m[1]).is_file():
            self.manuscrito = m[1]
            texto, self.origen = anotaciones.combinar(texto, self.prosa())
        self.historia = lectura.leer(texto)
        self.sin_aprobar = sum(linea.rstrip().endswith(MARCA) for linea in texto.splitlines())

    def prosa(self):
        return (self.ruta.parent / self.manuscrito).read_text(encoding="utf-8")

    def sitio(self, linea):
        if linea in self.origen:
            return f"{self.manuscrito}:{self.origen[linea][0]}"
        return f"{self.ruta.name}:{linea}"


def con_historia(opciones, hacer):
    """Lee la historia y hace la orden; si algo falla, dice en qué archivo."""
    try:
        libro = HistoriaEnDisco(opciones.archivo)
        if libro.sin_aprobar:
            print(f"Aviso: {libro.sin_aprobar} hechos propuestos por la IA siguen sin aprobar.\n")
        return hacer(libro, opciones)
    except (ErrorGhost, OSError) as e:
        print(f"{Path(opciones.archivo).name}: {e}", file=sys.stderr)
        return 2


def revisar(libro, _opciones):
    historia, nucleo = libro.historia, Nucleo(libro.historia)
    perdidas = citas.citas_perdidas(historia, libro.ruta.parent)
    print(f"Ghostwriter · {historia.titulo} · {len(historia.escenas)} {historia.genero.parte[1]}\n")
    for choque in nucleo.conflictos:
        regla = choque.regla
        print(f"✗ {libro.sitio(regla.hechos[-1].linea)} [{regla.tipo}] {regla.motivo}")
        for hecho in choque.hechos:
            mostrar_hecho(libro, hecho)
        print(f"    Opciones: {regla.pista or 'corrige uno de los hechos'}\n")
    for texto, hecho in nucleo.sin_explicar:
        print(f"? {libro.sitio(hecho.linea)} [sin explicar] {texto}")
        mostrar_hecho(libro, hecho)
        print()
    for choque, escena, motivo in nucleo.intencionales:
        print(f"~ [intencional] {choque.regla.motivo}\n    Motivo (escena {escena}): {motivo}\n")
    for texto, hecho in nucleo.abiertos:
        print(f"… {libro.sitio(hecho.linea)} [abierto] {texto}\n")
    for texto, hecho in historia.pendientes:
        print(f"… {libro.sitio(hecho.linea)} [pendiente] {texto}\n")
    for escena, texto, hecho in nucleo.por_escribir:
        print(
            f"… {libro.sitio(hecho.linea)} [plan] {historia.genero.decir(cumplimiento.decir(escena, texto, historia))}\n"
        )
    for hecho in perdidas:
        print(f"! {libro.sitio(hecho.linea)} [cita] no está en el manuscrito: «{hecho.cita}»\n")
    for regla in nucleo.sin_resolver:
        print(f"! {libro.sitio(regla.hechos[-1].linea)} [sin resolver] Z3 no pudo decidir: {regla.motivo}\n")
    pendientes = len(historia.pendientes) + len(nucleo.abiertos) + len(nucleo.por_escribir)
    print(
        f"{len(nucleo.conflictos)} contradicciones · {len(nucleo.sin_explicar)} sin explicar · "
        f"{len(nucleo.intencionales)} intencionales · {pendientes} pendientes"
    )
    if historia.genero.argumenta and revisar_fuentes(libro):
        return 1
    if nucleo.conflictos:
        return 1
    if nucleo.sin_resolver:
        return 2
    if not historia.genero.argumenta:
        print("La historia es coherente con los hechos registrados.")
    return 0


def revisar_fuentes(libro):
    """Lo que un ensayo dice que sale de sus documentos. Devuelve cuántas cosas no están en ellos."""
    historia, cuantos = libro.historia, Counter()
    print()
    for aviso in respaldo.comprobar(historia, libro.prosa() if libro.manuscrito else "", libro.ruta.parent):
        marca, clase = DE_FUENTES[aviso.clase]
        cuantos[aviso.clase] += 1
        donde = ""
        if aviso.sitio:
            donde = f"{libro.manuscrito}:{aviso.sitio[0]} "
        elif aviso.hechos:
            donde = f"{libro.sitio(aviso.hechos[-1].linea)} "
        frase = f"        «{aviso.frase}»\n" if aviso.frase else ""
        print(f"{marca} {donde}[{clase}] {historia.genero.decir(aviso.motivo)}\n{frase}")
    print(f"{cuantos[respaldo.FALSO]} cosas que no están en la fuente · {cuantos[respaldo.SIN_FUENTE]} sin fuente")
    if not cuantos[respaldo.FALSO]:
        print("Todo lo que se cita está en los documentos. Que lo apoye de verdad, léelo tú.")
    return cuantos[respaldo.FALSO]


def mostrar_hecho(libro, hecho):
    escena = f"escena {hecho.escena}, " if hecho.escena else ""
    print(f"    {escena}{libro.sitio(hecho.linea)}: {hecho.texto}")
    if hecho.cita:
        print(f"        «{hecho.cita}»")


def mostrar_estado(libro, opciones):
    historia, escena = libro.historia, opciones.escena
    conocido(escena, historia.escenas, "escena")
    nucleo = Nucleo(historia)
    print(f"Al empezar la escena {escena} · {historia.escenas[escena].titulo}\n")
    presentes = nucleo.personas(historia.escenas[escena].presentes)
    for quien, edad, donde, sabe in nucleo.estado(escena):
        if quien not in presentes:
            continue
        print(f"{' / '.join(nucleo.nombres(quien))}\n    {edad}\n    {donde}")
        print("    sabe: " + ("; ".join(historia.secretos[secreto] for secreto in sabe) or "nada que conste"))
        for version in nucleo.situacion[escena][quien].get("cree", {}).values():
            print(f"    cree: {mentiras.decir_version(version, quien)}")
        print()
    if nucleo.conflictos:
        print(
            f"Aviso: hay {len(nucleo.conflictos)} contradicciones sin resolver; "
            "los hechos que chocan se han dejado fuera."
        )
    return 0


def exportar(libro, opciones):
    if not libro.manuscrito:
        raise ErrorGhost("esta historia no tiene manuscrito")
    en_word, titulo, texto = opciones.como == "word", libro.historia.titulo, libro.prosa()
    a_word, a_epub = escribir_word.a_word, epub.a_epub
    if libro.historia.genero.argumenta:
        texto = publicar.publicar(libro.historia, texto, libro.ruta.parent)
        a_word, a_epub = escribir_word.ensayo_a_word, epub.ensayo_a_epub
    salida = Path(opciones.salida) if opciones.salida else libro.ruta.with_suffix(".docx" if en_word else ".epub")
    if en_word:
        salida.write_bytes(a_word(texto, titulo))
        print(f"Guardado en {salida}")
        return 0

    def imagen(nombre):  # junto al manuscrito, o donde se ejecuta la orden
        for base in ((libro.ruta.parent / libro.manuscrito).parent, Path.cwd()):
            archivo = base / nombre.lstrip("/")
            if archivo.is_file():
                return archivo.read_bytes()
        return None

    try:
        datos, faltan = a_epub(texto, titulo, opciones.autor, imagen)
    except ValueError as e:
        raise ErrorGhost(str(e)) from None
    salida.write_bytes(datos)
    print(f"Guardado en {salida}")
    for nombre in faltan:
        print(
            f"Aviso: la imagen {nombre} se ha quedado fuera (es de internet, no está o no es PNG, JPEG, GIF ni WebP); "
            "va su texto."
        )
    return 0
