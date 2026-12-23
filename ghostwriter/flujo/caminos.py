"""Por dónde podría ir la historia desde cada escena.

Un camino es un diccionario: su pregunta («¿Y si…?»), las líneas que quitaría y pondría, y lo que diría el núcleo. Hay
cuatro clases (giro, secreto, regla y pregunta), cada una con su función, y las ideas de la IA local."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from ghostwriter.flujo import enlaces, redaccion
from ghostwriter.flujo.ensayo import Ensayo, toca
from ghostwriter.grafo import tiempo
from ghostwriter.lenguaje import sintaxis

POR_ESCENA = 3  # secretos que se proponen contar, como mucho, en cada escena
SALTOS = {"corto": 1, "medio": 3, "largo": None}  # plazo de una idea -> a cuántas escenas vuelve a la historia


def caminos(nucleo, texto, escena, grafo):
    """Los caminos posibles desde una escena, del que más cambia la historia al que menos."""
    ensayo = Ensayo(nucleo, texto)
    todos = [
        *_de_giros(ensayo, escena),
        *_de_secretos(ensayo, escena, grafo),
        *_de_reglas(ensayo, escena),
        *_de_preguntas(ensayo, escena),
    ]
    puesto = {ident: i for i, ident in enumerate(enlaces.lectura(nucleo))}
    por_texto = {}
    for camino in sorted(todos, key=lambda camino: -camino["peso"]):
        camino["toca"].sort(key=lambda t: puesto.get(t["escena"], -1))
        por_texto.setdefault(camino["texto"], camino)
    return list(por_texto.values())


def _id(tipo, *partes):
    return tipo + "-" + hashlib.sha256(json.dumps(partes, ensure_ascii=False).encode()).hexdigest()[:12]


# Giros: ¿y si no pasa lo que pasa?


def _de_giros(ensayo, escena):
    nucleo = ensayo.nucleo
    for paso in enlaces.pasos(nucleo):
        pregunta = _si_no(nucleo, paso) if paso.escena == escena else None
        if not pregunta:
            continue
        texto, contrario = pregunta
        camino = ensayo.probar(
            {"id": _id("no", escena, paso.verbo, paso.args), "clase": "giro", "escena": escena, "texto": texto},
            quita=[paso.hecho.linea],
            pone=[contrario] if contrario else [],
        )
        if not camino:
            continue
        if paso.verbo == "muere":
            sigue = escena != nucleo.cronologia[-1]
            camino["nota"] = f"{paso.args[0]} podría volver a salir desde aquí." if sigue else ""
            camino["peso"] += 4
        elif not (camino["toca"] or camino["aqui"] or camino["arregla"]):
            continue  # si nada depende de ello, no es un giro
        elif paso.verbo in ("descubre", "revela", "evita"):
            camino["peso"] += 1
        yield camino


SI_NO = {
    "muere": lambda args, _: f"{args[0]} no muere?",
    "destruye": lambda args, _: f"no se destruye «{args[0]}»?",
    "descubre": lambda args, secretos: f"{args[0]} no se entera aquí de que {_secreto(args, secretos)}?",
    "revela": lambda args, secretos: (
        f"{args[0]} no le cuenta a {sintaxis.con_y(args[2:])} que {_secreto(args, secretos)}?"
    ),
    "da": lambda args, _: f"{args[0]} no le da «{args[1]}» a {args[3]}?",
}


def _secreto(args, secretos):
    return redaccion.baja(secretos.get(args[1], args[1]))


def _si_no(nucleo, paso):
    """(la pregunta de un giro escrito, el hecho contrario si lo hay), o None si no es un giro."""
    historia, args = nucleo.historia, paso.args
    if paso.verbo in SI_NO:
        return "¿Y si " + SI_NO[paso.verbo](args, historia.secretos), None
    if paso.verbo not in ("ocurre", "evita"):
        return None
    suceso = historia.posibles[args[0]]
    quien = f" ({args[1]})" if len(args) > 1 and args[1] not in suceso else ""
    suceso = redaccion.baja(suceso)
    if paso.verbo == "ocurre":
        return f"¿Y si no llega a pasar que {suceso}{quien}?", None
    activos = nucleo.momentos[nucleo.cronologia.index(paso.escena)]["activos"]
    if any(activo["suceso"] == args[0] for activo in activos):  # evitarlo era acabar con ello
        return f"¿Y si sigue siendo así: {suceso}{quien}?", None
    return f"¿Y si al final pasa: {suceso}{quien}?", "ocurre " + " ".join(map(redaccion.nombre, args[:2]))


# Secretos: alguien lo sabe, otro que está delante no, ¿y si se lo cuenta?


@dataclass
class _Confidencia:
    quien: str
    a_quien: str
    secreto: str
    luego: list  # las escenas donde el otro se entera de todas formas
    peso: int  # cuánto pide la historia que se lo cuente


def _de_secretos(ensayo, escena, grafo):
    nucleo = ensayo.nucleo
    vistos = set()
    for posible in sorted(_confidencias(nucleo, escena, grafo), key=lambda posible: -posible.peso):
        quien, a_quien, secreto = posible.quien, posible.a_quien, posible.secreto
        if (a_quien, secreto) in vistos:  # basta con que se lo cuente uno
            continue
        if len(vistos) == POR_ESCENA:
            return
        vistos.add((a_quien, secreto))
        camino = ensayo.probar(
            {
                "id": _id("cuenta", escena, quien, a_quien, secreto),
                "clase": "secreto",
                "escena": escena,
                "texto": f"¿Y si {quien} le cuenta a {a_quien} que {redaccion.baja(nucleo.historia.secretos[secreto])}?",
                "tema": f"{a_quien}·{secreto}",
            },
            pone=[f"revela {redaccion.nombre(quien)} {redaccion.nombre(secreto)} a {redaccion.nombre(a_quien)}"],
        )
        if camino:
            camino["peso"] += posible.peso
            _estropea(nucleo, camino, posible)
            yield camino


def _confidencias(nucleo, escena, grafo):
    """Lo que alguien podría contarle a otro en esta escena y vendría a cuento."""
    situacion, presentes = nucleo.situacion.get(escena, {}), nucleo.historia.escenas[escena].presentes
    vivos = [personaje for personaje in presentes if not situacion.get(personaje, {}).get("muerto")]
    sabe, tientan = _sabido_en(nucleo, escena, grafo)
    for secreto in nucleo.historia.secretos:
        for quien in vivos:
            if secreto not in sabe.get(quien, ()):
                continue
            for a_quien in vivos:
                if a_quien == quien or nucleo.es(quien, a_quien) or secreto in sabe.get(a_quien, ()):
                    continue
                luego = _se_entera_luego(nucleo, escena, a_quien, secreto)
                peso = 3 * _enganado(nucleo, escena, a_quien, secreto) + 2 * bool(luego)
                peso += 3 * (secreto in tientan) + 3 * _trata_de(nucleo, secreto, a_quien)
                if peso:
                    es_su_nombre = nucleo.uno.get(quien, quien) == quien
                    yield _Confidencia(quien, a_quien, secreto, luego, peso + es_su_nombre)


def _sabido_en(nucleo, escena, grafo):
    """({personaje: lo que sabe al acabar la escena}, los secretos de los que alguien está a punto de hablar)"""
    sabe = {personaje: set(secretos) for personaje, secretos in tiempo.saber_antes(grafo, escena).items()}
    tientan = set()
    for verbo, personaje, secreto, oyentes, _ in nucleo.historia.escenas[escena].saberes:
        for quien in [*oyentes, *([personaje] if verbo == "descubre" else [])]:
            sabe.setdefault(quien, set()).add(secreto)
        if verbo in ("menciona", "soliloquio", "aparte"):
            tientan.add(secreto)
    return sabe, tientan


def _despues_de(nucleo, escena):
    return nucleo.cronologia[nucleo.cronologia.index(escena) + 1 :]


def _se_entera_luego(nucleo, escena, personaje, secreto):
    return [
        ident
        for ident in _despues_de(nucleo, escena)
        for verbo, quien, que, oyentes, _ in nucleo.historia.escenas[ident].saberes
        if que == secreto and (verbo == "descubre" and quien == personaje or personaje in oyentes)
    ]


def _enganado(nucleo, escena, personaje, secreto):
    """¿Le han contado ya otra versión?"""
    despues = _despues_de(nucleo, escena)
    return any(v["secreto"] == secreto and personaje in v["a"] and v["escena"] not in despues for v in nucleo.versiones)


def _trata_de(nucleo, secreto, personaje):
    return bool(re.search(rf"\b{re.escape(personaje)}\b", nucleo.historia.secretos[secreto]))


def _estropea(nucleo, camino, confidencia):
    """Lo que dejaría de tener sentido más adelante, aunque el núcleo no lo diga."""
    a_quien, secreto = confidencia.a_quien, confidencia.secreto
    if confidencia.luego and all(t["escena"] != confidencia.luego[0] for t in camino["toca"]):
        toca(camino, confidencia.luego[0], f"{a_quien} ya lo sabría: esa sorpresa se pierde o hay que cambiarla")
    for version in nucleo.versiones:
        enganaba = version["secreto"] == secreto and a_quien in version["a"]
        if enganaba and version["escena"] in _despues_de(nucleo, camino["escena"]):
            toca(camino, version["escena"], f"{version['quien']} ya no podría engañar a {a_quien}")


# Reglas: lo que deberían traer y no pasa nunca


def _de_reglas(ensayo, escena):
    nucleo, historia = ensayo.nucleo, ensayo.nucleo.historia
    puesto = nucleo.cronologia.index(escena)
    antes, ahora = (nucleo.momentos[i]["predicciones"] for i in (puesto, puesto + 1))
    anunciado = {(p["suceso"], p["quien"]) for p in antes}
    pasa = {args[0] for verbo, args, _, _ in historia.sucesos if verbo in ("ocurre", "evita")}
    for p in ahora:
        suceso, quien = p["suceso"], p["quien"]
        if (suceso, quien) in anunciado or suceso in pasa:
            continue
        texto = f"{'Debería' if p['seguro'] else 'Podría'} pasar: {redaccion.baja(historia.posibles[suceso])}"
        camino = ensayo.probar(
            {
                "id": _id("regla", escena, suceso, quien),
                "clase": "regla",
                "escena": escena,
                "texto": texto + (f" ({quien})" if quien else ""),
            },
            pone=[f"ocurre {redaccion.nombre(suceso)}" + (f" {redaccion.nombre(quien)}" if quien else "")],
        )
        if camino:
            camino["peso"] += 6 if p["seguro"] else 4
            yield camino


# Preguntas: al acabar el libro, lo que se quedó sin responder


def _de_preguntas(ensayo, escena):
    historia = ensayo.nucleo.historia
    if escena != enlaces.lectura(ensayo.nucleo)[-1]:
        return
    for hilo, pasos in enlaces.entre_escenas(ensayo.nucleo).hilos.items():
        if ("hilo", hilo) in historia.abiertos or any(verbo == "cierra" for verbo, _ in pasos):
            continue
        camino = ensayo.probar(
            {
                "id": _id("responde", hilo),
                "clase": "pregunta",
                "escena": escena,
                "hilo": hilo,
                "texto": f"Responder antes de acabar: {historia.hilos[hilo]}",
            },
            pone=[f"cierra {redaccion.nombre(hilo)}"],
        )
        if camino:
            camino["peso"] += 8
            yield camino


# Las ideas de la IA local


def de_ia(futuros, ids):
    """Las ideas que ya dio, como caminos: cada plazo vuelve a la historia más o menos lejos."""
    salida = []
    for escena, guardado in futuros.items():
        if escena not in ids:
            continue
        for plazo, salto in SALTOS.items():
            vuelve = ids[ids.index(escena) + salto :][:1] if salto else []
            for idea in guardado["plazos"].get(plazo, []):
                salida.append(
                    {
                        "id": _id("ia", escena, plazo, idea["que"]),
                        "clase": "ia",
                        "escena": escena,
                        "texto": idea["que"],
                        "plazo": plazo,
                        "peso": idea["peso"],
                        "vieja": guardado.get("vieja", False),
                        "idea": idea,
                        "vuelve": vuelve[0] if vuelve else None,
                    }
                )
    return salida
