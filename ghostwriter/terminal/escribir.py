"""escribir: el modelo local planea y escribe un libro (o un ensayo, si ya tiene sus fuentes) a través del arnés."""

from __future__ import annotations

import sys
from pathlib import Path

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor.adversario import del_texto
from ghostwriter.escritor.escritor import PALABRAS, VERSOS, Escritor
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision.cuaderno import REVISOR
from ghostwriter.textos import lo_pedido

ESCENAS = 6
CONTESTAR = 2  # objeciones al texto acabado que se contestan solas: van de más a menos dañina


def anadir(ordenes):
    p = ordenes.add_parser("escribir", help="un modelo de tu equipo planea y escribe un texto a través del arnés")
    p.add_argument("carpeta", help="la carpeta de las historias")
    p.add_argument("proyecto", help="nombre del proyecto: letras, números, - o _")
    p.add_argument("--idea", help="de qué va el libro (para un proyecto nuevo o sin plan)")
    p.add_argument("--escenas", type=int, help=f"si no se dice, {ESCENAS}, o las normales en su género")
    p.add_argument(
        "--palabras", type=int, help=f"por escena, más o menos; si no se dice, {PALABRAS}, o las de su género"
    )
    p.add_argument("--versos", type=int, help=f"por poema; si no se dice, {VERSOS}, o los de su forma")
    p.add_argument("--modelo", help=f"si no se dice, el mejor de los que tengas: {', '.join(ollama.QUE_ESCRIBEN)}")
    p.add_argument("--sin-revision", action="store_true", help="sin auditor ni crítico (más rápido)")
    p.add_argument("--rondas", type=int, default=2, help="arreglos por escena tras cada comprobación")
    p.add_argument("--intentos", type=int, default=5, help="versiones del plan antes de rendirse")
    p.set_defaults(hacer=escribir)


def escribir(a):
    carpeta = Path(a.carpeta).expanduser()
    if not carpeta.is_dir():
        print(f"no existe la carpeta {carpeta}", file=sys.stderr)
        return 2
    modelo = a.modelo or ollama.los_que_escriben()[0]
    ollama.comprobar_ia(modelo)
    if not a.sin_revision:
        ollama.comprobar_ia(REVISOR)
    arnes = Arnes(carpeta)
    ghost = arnes.abrir(a.proyecto).ghost if arnes.existe(a.proyecto) else ""
    if ghost and (chocan := lo_pedido.choques(lectura.leer(ghost))):
        for parte, choque in chocan:
            print(f"✗ {f'(escena {parte}) ' if parte else ''}{lo_pedido.decir(choque)}", file=sys.stderr)
        return 2
    genero = lectura.genero_de(ghost)
    escritor = Escritor(
        arnes, a.proyecto, Modelo(modelo), a.palabras, max(0, a.rondas), not a.sin_revision, decir,
        genero, a.versos,
    )  # fmt: skip
    try:
        if not escritor.tiene_plan():
            if not a.idea:
                print("Este proyecto aún no tiene plan: dime de qué va con --idea.", file=sys.stderr)
                return 2
            titulo = lectura.leer(ghost).su_titulo if ghost else None
            cuantas = genero.configuracion().cuantas("partes", a.escenas, ESCENAS)
            idea = escritor.planificador.reunir(Idea(a.idea, cuantas, titulo, (), ghost, carpeta))
            propuesta = escritor.planificador.planear(idea, max(1, a.intentos))
            if propuesta.problemas:
                return 1
            if not a.sin_revision:
                escritor.planificador.discutir(propuesta, idea)
        elif a.idea:
            decir("El proyecto ya tiene plan: sigo con él (la idea nueva no se usa; cambia el plan en la app).")
        antes = escritor.prosas()
        escritor.escribir_todo()
        if genero.defiende and not a.sin_revision and escritor.prosas() != antes:
            poner_a_prueba(escritor, arnes, a.proyecto)
        return escritor.resumen()
    except KeyboardInterrupt:
        print("\nParado. Lo escrito se queda; vuelve a llamarme para seguir.", file=sys.stderr)
        return 130


def poner_a_prueba(escritor, arnes, proyecto):
    """Intenta refutar el texto acabado, contesta a lo más dañino, rehace la conclusión y enseña el resto. Si no se puede, el
    texto se queda como estaba."""
    try:
        actual, historia = arnes.abrir(proyecto), arnes.libro(proyecto).historia
        ultima = list(historia.escenas)[-1]
        dicha = del_texto.discutir(historia, escritor.prosas(), actual.ruta_ghost.parent, escritor.modelo, decir)
        elegidas, quedan = dicha["objeciones"][:CONTESTAR], dicha["objeciones"][CONTESTAR:]
        if elegidas:
            arnes.declarar(proyecto, del_texto.con_objeciones(actual.ghost, elegidas))
            faltan = del_texto.por_contestar(arnes.libro(proyecto).historia, escritor.prosas())
            for parte, nombres in faltan.items():
                if parte != ultima:
                    decir(f"Contesto a una objeción en la sección {parte}…")
                    escritor.contestar(parte, nombres)
            decir("Rehago la conclusión con lo que queda en pie…")
            escritor.concluir(ultima)
    except (ErrorGhost, ollama.Cortada) as e:
        decir(f"No he podido ponerlo a prueba del todo ({e}). El texto está entero.")
        return
    for una in quedan:
        que = f"«{una['cita']}» (sección {una['escena']})" if una["cita"] else "lo que defiendes"
        decir(f"Te pueden discutir {que}: {una['objecion']}")
    if dicha["tesis"]:
        decir(f"Lo que defiendes aguanta mejor dicho así: «{dicha['tesis']['tesis']}»")


def decir(texto):
    print(texto, flush=True)
