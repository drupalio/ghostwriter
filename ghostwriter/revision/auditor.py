"""Compara el texto con sus anotaciones: ¿cuenta lo que dice que cuenta?"""

from __future__ import annotations

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas, leer_escenas
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import frases, sintaxis
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision import segunda_opinion

AUDITABLES = {
    "edad",
    "descubre",
    "revela",
    "menciona",
    "soliloquio",
    "aparte",
    "muere",
    "sufre",
    "sana",
    "coge",
    "usa",
    "da",
    "deja",
    "destruye",
    "muestra",
    "ocurre",
    "evita",
    "presenta",
    "version",
    "mismo",
}
# De lo que el texto cuenta y nadie anotó, lo que merece un aviso
DE_SABER = ("descubre", "revela", "menciona")
AUDITOR = """Eres un auditor. Te dan UNA escena de una novela y una lista de hechos que su autor dice que la escena
cuenta. Para cada hecho decides, solo con el texto de la escena:
- "lo cuenta": la escena lo dice o lo muestra, aunque sea con otras palabras. «cita» copia LETRA POR LETRA la frase
  de la escena que lo prueba.
- "lo contradice": la escena dice lo contrario. «cita» copia la frase que lo contradice.
- "no lo cuenta": no hay nada en la escena que lo diga. «cita» vacía.
Sé justo: un hecho contado de forma indirecta («se le cayó la cuchara cuando lo oyó») sí lo cuenta. Responde en español."""


def auditar_anotaciones(texto, lineas, modelo=MODELO, historia=None):
    """Las anotaciones que la prosa no cuenta, o contradice. lineas: [(texto .ghost, línea)]. Devuelve hallazgos."""
    prosa = anotaciones.limpiar(texto).strip()
    hechos = [(hecho, linea) for hecho, linea in lineas if hecho.split()[0] in AUDITABLES]
    if not hechos or not prosa:
        return []
    dichos = [frases.de_linea(hecho, historia) for hecho, _ in hechos]
    lista = "\n".join(f"{n}. {dicho}" for n, dicho in enumerate(dichos, 1))
    veredictos = ollama.pedir(AUDITOR, f"ESCENA\n\n{prosa}\n\nHECHOS\n{lista}", _esquema(len(hechos)), modelo)
    hallazgos, en_una_linea = [], " ".join(prosa.split())
    for respuesta in veredictos["hechos"]:
        n, veredicto = respuesta["n"], respuesta["veredicto"]
        if not 1 <= n <= len(hechos) or veredicto == "lo cuenta":
            continue
        cita = citas.citada(respuesta["cita"], en_una_linea)
        if veredicto == "lo contradice" and not cita:
            continue  # sin prueba, no se acusa
        if segunda_opinion.lo_cuenta(prosa, dichos[n - 1], modelo) > 0.3:
            continue  # en la segunda opinión no está claro que falte: no se acusa
        hecho, linea = hechos[n - 1]
        que = "dice lo contrario" if veredicto == "lo contradice" else "no lo cuenta"
        motivo = f"La anotación «{hecho}» ({frases.de_linea(hecho)}): el texto {que}: cambia el texto o la anotación"
        hallazgos.append({"tipo": "auditor", "motivo": motivo, "cita": cita or "", "linea": linea})
    return hallazgos


def _esquema(cuantos):
    veredicto = esquemas.uno_de(["lo cuenta", "lo contradice", "no lo cuenta"])
    hecho = esquemas.obj(n={"type": "integer"}, veredicto=veredicto, cita=TXT)
    return esquemas.obj(hechos=esquemas.lista(hecho, cuantos))


def auditar_omisiones(ident, texto, historia, lineas, sabian=(), modelo=MODELO):
    """Lo que la prosa cuenta y nadie anotó: quién se entera de qué, qué edad tiene alguien. Lo que no se anota no se
    comprueba. «sabian»: (personaje, secreto) que ya se sabían al empezar la escena."""
    prosa = anotaciones.limpiar(texto).strip()
    if not (historia.personajes and prosa):
        return []
    _, propuestas, _ = leer_escenas.leer_escena(ident, prosa, historia, modelo, False)
    anotado = _Anotado([_piezas(linea) for linea, _ in lineas], sabian)
    hallazgos = []
    for propuesta in propuestas:
        hecho, _, cita = propuesta.partition(' | "')
        if anotado.sobra(_piezas(hecho)):
            continue
        if segunda_opinion.lo_cuenta(prosa, frases.de_linea(hecho, historia), modelo) < 0.75:
            continue
        motivo = (
            f"El texto parece contar «{hecho}» ({frases.de_linea(hecho)}) y no está anotado: "
            "anótalo pegado a la frase, o descártalo si no es así"
        )
        hallazgos.append({"tipo": "sin anotar", "cita": cita.rstrip('"'), "motivo": motivo})
    return hallazgos


def _piezas(linea):
    return [pieza[0] for pieza in sintaxis.trocear(linea)]


class _Anotado:
    """Lo que ya dicen las anotaciones de una escena, y quién sabe cada secreto contándolas."""

    def __init__(self, lineas, sabian):
        self.hechos = {tuple(piezas[:3]) for piezas in lineas}
        self.saben = set(sabian)
        for verbo, *args in lineas:
            if len(args) < 2:
                continue
            quien, secreto = args[:2]
            if verbo == "version":  # quien la cuenta y quien la oye: no es que se enteren de la verdad
                self.saben |= {(uno, secreto) for uno in (quien, *args[4:])}
                self.hechos.add(("revela", quien, secreto))
            elif verbo in (*DE_SABER, "soliloquio", "aparte"):
                self.saben.add((quien, secreto))
                if verbo == "revela" and args[2:3] == ["a"]:
                    self.saben |= {(oyente, secreto) for oyente in args[3:]}

    def sobra(self, piezas):
        """¿No hace falta avisar de este hecho? Porque ya está anotado, no dice nada nuevo o no se audita."""
        verbo, *args = piezas
        if verbo not in (*DE_SABER, "edad") or tuple(piezas[:3]) in self.hechos:
            return True
        if verbo == "edad":
            return False
        quien, secreto, *resto = args
        oyentes = resto[1:]  # detrás de «a»
        if verbo == "revela":
            return bool(oyentes) and all((oyente, secreto) in self.saben for oyente in oyentes)
        return (quien, secreto) in self.saben
