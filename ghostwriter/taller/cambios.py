"""Los cambios que se hacen desde la app, uno a uno.

Cada acción es una función de la tabla ACCIONES: recibe el archivo abierto y los datos de la petición, y lo cambia.
Para añadir una, escribe su función y apúntala en la tabla.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost, Historia
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.taller import edicion, organizador


@dataclass
class Abierto:
    """Una historia mientras se cambia: el .ghost por líneas y el manuscrito."""

    texto: str  # el .ghost como estaba
    lineas: list
    prosa: str | None
    historia: Historia


class Cambios:
    """Los cambios que se hacen desde la app, uno a uno."""

    def __init__(self, carpeta, historial, biblioteca, historias):
        self.carpeta, self.historial, self.biblioteca, self.historias = carpeta, historial, biblioteca, historias

    def cambiar(self, pide):
        """Hace la acción `d["accion"]`, guarda y devuelve la historia como queda."""
        nombre, accion = pide["archivo"], pide["accion"]
        ruta = self.carpeta.ruta(nombre)
        if accion == "deshacer":
            self.historial.deshacer(nombre)
            return self.historias.ver(nombre)
        if accion not in ACCIONES:
            raise ErrorGhost("acción desconocida")
        texto = ruta.read_text(encoding="utf-8")
        historia = lectura.leer(texto)
        if historia.origen and accion in CAMBIAN_EL_TEXTO:
            raise ErrorGhost(f"El texto sale de {historia.origen}: cámbialo en Word y Ghostwriter lo seguirá.")
        manuscrito, prosa = self.biblioteca.manuscrito(ruta, historia)
        abierto = Abierto(texto, texto.splitlines(), prosa, historia)
        ACCIONES[accion](abierto, pide)
        nuevo = "\n".join(abierto.lineas).rstrip() + "\n"
        escenas = len(historia.escenas) + ESCENAS_DE_MAS.get(accion, 0)
        if len(lectura.leer(nuevo).escenas) != escenas:  # si no se puede leer, no se guarda
            raise ErrorGhost("aquí no se añaden ni quitan escenas; usa «Nueva escena»")
        lectura.leer(anotaciones.combinar(nuevo, abierto.prosa or "")[0])  # ni si choca con lo anotado en el texto
        self.historial.guardar(nombre, [(ruta, texto, nuevo), (manuscrito, prosa, abierto.prosa)])
        return self.historias.ver(nombre)

    # Probar una idea

    def ensayar(self, pide):
        """Qué avisos nuevos daría el motor si esos hechos ocurrieran ahí. No guarda nada."""
        ruta = self.carpeta.ruta(pide["archivo"])
        # con las anotaciones del texto, salvo para una escena nueva: renumerar rompería sus «sigue»
        texto = self.biblioteca.todo(ruta)[0] if pide.get("escena") else ruta.read_text(encoding="utf-8")
        antes, despues = self._avisos_con(texto, pide, []), self._avisos_con(texto, pide, pide["hechos"])
        nuevos = {clase: [t for t in despues[clase] if t not in antes[clase]] for clase in antes}
        hilos = lambda avisos: {t.split("»")[0] for t in avisos["abre"] if t.startswith("El hilo")}
        cerrados = sorted(hilos(antes) - hilos(despues))
        return {
            **nuevos,
            "abre": [t for t in nuevos["abre"] if t.split("»")[0] not in hilos(antes)],
            "cierra": [t.split("«")[1] for t in cerrados],
        }

    def _avisos_con(self, texto, pide, hechos):
        """Los avisos de la historia con esos hechos en una escena, o en una escena nueva."""
        lineas = texto.splitlines()
        if pide.get("escena"):
            edicion.anadir(lineas, pide["escena"], hechos)
        else:
            nueva = {
                "accion": "escena",
                "titulo": "Idea",
                "texto": "",
                "despues_de": pide["despues_de"],
                "hechos": hechos,
            }
            lineas, _ = organizador.organizar(lineas, None, nueva)
        # sin fecha, se supone que las escenas pasan en el orden del libro: si no, un muerto podría reaparecer
        previa = None
        for escena in lectura.leer("\n".join(lineas)).escenas.values():
            if previa and not escena.cuando and not escena.tras:
                edicion.anadir(lineas, escena.id, [f"tras {sintaxis.entrecomillar(previa)}"])
            previa = escena.id
        nucleo = self.biblioteca.nucleo("\n".join(lineas) + "\n")
        return {
            "choca": [choque.regla.motivo for choque in nucleo.conflictos],
            "duda": [texto for texto, _ in nucleo.sin_explicar],
            "abre": [texto for texto, _ in nucleo.abiertos],
        }


# Los hechos


def _cambiar_linea(abierto, pide):
    if pide["linea"] > len(abierto.lineas):
        raise ErrorGhost("este hecho está anotado en el texto: cámbialo en el Editor")
    edicion.cambiar(abierto.lineas, pide["accion"], pide)


def _anadir(abierto, pide):
    edicion.anadir(abierto.lineas, pide.get("escena"), pide.get("textos") or [pide["texto"]])


def _aprobar_escena(abierto, pide):
    desde, hasta = edicion.tramo(abierto.lineas, pide["escena"])
    abierto.lineas[desde:hasta] = map(sintaxis.sin_marca, abierto.lineas[desde:hasta])


def _tiempo(abierto, pide):
    edicion.cambiar_tiempo(abierto.lineas, pide)


def _fecha(abierto, pide):
    abierto.prosa = edicion.cambiar_fecha(abierto.texto, abierto.lineas, abierto.prosa, pide)


# El texto y las escenas


def _prosa(abierto, pide):
    for ident, texto in partes.partir(abierto.prosa or ""):
        if ident == pide.get("escena") and ("[[" in texto or re.search(r"(?m)^\s*::", texto)):
            raise ErrorGhost("esta escena tiene anotaciones en el texto: edítala en el Editor")
    abierto.prosa = organizador.cambiar_prosa(abierto.prosa, pide)


def _rellenar(abierto, pide):
    """El autor dice lo que va en un hueco, [número de contrato]: se pone en el texto y pasa a ser un dato suyo."""
    hueco, valor = f"[{pide['hueco']}]", sintaxis.limpio(pide["valor"])
    if not valor:
        raise ErrorGhost("escribe lo que va en el hueco")
    de_quien_firma = any(hueco in linea for linea in abierto.lineas if linea.startswith("firmante "))
    if hueco not in (abierto.prosa or "") and not de_quien_firma:
        raise ErrorGhost(f"el hueco {hueco} ya no está en el texto")
    abierto.prosa = _con_lo_suyo(abierto.prosa or "", hueco, valor)
    abierto.lineas = [_con_lo_suyo(linea, hueco, valor) for linea in abierto.lineas]  # y donde lo repita un dato suyo
    if de_quien_firma:
        return
    edicion.anadir(abierto.lineas, None, [f'dato "{sintaxis.limpio(pide["hueco"])}: {valor}"'])


def _con_lo_suyo(texto, hueco, valor):
    """«antes de [fecha]» con «el 30 de abril»: «antes del 30 de abril»."""
    if valor.startswith("el "):
        texto = re.sub(rf"\b([Dd]e|[Aa]) {re.escape(hueco)}", lambda m: f"{m[1]}l{valor[2:]}", texto)
    return texto.replace(hueco, valor)


def _organizar(abierto, pide):
    abierto.lineas, abierto.prosa = organizador.organizar(abierto.lineas, abierto.prosa, pide)


def _partir(abierto, pide):
    """Una escena nueva empieza donde está el cursor del Editor."""
    prosa, cursor = abierto.prosa, pide["en"]
    if prosa is None or prosa != pide["md"]:
        raise ErrorGhost("el texto ha cambiado; vuelve a intentarlo")
    tramo = next((t for t in partes.tramos(prosa) if t[1] <= cursor <= t[2]), None)
    if tramo is None:
        raise ErrorGhost("pon el cursor dentro del texto de una escena")
    escena, desde, hasta = tramo
    antes, despues = prosa[desde:cursor].strip(), prosa[cursor:hasta].strip()
    if not antes or not despues:
        raise ErrorGhost("pon el cursor donde empieza lo que irá en la escena nueva, no al principio ni al final")
    _organizar(abierto, {**pide, "escena": escena, "antes": antes, "despues": despues})


ACCIONES = {
    "aprobar": _cambiar_linea,
    "rechazar": _cambiar_linea,
    "editar": _cambiar_linea,
    "anadir": _anadir,
    "aprobar_escena": _aprobar_escena,
    "tiempo": _tiempo,
    "fecha": _fecha,
    "prosa": _prosa,
    "partir": _partir,
    "rellenar": _rellenar,
    "escena": _organizar,
    "organizar": _organizar,
    "borrar_escena": _organizar,
    "capitulo": _organizar,
    "nuevo_capitulo": _organizar,
}
CAMBIAN_EL_TEXTO = {"prosa", "partir", "rellenar", *organizador.ACCIONES}
ESCENAS_DE_MAS = {"escena": 1, "partir": 1, "borrar_escena": -1}
