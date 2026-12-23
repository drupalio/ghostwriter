"""La revisión con IA: un auditor que compara las anotaciones con lo que cuenta la prosa, y un crítico que marca lo
que un editor marcaría. Los dos usan un modelo local (Ollama) distinto del que escribe, y sus hallazgos llevan una cita
literal de la escena: si la cita no está en el texto, el hallazgo se tira.

Nada de esto decide si el libro compila: eso es del núcleo. Lo que digan queda abierto hasta que se reescribe la escena
o se descarta con un motivo.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import anotaciones
import estilo
import extraer
import ghostwriter as g
import interfaz

# El modelo que audita y critica: local, y distinto del que escribe. Se cambia con GHOSTWRITER_REVISOR.
REVISOR = os.environ.get("GHOSTWRITER_REVISOR", extraer.MODELO)

# Lo que el auditor puede comprobar leyendo una escena. El resto (cuándo, el plan, el lector) no se lee en una frase.
# Lo que se interpreta (cuánto quiere uno a otro, qué siente) no se audita: el texto lo sugiere, no lo dice. Tampoco
# el lugar: «Casa» o «Piso» son nombres del autor, y la escena dice «subió el café», no «Casa».
AUDITABLES = {"edad", "descubre", "revela", "menciona", "soliloquio", "aparte", "muere", "sufre", "sana", "coge",
              "usa", "da", "deja", "destruye", "muestra", "ocurre", "evita", "presenta", "version", "mismo"}

AUDITOR = """Eres un auditor. Te dan UNA escena de una novela y una lista de hechos que su autor dice que la escena
cuenta. Para cada hecho decides, solo con el texto de la escena:
- "lo cuenta": la escena lo dice o lo muestra, aunque sea con otras palabras. «cita» copia LETRA POR LETRA la frase
  de la escena que lo prueba.
- "lo contradice": la escena dice lo contrario. «cita» copia la frase que lo contradice.
- "no lo cuenta": no hay nada en la escena que lo diga. «cita» vacía.
Sé justo: un hecho contado de forma indirecta («se le cayó la cuchara cuando lo oyó») sí lo cuenta. Responde en español."""

CRITICO = """Eres un editor literario exigente. Lees UNA escena de una novela y marcas solo problemas claros, de los que
un editor marcaría en rojo. Tipos:
- "dice en vez de mostrar": el narrador nombra una emoción o un rasgo («estaba furiosa», «era muy generoso») donde
  bastaría un gesto, una acción o un detalle.
