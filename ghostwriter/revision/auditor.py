"""Compara el texto con sus anotaciones: ¿cuenta lo que dice que cuenta?"""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas, leer_escenas
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import frases, horas, sintaxis
from ghostwriter.manuscrito import anotaciones
from ghostwriter.manuscrito import prosa as leida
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
SIN_ANOTAR, SE_ADELANTA = "sin anotar", "se adelanta"
CAMBIA, FUERA, NO_ESTA, A_DESHORA = "detalle", "objeto que no está", "no está", "hora"
HACE_ALGO = r"(?: y \w+)? (?:(?:no|se|le|la|lo|les|los|las) )*(?:\w+ó|dijo|puso|hizo|vino|trajo|tuvo)\b"
OTRA_COSA = AHI_ESTA = 0.75
FRASES_POR_DETALLE = 4
LO_CUENTA = 0.75  # probabilidad a partir de la cual se da por contado
RAIZ = 4  # letras: «apagó» y «apagado» son lo mismo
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
        if segunda_opinion.lo_cuenta(prosa, frases.de_linea(hecho, historia), modelo) < LO_CUENTA:
            continue
        motivo = (
            f"El texto parece contar «{hecho}» ({frases.de_linea(hecho)}) y no está anotado: "
            "anótalo pegado a la frase, o descártalo si no es así"
        )
        hallazgos.append({"tipo": SIN_ANOTAR, "cita": cita.rstrip('"'), "motivo": motivo})
    return hallazgos


def repasar_omisiones(lectura, _ident, texto, _historia, lineas, sabian=(), *_):
    """Las que ya se vieron en la versión anterior y siguen en esta, si no se han anotado. Leer la escena entera es lo que más
    tarda, y al pulir unas frases no se cuentan cosas nuevas. `lectura`: {"hallazgos"}, los de entonces."""
    en_una_linea = " ".join(anotaciones.limpiar(texto).split())
    anotado = _Anotado([_piezas(linea) for linea, _ in lineas], sabian)
    return [
        uno
        for uno in lectura["hallazgos"]
        if (falta := por_anotar(uno)) and not anotado.sobra(_piezas(falta)) and citas.citada(uno["cita"], en_una_linea)
    ]


def por_anotar(hallazgo):
    """La anotación que falta, si es lo que señala: de «El texto parece contar «revela Ana robo a Luis»…», la línea."""
    return hallazgo["motivo"].partition("«")[2].partition("»")[0] if hallazgo["tipo"] == SIN_ANOTAR else ""


def auditar_adelantos(texto, historia, lineas, sabidos, ya_dicho=(), modelo=MODELO):
    """Los secretos que la prosa ya cuenta y el lector no tiene que saber todavía: quien escribe conoce el libro entero, y se le escapa.
    `sabidos`: los que ya sabía al empezar la escena. `ya_dicho`: otros hallazgos, para no señalar lo mismo dos veces."""
    prosa = anotaciones.limpiar(texto).strip()
    tocan = [linea for linea, _ in lineas] + [uno["motivo"].partition("«")[2].partition("»")[0] for uno in ya_dicho]
    tocan = {pieza for linea in tocan for pieza in _piezas(linea)}
    se_sabe = [que for secreto, que in historia.secretos.items() if secreto in sabidos or secreto in tocan]
    hallazgos = []

    def lo_cuenta(texto, que):
        return segunda_opinion.lo_cuenta(texto, que, modelo) >= LO_CUENTA

    for que in historia.secretos.values():
        if not prosa or que in se_sabe or not lo_cuenta(prosa, que):
            continue
        if se_sabe and segunda_opinion.se_deduce(que, ". ".join(se_sabe), modelo) >= LO_CUENTA:
            continue
        motivo = f"El texto ya cuenta «{que}», y el lector no lo sabe todavía: quítalo de aquí, o anótalo si querías contarlo ya"
        dicen = [frase for frase in leida.frases(prosa) if _raices(frase) & _raices(que) and lo_cuenta(frase, que)]
        hallazgos += [{"tipo": SE_ADELANTA, "cita": frase, "motivo": motivo} for frase in dicen or [""]]
    return hallazgos


