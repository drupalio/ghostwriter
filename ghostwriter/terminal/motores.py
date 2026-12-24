"""evaluar, validar, predecir, continuar, variar, estilo, comparar y aprender: los tres motores, juntos o por separado."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ghostwriter.evaluador import informe
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller.taller import Taller

ESTADOS = {
    "verified": "Lean lo ha comprobado todo y no hay contradicciones.",
    "warnings": "Lean no ve contradicciones, pero sí cosas que mirar.",
    "failed": "Lean ha demostrado que hay contradicciones.",
    "unchecked": "Sin comprobar",
}


def anadir(ordenes):
    def orden(nombre, ayuda, hacer):
        nueva = ordenes.add_parser(nombre, help=ayuda)
        nueva.add_argument("historia")
        nueva.add_argument("--json", action="store_true", help="el mensaje entero, con su contrato")
        nueva.set_defaults(hacer=hacer)
        return nueva

    p = orden("evaluar", "evalúa una idea, una escena o la obra entera con los tres motores", evaluar)
    p.add_argument("idea", nargs="?", default="", help="la idea o el texto; sin ella, la escena o la obra")
    p.add_argument("--escena", help="detrás de qué escena iría la idea; sin idea, la escena que se evalúa")
    p.add_argument("--hecho", action="append", help="un hecho que la idea da por cierto, en .ghost (se puede repetir)")
    p.add_argument("--busca", help="qué quieres conseguir con ella")
    p.add_argument("--sin-ia", action="store_true", help="sin el modelo local: más rápido y lee menos")
    p.add_argument("--seguir", metavar="SESIÓN", help="acaba una evaluación que se cortó")
    orden("validar", "comprueba la historia con Lean 4", validar)
    p = orden("predecir", "qué suele venir después de una escena, y si cabe", predecir)
    p.add_argument("--escena", help="por defecto, la última")
    p = orden("estilo", "cuánto se aparta una escena de cómo suena el libro", estilo)
    p.add_argument("escena")
    for manera, ayuda in (
        ("continuar", "frases que seguirían a un texto"),
        ("variar", "otras maneras de decir una frase"),
    ):
        p = orden(manera, f"{ayuda}, con Markov: suenan al libro, pero no entienden la historia", frases)
        p.add_argument("texto")
        p.add_argument("--semilla", type=int, help="otro número, otras frases; el mismo, las mismas")
        p.set_defaults(manera=manera)
    p = orden("comparar", "en qué se separa el estilo de una historia del de otra", comparar)
    p.add_argument("con", help="otra historia de la carpeta, o el nombre de un texto que hayas dado a «aprender»")
    p = ordenes.add_parser("aprender", help="que Markov lea un texto de referencia (.txt o .md)")
    p.add_argument("texto", help="el archivo; se guarda una copia comprimida junto a tus historias")
    p.add_argument("--carpeta", default=".", help="la carpeta de tus historias")
    p.add_argument("--autor")
    p.add_argument("--olvidar", action="store_true", help="olvida lo aprendido de ese archivo")
    p.set_defaults(hacer=aprender)


def _abrir(a):
    ruta = Path(a.historia)
    if not ruta.is_file():
        raise ErrorGhost(f"no existe {ruta}")
    return Taller(ruta.parent), ruta.name


def _sacar(a, mensaje, texto):
    print(json.dumps(mensaje, ensure_ascii=False, indent=2) if a.json else texto)


def evaluar(a):
    taller, nombre = _abrir(a)
    pide = {"archivo": nombre, "texto": a.idea, "escena": a.escena, "hechos": a.hecho, "busca": a.busca}
    servicio = taller.evaluaciones
    avisa = lambda dice: print(f"  · {dice}…", file=sys.stderr)
    dicho = servicio.evaluar_ahora({**pide, "ia": not a.sin_ia, "sesion": a.seguir}, avisa)
    _sacar(a, dicho, informe.como_texto(dicho))
    return 1 if dicho["status"] in ("REJECTED", "REQUIRES_REVISION") else 0


def validar(a):
    taller, nombre = _abrir(a)
    dicho = taller.evaluaciones.validar(nombre)
    lineas = [ESTADOS[dicho["status"]] + (f": {dicho['reason']}" if dicho.get("reason") else "")]
    for falta in dicho["violations"]:
        demostrada = " (demostrado)" if falta["certified"] and falta["kind"] == "hard" else ""
        lineas += [f"  - {falta['description']}{demostrada}", *(f"      {f['text']}" for f in falta["sources"])]
    if dicho.get("not_checked"):
        lineas += ["Lo que Lean no mira:", *(f"  - {uno['what']}: {uno['why']}" for uno in dicho["not_checked"])]
    _sacar(a, dicho, "\n".join(lineas))
    return 1 if dicho["status"] == "failed" else 0


def predecir(a):
    taller, nombre = _abrir(a)
    dicho = taller.evaluaciones.que_podria_venir(nombre, a.escena)
    lineas = [f"  {uno['probability']:4.0%}  {uno['text']}. {'. '.join(uno['notes'])}" for uno in dicho["alternatives"]]
    lineas += dicho["notes"] + [f"{uno['description']}. {uno['resolution']}" for uno in dicho["disagreements"]]
    _sacar(a, dicho, "\n".join(lineas) or "Nada de lo que suele venir cabe aquí.")


def estilo(a):
    taller, nombre = _abrir(a)
    dicho = _con_datos(taller.evaluaciones.estilo(nombre, a.escena))
    lineas = [f"Se aparta de lo habitual más que el {dicho['percentile']:.0%} de tus escenas."]
    lineas += [
        f"  - {uno['what']}: {uno['in_a']:.0%} aquí, {uno['in_b']:.0%} en el libro" for uno in dicho["differences"]
    ]
    _sacar(a, dicho, "\n".join(lineas))


def frases(a):
    taller, nombre = _abrir(a)
    dicho = _con_datos(taller.evaluaciones.frases(nombre, a.manera, a.texto, a.semilla))
    lineas = [f"  {uno['probability']:4.0%}  {uno['text']}" for uno in dicho["candidates"]]
    if all(uno["form"] == "word" and not uno.get("replaces") for uno in dicho["candidates"]):
        lineas.append("Ninguna frase entera se deja leer: con más texto leído («aprender») irán saliendo.")
    if dicho.get("review", {}).get("discarded"):
        lineas.append(
            "El modelo local ha descartado {discarded} de {read} por no tener sentido.".format(**dicho["review"])
        )
    _sacar(a, dicho, "\n".join(lineas))


def comparar(a):
    taller, nombre = _abrir(a)
    dicho = _con_datos(taller.evaluaciones.comparar(nombre, a.con))
    lineas = [f"Distancia: {dicho['distance']:.2f} (0, iguales; 1, nada en común)."]
    lineas += [
        f"  - {uno['trait']}, «{uno['what']}»: {uno['in_a']:.1%} en {nombre}, {uno['in_b']:.1%} en {a.con}"
        for uno in dicho["differences"]
    ]
    _sacar(a, dicho, "\n".join(lineas))


def _con_datos(dicho):
    if dicho["status"] != "ok":
        raise ErrorGhost(dicho["reason"])
    return dicho


def aprender(a):
    corpus, ruta = Taller(a.carpeta).evaluaciones.director.corpus, Path(a.texto)
    if a.olvidar:
        corpus.olvidar(f"referencia:{ruta.stem}")
        print(f"Olvidado lo que había aprendido de «{ruta.stem}».")
        return
    corpus.aprender_texto(ruta.stem, ruta.read_text(encoding="utf-8"), {"autor": a.autor} if a.autor else None)
    print(f"Leído «{ruta.stem}». Ahora cuenta para lo que prediga en esta carpeta.")