- "explica de más": se explica lo que la escena ya ha mostrado, o lo que el lector ya sabe.
- "diálogo artificial": alguien dice algo que nadie diría así, o le cuenta al otro lo que los dos ya saben.
- "imagen gastada": una comparación o metáfora de manual.
- "final que resume": la escena acaba con una reflexión o una moraleja en vez de con una acción o una imagen.
- "relleno": frases que no aportan nada a la escena.
Cada problema lleva «cita»: el trozo exacto, copiado LETRA POR LETRA de la escena (una frase o menos); «por_que», en
una frase; y «propuesta», cómo arreglarlo sin escribirlo por el autor. Pocos y seguros: si la escena está bien,
devuelve la lista vacía. Responde en español."""
VERIFICA = """Eres un editor literario con criterio y respeto por el estilo del autor. Te dan una escena y un fragmento
que alguien ha marcado como problema. Dices si de verdad es un problema que pedirías corregir, o si el fragmento
funciona bien así. Responde solo con la letra."""
TIPOS_CRITICA = ["dice en vez de mostrar", "explica de más", "diálogo artificial", "imagen gastada",
                 "final que resume", "relleno"]


def decir(linea, h=None):
    """Una línea .ghost en español corriente; con la historia, los secretos y lugares dicen qué son."""
    texto = interfaz.frase([p[0] for p in g.trocear(linea)])
    if h is not None:
        for s, que in h.secretos.items():
            texto = texto.replace(f"«{s}»", f"«{s}» ({que})")
        x = linea.split()
        if x[0] == "en" and len(x) > 1 and h.lugares.get(x[1]):
            texto += f" (que está en {h.lugares[x[1]]})"
    return texto


SEGUNDA = """Lees una escena de una novela y contestas a una pregunta sobre lo que cuenta, solo con el texto de la
escena. Responde solo con la letra."""


def _cierto(texto, afirmacion, modelo):
    """Probabilidad, según el modelo, de que la escena cuente la afirmación. Rotando las opciones, sin su primera
    respuesta: así un modelo pequeño se equivoca bastante menos."""
    return extraer.pesar(extraer.sondear(f"¿La escena cuenta o deja claro esto?: {afirmacion}",
                                         f"ESCENA:\n{anotaciones.limpiar(texto).strip()}",
                                         ["sí, lo cuenta o lo deja claro", "no, la escena no lo cuenta"],
                                         modelo, SEGUNDA), 1)[0]


def _plano(texto):
    return " ".join(anotaciones.limpiar(texto).split())


def auditar_anotaciones(texto, lineas, modelo=extraer.MODELO, h=None):
    """¿Cuenta la prosa lo que dicen sus anotaciones? lineas: [(texto .ghost, línea)]. Devuelve hallazgos."""
    plano = _plano(texto)
    hechos = [(t, l) for t, l in lineas if t.split()[0] in AUDITABLES]
    if not hechos or not plano:
        return []
    lista = "\n".join(f"{k}. {decir(t, h)}" for k, (t, _) in enumerate(hechos, 1))
    esquema = extraer.obj(hechos={**extraer.lista(extraer.obj(
        n={"type": "integer"}, veredicto=extraer.uno_de(["lo cuenta", "lo contradice", "no lo cuenta"]),
        cita=extraer.TXT)), "maxItems": len(hechos)})
    r = extraer.pedir(AUDITOR, f"ESCENA\n\n{anotaciones.limpiar(texto).strip()}\n\nHECHOS\n{lista}", esquema, modelo)
    salida = []
    for x in r["hechos"]:
        if not 1 <= x["n"] <= len(hechos) or x["veredicto"] == "lo cuenta":
            continue
        t, linea = hechos[x["n"] - 1]
        cita = extraer._citada(x["cita"], plano)
        if x["veredicto"] == "lo contradice" and not cita:
            continue  # sin prueba, no se acusa
        if _cierto(texto, decir(t, h), modelo) > 0.3:
            continue  # en la segunda opinión no está claro que falte: no se acusa
        motivo = (f"La anotación «{t}» ({decir(t)}): el texto "
                  + ("dice lo contrario" if x["veredicto"] == "lo contradice" else "no lo cuenta")
                  + ": cambia el texto o la anotación")
        salida.append({"tipo": "auditor", "motivo": motivo, "cita": cita or "", "linea": linea})
    return salida


def auditar_omisiones(ident, texto, h, lineas, sabian=(), modelo=extraer.MODELO):
    """Lo que la prosa cuenta y nadie anotó: quién se entera de qué, qué edad tiene alguien, dónde pasa. Lo que no se
    anota no se comprueba. «sabian»: (personaje, secreto) que ya se sabían al empezar la escena."""
    if not (h.personajes and anotaciones.limpiar(texto).strip()):
        return []
    _, propuestas, _ = extraer.leer_escena(ident, anotaciones.limpiar(texto).strip(), h, modelo, False)
    tiene = {" ".join(t.split()[:3]) for t, _ in lineas}
    sabidos = set(sabian)
    for t, _ in lineas:
        x = [p[0] for p in g.trocear(t)]
        if x[0] == "version" and len(x) > 2:  # quien la cuenta y quien la oye: no es que se enteren de la verdad
            sabidos |= {(o, x[2]) for o in [x[1], *x[5:]]}
            tiene.add(f"revela {x[1]} {x[2]}")
        if x[0] in ("descubre", "revela", "menciona", "soliloquio", "aparte") and len(x) > 2:
            sabidos.add((x[1], x[2]))
            if x[0] == "revela" and "a" in x[3:4]:
                sabidos |= {(o, x[2]) for o in x[4:]}
    salida = []
    for p in propuestas:
        hecho, _, cita = p.partition(' | "')
        partes = hecho.split()
        if partes[0] not in ("descubre", "revela", "menciona", "edad"):
            continue
        if " ".join(partes[:3]) in tiene or partes[0] == "en" and any(t.startswith("en ") for t, _ in lineas):
            continue
        if partes[0] in ("descubre", "menciona") and (partes[1], partes[2]) in sabidos:
            continue
        oyentes = hecho.replace(",", " ").split()[4:]
        if partes[0] == "revela" and oyentes and all((o, partes[2]) in sabidos for o in oyentes):
            continue
        if _cierto(texto, decir(hecho, h), modelo) < 0.75:
            continue
        salida.append({"tipo": "sin anotar", "cita": cita.rstrip('"'),
                       "motivo": f"El texto parece contar «{hecho}» ({decir(hecho)}) y no está anotado: "
                                 "anótalo pegado a la frase, o descártalo si no es así"})
    return salida


def criticar(texto, modelo=extraer.MODELO, umbral=0.6):
    plano = _plano(texto)
    if len(plano.split()) < 60:
        return []
    esquema = extraer.obj(problemas={**extraer.lista(extraer.obj(
        tipo=extraer.uno_de(TIPOS_CRITICA), cita=extraer.TXT, por_que=extraer.TXT, propuesta=extraer.TXT)),
        "maxItems": 5})
    r = extraer.pedir(CRITICO, anotaciones.limpiar(texto).strip(), esquema, modelo)
    salida, vistas = [], set()
    for x in r["problemas"]:
        cita = extraer._citada(x["cita"], plano)
        if not cita or len(cita.split()) < 3 or cita in vistas:
            continue  # sin cita literal, no hay problema que mirar
        vistas.add(cita)
        # Segunda opinión, con las probabilidades del modelo y no con su primera respuesta: un crítico local marca
        # de más, y lo que no supera esto es ruido.
        pesos = extraer.pesar(extraer.sondear(
            f"Fragmento marcado: «{cita}»\nProblema señalado: {x['tipo']}: {extraer.limpio(x['por_que'])}\n"
            "¿Es un problema real que pedirías corregir?",
            f"ESCENA:\n{anotaciones.limpiar(texto).strip()}",
            ["sí, es un problema real", "no, el fragmento funciona bien así"], modelo, VERIFICA), 1)
        if pesos[0] < umbral:
            continue
        salida.append({"tipo": x["tipo"], "cita": cita,
                       "motivo": f"{x['tipo'][:1].upper()}{x['tipo'][1:]}: {extraer.limpio(x['por_que'])} "
                                 f"Propuesta: {extraer.limpio(x['propuesta'])}"})
    return salida


# ------------------------------------------------------------ lo abierto, guardado junto a la historia

def huella(texto):
    return hashlib.sha1(" ".join(str(texto).split()).encode()).hexdigest()[:8]


def _ruta(carpeta, proyecto):
    return Path(carpeta) / ".ghostwriter" / f"{proyecto}.revision.json"


def leer(carpeta, proyecto):
    r = _ruta(carpeta, proyecto)
    datos = json.loads(r.read_text(encoding="utf-8")) if r.is_file() else {}
    return {"descartadas": datos.get("descartadas", {}), "ia": datos.get("ia", {})}


def guardar(carpeta, proyecto, datos):
    r = _ruta(carpeta, proyecto)
    r.parent.mkdir(exist_ok=True)
    interfaz.escribir(r, json.dumps(datos, ensure_ascii=False, indent=1))


def nombres(h):
    return [*h.personajes, *h.lugares, *h.objetos]


def con_id(hallazgo, escena):
    clave = f"{hallazgo['tipo']}|{escena}|{hallazgo['motivo'].split(':')[0]}|{hallazgo.get('cita', '')}"
    return {"id": f"{escena}-{huella(clave)}", "escena": escena, **hallazgo}


def abiertos(carpeta, proyecto, h, prosas, escena=None):
    """Lo abierto: estilo de cada escena escrita, ecos del libro, y lo que dijeron auditor y crítico de la versión
    actual de cada escena; menos lo descartado con motivo. Y qué escenas están sin revisar con IA (o cambiaron)."""
    datos = leer(carpeta, proyecto)
    propios = nombres(h)
    libro = "\n\n".join(prosas.values())
    salida, sin_revisar = [], []
    for ident, prosa in prosas.items():
        if escena is not None and ident != escena:
            continue
        hallados, _ = estilo.revisar(prosa, propios, libro)
        salida += [con_id(x, ident) for x in hallados]
        ia = datos["ia"].get(ident)
        if ia and ia.get("huella") == huella(prosa):
            salida += [con_id(x, ident) for x in ia["hallazgos"]]
        else:
            sin_revisar.append(ident)
    if escena is None:
        for e in estilo.ecos(prosas, propios):
            salida.append({"id": f"libro-{huella(e['motivo'])}", "escena": None, **e})
    return [x for x in salida if x["id"] not in datos["descartadas"]], sin_revisar


def revisar_escena(carpeta, proyecto, n, origen, escena, prosa, modelo=None):
    """Pasa el auditor y el crítico por una escena y guarda lo que digan. Devuelve lo que no pudo terminar."""
    modelo = modelo or REVISOR
    extraer.comprobar_ia(modelo)
    e = n.h.escenas[escena]
    lineas = [(f.texto, origen.get(f.linea, f.linea)) for _, _, f in e.lineas]
    sabian = {(p, s) for p, _, _, ss in n.estado(escena) for s in ss}
    hallados, fallos = [], []
    for nombre, hacer in (("auditor", lambda: auditar_anotaciones(prosa, lineas, modelo, n.h)),
                          ("auditor", lambda: auditar_omisiones(escena, prosa, n.h, lineas, sabian, modelo)),
                          ("crítico", lambda: criticar(prosa, modelo))):
        try:
            hallados += hacer()
        except extraer.Cortada:
            fallos.append(nombre)
    if not fallos:
        datos = leer(carpeta, proyecto)
        datos["ia"][escena] = {"huella": huella(prosa), "hallazgos": hallados}
        guardar(carpeta, proyecto, datos)
    return sorted(set(fallos))


def descartar(carpeta, proyecto, h, prosas, ident, motivo):
    motivo = " ".join(str(motivo).split())
    if len(motivo) < 12:
        raise g.ErrorGhost("di por qué no se arregla, en una frase: el motivo queda escrito")
    lista, _ = abiertos(carpeta, proyecto, h, prosas)
    hallazgo = next((x for x in lista if x["id"] == ident), None)
    if hallazgo is None:
        raise g.ErrorGhost(f"no hay ningún hallazgo abierto con el id {ident}")
    datos = leer(carpeta, proyecto)
    datos["descartadas"][ident] = {"motivo": motivo, "hallazgo": hallazgo["motivo"]}
    guardar(carpeta, proyecto, datos)
    return len(lista) - 1