def auditar_detalles(texto, historia, modelo):
    """Los detalles que el .ghost deja fijados con `dato`, dichos de otra manera: la cicatriz que cambia de mano. Lo tiene que mirar
    el que sabe: el de 8B ve un choque en casi todo. Si no hay ninguno (`modelo` es None), no se mira."""
    hallazgos = []
    if not modelo:
        return hallazgos
    dichas = leida.frases(anotaciones.limpiar(texto))
    for verbo, de, que, es, _ in historia.datos:
        # solo las frases que hablan de eso: preguntar por todas sería tardar y ver choques donde no los hay
        tocan = [frase for frase in dichas if _raices(frase) & (_raices(que) - _raices(de))] if verbo == "dato" else []
        for frase in tocan[:FRASES_POR_DETALLE]:
            if segunda_opinion.dice_otra_cosa(frase, f"{de}, {que}: {es}", modelo) >= OTRA_COSA:
                motivo = f"Ya está dicho que «{de}, {que}: {es}», y aquí es de otra manera"
                hallazgos.append({"tipo": CAMBIA, "cita": frase, "motivo": motivo})
    return hallazgos


def auditar_la_hora(texto, hora):
    """La luz que no es de esa hora. Sin IA, y solo en lo que cuenta el narrador."""
    hallazgos = []
    for frase, narrada in leida.lo_que_narra(texto):
        if luz := horas.otra_luz(narrada, hora):
            motivo = f"La escena es a las {hora}, {horas.momento(hora)}: «{luz}» no puede ser"
            hallazgos.append({"tipo": A_DESHORA, "cita": frase, "motivo": motivo})
    return hallazgos


def auditar_ausentes(texto, ausentes):
    """Quien hace algo sin estar en la escena: «Damián sacó los papeles», y Damián no está. Sin IA, y solo si es él quien empieza la
    frase: recordarlo o nombrarlo sí se puede."""
    hallazgos = []
    for frase, narrada in leida.lo_que_narra(texto):
        if quien := next((uno for uno in ausentes if re.match(rf"{re.escape(uno)}{HACE_ALGO}", narrada)), None):
            motivo = (
                f"{quien} no está en la escena, y aquí hace algo: se puede hablar de él o recordarlo, pero no verlo"
            )
            hallazgos.append({"tipo": NO_ESTA, "cita": frase, "motivo": motivo})
    return hallazgos


def auditar_objetos(texto, no_estan, modelo):
    """Lo que lleva otro o se quedó en otro sitio, y aun así sale en la escena. `no_estan`: {objeto: por qué}. Hablar de él se
    puede: por eso solo se miran las frases del narrador, y se pregunta al que sabe si el objeto está delante."""
    hallazgos = []
    if not (modelo and no_estan):
        return hallazgos
    dichas = leida.lo_que_narra(texto)  # [(frase, lo narrado)]
    for objeto, por_que in no_estan.items():
        tocan = [frase for frase, narrada in dichas if _raices(objeto) and _raices(objeto) <= _raices(narrada)]
        for frase in tocan[:FRASES_POR_DETALLE]:
            if segunda_opinion.esta_delante(objeto, frase, modelo) >= AHI_ESTA:
                motivo = f"«{objeto}» {por_que}: aquí se puede hablar de él, pero no tenerlo"
                hallazgos.append({"tipo": FUERA, "objeto": objeto, "cita": frase, "motivo": motivo})
    return hallazgos


def _raices(texto):
    """Con qué empiezan sus palabras: una frase que no comparte ninguna con lo que se busca, suelta, no lo cuenta."""
    return {palabra[:RAIZ] for palabra in citas.palabras(texto) if len(palabra) >= RAIZ}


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
