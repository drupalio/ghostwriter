#!/usr/bin/env python3
"""escritor.py — el escritor local de Ghostwriter: un modelo de Ollama (qwen3:8b) planea y escribe una novela a través
del arnés, y el núcleo le devuelve lo que no cuadra hasta que cuadra. Nada sale del equipo.

Uso:
    python escritor.py CARPETA PROYECTO --idea "Una restauradora de relojes vuelve a su pueblo…" [--escenas 6]
    python escritor.py CARPETA PROYECTO      sigue donde lo dejó: escribe y revisa lo que falte

Opciones: --palabras 500 (por escena), --modelo qwen3:8b, --sin-revision (sin auditor ni crítico), --rondas 2
(arreglos por escena tras cada comprobación), --intentos 5 (versiones del plan antes de rendirse).

Cómo trabaja:
1. El plan. El modelo propone el libro en JSON: personajes, lugares, secretos, preguntas, objetos, capítulos y escenas
   con lo que pasa en cada una. El programa lo traduce al lenguaje .ghost y el núcleo lo comprueba entero antes de
   escribir una línea: nombres que no existen, alguien que revela lo que no sabe, un muerto que vuelve, preguntas que
   nadie responde, secretos que el lector nunca sabrá… Lo que falle vuelve al modelo, con las palabras del núcleo, y
   el modelo corrige el plan.
2. Las escenas, en orden. El modelo escribe solo la prosa, con lo que dice «estado» (qué sabe y lleva cada uno, cómo
   acabó la escena anterior) y lo que la escena tiene que contar. Las anotaciones las pone el programa a partir del
   plan, así que los «debe» se cumplen, y el núcleo comprueba la escena. El estilo y las pistas (alguien presente a
   quien el texto no nombra, alguien nombrado que no está) vuelven al modelo. Lo que tiene cita (una palabra repetida,
   una frase hecha) se arregla frase a frase, para no estropear lo demás; lo que es de toda la escena, reescribiéndola.
   El arreglo solo se queda si mejora.
3. La revisión: el auditor (¿cuenta la prosa lo que dicen las anotaciones?, ¿cuenta algo que no está anotado?) y el
   crítico, también con IA local. Lo que señalen vuelve al modelo para otra reescritura; lo que quede abierto se
   queda para el escritor de verdad, que lo ve en la app.

El plan queda en PROYECTO.ghost con comentarios (la idea, quién es cada uno, cuándo y qué pasa en cada escena): se
puede cambiar a mano, en la app, y volver a llamar al escritor para que siga. Todo lo que escribe se deshace con
«Deshacer». Solo habla con Ollama en este equipo, a través de extraer.py.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path

import anotaciones
import arnes
import extraer
import ghostwriter as g
import revision

MODELO = extraer.MODELO
TITULOS = {"don", "doña", "dona", "señor", "señora", "sr", "sra", "tío", "tía", "doctor", "doctora", "fray", "sor",
           "el", "la", "los", "las"}
PARTICULAS = {"a", "y", "de", "en", "porque", "desde", "como", "mucho", "al", "menos", "o", "e"}

# ------------------------------------------------------------------ el plan, en JSON

_LISTA = lambda props, req: {"type": "array", "items": {"type": "object", "properties": props, "required": req}}
_TEXTO, _NOMBRES = {"type": "string"}, {"type": "array", "items": {"type": "string"}}
ESCENA = {"type": "object", "properties": {
    "titulo": _TEXTO, "fecha": _TEXTO, "hora": _TEXTO, "lugar": _TEXTO, "presentes": _NOMBRES, "que_pasa": _TEXTO,
    "plantea": _NOMBRES, "responde": _NOMBRES,
    "revelaciones": _LISTA({"quien": _TEXTO, "secreto": _TEXTO, "a": _TEXTO}, ["quien", "secreto", "a"]),
    "descubrimientos": _LISTA({"quien": _TEXTO, "secreto": _TEXTO}, ["quien", "secreto"]),
    "objetos": _LISTA({"quien": _TEXTO, "accion": {"type": "string",
                                                   "enum": ["coge", "usa", "da", "deja", "muestra", "destruye"]},
                       "objeto": _TEXTO, "a": _TEXTO}, ["accion", "objeto"]),
    "muertes": _NOMBRES},
    "required": ["titulo", "fecha", "hora", "lugar", "presentes", "que_pasa", "plantea", "responde", "revelaciones",
                 "descubrimientos", "objetos", "muertes"]}
PLAN = {"type": "object", "properties": {
    "titulo": _TEXTO,
    "personajes": _LISTA({"nombre": _TEXTO, "nace": {"type": "integer"}, "quien_es": _TEXTO, "deseo": _TEXTO,
                          "miedo": _TEXTO}, ["nombre", "nace", "quien_es", "deseo", "miedo"]),
    "relaciones": _LISTA({"de": _TEXTO, "es": _TEXTO, "de_quien": _TEXTO}, ["de", "es", "de_quien"]),
    "lugares": _LISTA({"nombre": _TEXTO, "dentro_de": _TEXTO}, ["nombre", "dentro_de"]),
    "secretos": _LISTA({"clave": _TEXTO, "que": _TEXTO, "lo_saben_al_empezar": _NOMBRES},
                       ["clave", "que", "lo_saben_al_empezar"]),
    "preguntas": _LISTA({"clave": _TEXTO, "pregunta": _TEXTO}, ["clave", "pregunta"]),
    "objetos": _LISTA({"clave": _TEXTO, "que_es": _TEXTO, "lo_tiene": _TEXTO, "esta_en": _TEXTO},
                      ["clave", "que_es", "lo_tiene", "esta_en"]),
    "capitulos": _LISTA({"titulo": _TEXTO, "escenas": {"type": "array", "items": ESCENA}}, ["titulo", "escenas"])},
    "required": ["titulo", "personajes", "relaciones", "lugares", "secretos", "preguntas", "objetos", "capitulos"]}

EJEMPLO = {
    "titulo": "La última carta",
    "personajes": [{"nombre": "Elena", "nace": 1990, "quien_es": "traductora que vuelve al pueblo tras nueve años",
                    "deseo": "saber quién le escribió", "miedo": "parecerse a su padre"},
                   {"nombre": "Marcos", "nace": 1958, "quien_es": "padre de Elena, viudo, terco",
                    "deseo": "que su hija no se vaya otra vez", "miedo": "quedarse solo"}],
    "relaciones": [{"de": "Marcos", "es": "padre de", "de_quien": "Elena"}],
    "lugares": [{"nombre": "Pueblo", "dentro_de": ""}, {"nombre": "Estación", "dentro_de": "Pueblo"},
                {"nombre": "Casa", "dentro_de": "Pueblo"}],
    "secretos": [{"clave": "venta", "que": "Marcos ha vendido la casa", "lo_saben_al_empezar": ["Marcos"]}],
    "preguntas": [{"clave": "firma", "pregunta": "¿Quién escribió la carta sin firma?"}],
    "objetos": [{"clave": "sobre", "que_es": "un sobre del notario a nombre de Elena", "lo_tiene": "",
                 "esta_en": "Casa"}],
    "capitulos": [{"titulo": "I. La vuelta", "escenas": [
        {"titulo": "La estación", "fecha": "2024-11-02", "hora": "18:00", "lugar": "Estación",
         "presentes": ["Elena"], "que_pasa": "Elena baja del último tren con la carta sin firma en el bolso.",
         "plantea": ["firma"], "responde": [], "revelaciones": [], "descubrimientos": [], "objetos": [],
         "muertes": []},
        {"titulo": "La casa", "fecha": "2024-11-02", "hora": "19:00", "lugar": "Casa",
         "presentes": ["Elena", "Marcos"], "que_pasa": "Marcos abre antes de que llame. Elena coge el sobre del "
                                                       "notario y él confiesa la venta.",
         "plantea": [], "responde": ["firma"], "revelaciones": [{"quien": "Marcos", "secreto": "venta", "a": "Elena"}],
         "descubrimientos": [], "objetos": [{"quien": "Elena", "accion": "coge", "objeto": "sobre", "a": ""}],
         "muertes": []}]}]}

PLANEA = f"""Eres un novelista que planea un libro para escribirlo después escena a escena. Devuelve el plan en JSON.
Un comprobador de continuidad revisará el plan entero; cumple estas reglas:
- Nombres de UNA sola palabra: personajes por su nombre de pila (Clara, Tomás), lugares en una palabra (Taller,
  Plaza, Estación) y claves en minúsculas y en una palabra para secretos, preguntas y objetos (copia, reloj, llave).
  Usa siempre exactamente esos nombres y claves en las escenas.
- «nace» es el año de nacimiento. Un padre o una madre tiene al menos 15 años más que su hijo. «es» en las
  relaciones: «padre de», «madre de», «hijo de», «hija de», «hermano de», «amiga de»…
- «dentro_de»: el lugar que lo contiene, o "" si ninguno; ese lugar también tiene que estar en la lista.
- Escenas: fecha AAAA-MM-DD y hora HH:MM, en orden. Nadie está en dos sitios a la vez. Cada escena pasa en un lugar
  declarado y tiene sus presentes (solo personajes declarados). «que_pasa»: dos o tres frases concretas.
- Un secreto es algo que unos saben y otros no. En «lo_saben_al_empezar», quién lo sabe ya antes del libro. Nadie
  revela un secreto que no sabe: o lo sabe al empezar, o lo descubre, o se lo revelan en una escena anterior. Quien
  revela y aquel «a» quien se lo revela tienen que estar presentes en esa escena. Cada secreto sale a la luz en
  alguna escena (alguien lo descubre o lo revela), para que el lector lo sepa.
- Cada pregunta (una intriga para el lector) se plantea en una escena y se responde en otra posterior.
- Un objeto empieza con alguien («lo_tiene») o en un lugar («esta_en»); deja el otro campo en "". Para usarlo o darlo,
  antes hay que tenerlo; para usarlo, antes tiene que haber salido en el libro (alguien lo coge o lo muestra).
  «a» solo para «da» (a quién); en las demás acciones, "".
- Quien muere no vuelve a aparecer en escenas posteriores.
- Pocos elementos y bien usados: de 2 a 4 personajes, de 2 a 4 lugares, uno o dos secretos, una o dos preguntas, como
  mucho dos objetos.

Ejemplo de la forma (un libro de dos escenas):
{json.dumps(EJEMPLO, ensure_ascii=False)}"""

ESCRIBE = """Eres un novelista que escribe en español una escena de una novela. Devuelve SOLO la prosa de la escena:
sin título, sin número de escena, sin notas, sin comentarios, sin separadores y sin Markdown.
- Narrador en tercera persona y en pasado, salvo que la idea del libro pida otra cosa. Diálogos con raya (—).
- Cuenta en escena, con gestos, objetos y diálogo, todo lo que pide «Tiene que quedar contado», con claridad: si
  alguien revela un secreto, que lo diga; si alguien coge un objeto, que se vea.
- La escena pasa entera en el lugar que se indica: nadie se va a otro sitio a mitad de escena.
- En la escena solo están los presentes. A los demás se les puede recordar, pero no aparecen ni hablan.
- Nadie cuenta ni descubre secretos que la escena no pide. Quien sabe algo puede callarlo o insinuarlo.
- Continúa donde acabó la escena anterior, sin repetirla ni resumirla.
- Evita las frases hechas («un escalofrío le recorrió la espalda», «el silencio se hizo pesado»), los adverbios en
  -mente seguidos, explicar lo que ya se ve y acabar con una moraleja o un resumen.
- «Como si» y «se quedó» como mucho una vez por escena: di lo que pasa, no a qué se parece.
- Cada personaje habla de sí mismo en primera persona y llama a los demás por su nombre; nadie dice lo que no sabe."""


def _plano(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "").casefold().strip())
                   if unicodedata.category(c) != "Mn")


def _linea(s, tope=400):
    s = " ".join(str(s or "").replace('"', "'").split())
    return s[:tope]


def identificador(crudo, clase):
    """El nombre que usa el .ghost: una palabra (o varias unidas con «_»), sin títulos ni palabras reservadas."""
    palabras = re.findall(r"\w+", str(crudo or ""))
    if not palabras:
        return ""
    if clase == "personaje":
        sin = [p for p in palabras if p.casefold() not in TITULOS]
        n = (sin or palabras)[0]
    elif clase == "lugar":
        n = "_".join(palabras)
    else:
        n = "_".join(palabras).lower()
    if clase in ("personaje", "lugar"):
        n = n[0].upper() + n[1:]
    if n in g.RESERVADAS or n.casefold() in PARTICULAS or n[0].isdigit():
        n = f"{n}_"
    return n


class Traduccion:
    """El plan del modelo en lenguaje .ghost, con los errores que se ven sin el núcleo (nombres que no existen,
    fechas mal escritas…), dichos de forma que el modelo los pueda corregir."""

    def __init__(self, plan, idea, modelo, pedidas=None):
        self.errores, self.lineas, self.tablas, self.hilos = [], [], {}, {}
        self.plan, self.idea, self.modelo, self.pedidas = plan if isinstance(plan, dict) else {}, idea, modelo, pedidas
        self.traducir()

    def registrar(self, clase, crudo, que):
        ident = identificador(crudo, clase)
        tabla = self.tablas.setdefault(clase, {})
        if not ident:
            self.errores.append(f"Hay {que} sin nombre.")
            return None
        if _plano(ident) in tabla:
            self.errores.append(f"«{crudo}» está dos veces entre {que}s: cada nombre, una vez.")
            return None
        tabla[_plano(ident)] = tabla[_plano(crudo)] = ident
        return ident

    def buscar(self, clase, crudo, que, donde):
        tabla = self.tablas.get(clase, {})
        ident = tabla.get(_plano(crudo)) or tabla.get(_plano(identificador(crudo, clase)))
        if not ident:
            hay = ", ".join(sorted(set(tabla.values()))) or "ninguno"
            self.errores.append(f"{donde}: «{crudo}» no está entre {que} declarados ({hay}).")
        return ident

    def traducir(self):
        p, L = self.plan, self.lineas
        titulo = _linea(p.get("titulo")) or "Sin título"
        L += [f"# Plan del escritor local ({self.modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
              f"# idea: {_linea(self.idea, 1000)}", f'historia "{titulo}"', ""]
        for x in p.get("personajes") or []:
            n = self.registrar("personaje", x.get("nombre"), "los personaje")
            if not n:
                continue
            nace = x.get("nace")
            if not isinstance(nace, int) or not 1000 <= nace <= 2200:
                self.errores.append(f"El año de nacimiento de {n} («{nace}») tiene que ser un año, como 1975.")
                nace = None
            L.append(f"personaje {n}" + (f" nace {nace}" if nace else ""))
            if x.get("quien_es"):
                L.append(f"# {n}: {_linea(x['quien_es'])}")
            for tipo in ("deseo", "miedo"):
                if _linea(x.get(tipo)):
                    L.append(f'psique {n} {tipo} "{_linea(x[tipo], 200)}"')
        for r in p.get("relaciones") or []:
            a = self.buscar("personaje", r.get("de"), "los personajes", "Una relación")
            b = self.buscar("personaje", r.get("de_quien"), "los personajes", "Una relación")
            es = _linea(r.get("es"), 60).lower()
            if es and not es.endswith(" de"):
                es += " de"
            if a and b and es:
                L.append(f'relacion {a} "{es}" {b}')
        lugares = [x for x in p.get("lugares") or [] if isinstance(x, dict)]
        for x in lugares:
            self.registrar("lugar", x.get("nombre"), "los lugare")
        hechos, faltan = set(), list(lugares)
        while faltan:  # los que contienen a otros, antes
            listos = [x for x in faltan if not _linea(x.get("dentro_de")) or
                      self.tablas["lugar"].get(_plano(x.get("dentro_de"))) in hechos or
                      not self.tablas["lugar"].get(_plano(x.get("dentro_de")))]
            if not listos:
                self.errores.append("Los lugares se contienen unos a otros en círculo: " +
                                    ", ".join(str(x.get("nombre")) for x in faltan) + ".")
                break
            for x in listos:
                faltan.remove(x)
                n = self.tablas["lugar"].get(_plano(x.get("nombre")))
                if not n or n in hechos:
                    continue
                padre = None
                if _linea(x.get("dentro_de")):
                    padre = self.buscar("lugar", x["dentro_de"], "los lugares", f"El lugar {n} está dentro de algo que")
                L.append(f"lugar {n}" + (f" en {padre}" if padre and padre != n else ""))
                hechos.add(n)
        for x in p.get("secretos") or []:
            n = self.registrar("secreto", x.get("clave"), "los secreto")
            if not n:
                continue
            L.append(f'secreto {n} "{_linea(x.get("que")) or n}"')
            for quien in x.get("lo_saben_al_empezar") or []:
                q = self.buscar("personaje", quien, "los personajes", f"Quien sabe el secreto {n} al empezar")
                if q:
                    L.append(f"sabe {q} {n}")
        for x in p.get("preguntas") or []:
            n = self.registrar("pregunta", x.get("clave"), "las pregunta")
            if n:
                L.append(f'hilo {n} "{_linea(x.get("pregunta")) or n}"')
        for x in p.get("objetos") or []:
            n = self.registrar("objeto", x.get("clave"), "los objeto")
            if not n:
                continue
            donde = ""
            if _linea(x.get("lo_tiene")):
                q = self.buscar("personaje", x["lo_tiene"], "los personajes", f"Quien tiene el objeto {n}")
                donde = f" de {q}" if q else ""
            elif _linea(x.get("esta_en")):
                q = self.buscar("lugar", x["esta_en"], "los lugares", f"Donde está el objeto {n}")
                donde = f" en {q}" if q else ""
            L.append(f"objeto {n}{donde}")
            if x.get("que_es"):
                L.append(f"# {n}: {_linea(x['que_es'])}")
        numero = 0
        capitulos = [c for c in p.get("capitulos") or [] if isinstance(c, dict)]
        for c in capitulos:
            L += ["", f'capitulo "{_linea(c.get("titulo"), 120) or "Capítulo"}"']
            for e in c.get("escenas") or []:
                numero += 1
                self.escena(numero, e if isinstance(e, dict) else {})
        if numero == 0:
            self.errores.append("El plan no tiene escenas: los capítulos llevan sus escenas dentro.")
        elif self.pedidas and not self.pedidas - 1 <= numero <= self.pedidas + 2:
            self.errores.append(f"Se pidieron {self.pedidas} escenas y el plan tiene {numero}.")

    def escena(self, numero, e):
        L, donde = self.lineas, f"En la escena {numero}"
        L.append(f'escena {numero} "{_linea(e.get("titulo"), 120) or f"Escena {numero}"}"')
        fecha, hora = str(e.get("fecha") or "").strip(), str(e.get("hora") or "").strip() or "12:00"
        try:
            datetime.datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M")
            L.append(f"  # cuando: {fecha} {hora}")
        except ValueError:
            self.errores.append(f"{donde}, la fecha «{fecha}» y la hora «{hora}» tienen que ser AAAA-MM-DD y HH:MM.")
        if e.get("que_pasa"):
            L.append(f"  # qué pasa: {_linea(e['que_pasa'], 600)}")
        lugar = self.buscar("lugar", e.get("lugar"), "los lugares", f"{donde}, el lugar")
        if lugar:
            L.append(f"  debe en {lugar}")
        presentes = []
        for x in e.get("presentes") or []:
            q = self.buscar("personaje", x, "los personajes", f"{donde}, un presente")
            if q and q not in presentes:
                presentes.append(q)
        if presentes:
            L.append("  debe presentes " + ", ".join(presentes))
        else:
            self.errores.append(f"{donde} no hay nadie presente: cada escena tiene al menos un personaje.")
        hay = lambda q, papel: q in presentes or self.errores.append(
            f"{donde}, {q} {papel} pero no está entre los presentes ({', '.join(presentes) or 'nadie'}).")
        for x in e.get("plantea") or []:  # plantearla otra vez es retomarla
            h = self.buscar("pregunta", x, "las preguntas", f"{donde}, una pregunta que se plantea")
            estado = self.hilos.get(h)
            if not h:
                continue
            if estado is None:
                self.hilos[h] = ("abierta", numero)
                L.append(f"  debe abre {h}")
            elif estado[0] == "abierta":
                L.append(f"  debe avanza {h}")
            else:
                self.errores.append(f"{donde} se plantea la pregunta «{h}», que ya se respondió en la escena "
                                    f"{estado[1]}: plantéala antes de responderla.")
        for x in e.get("responde") or []:
            h = self.buscar("pregunta", x, "las preguntas", f"{donde}, una pregunta que se responde")
            estado = self.hilos.get(h)
            if not h:
                continue
            if estado and estado[0] == "respondida":
                self.errores.append(f"{donde} se responde la pregunta «{h}», que ya se respondió en la escena "
                                    f"{estado[1]}: respóndela una sola vez.")
                continue
            if estado and estado[1] == numero:
                self.errores.append(f"{donde} se plantea y se responde la pregunta «{h}»: respóndela en una escena "
                                    "posterior, para que dure.")
            self.hilos[h] = ("respondida", numero)
            L.append(f"  debe cierra {h}")
        for x in e.get("descubrimientos") or []:
            q = self.buscar("personaje", x.get("quien"), "los personajes", f"{donde}, quien descubre")
            s = self.buscar("secreto", x.get("secreto"), "los secretos", f"{donde}, lo que se descubre")
            if q and s:
                hay(q, "descubre algo")
                L.append(f"  debe descubre {q} {s}")
        for x in e.get("revelaciones") or []:
            q = self.buscar("personaje", x.get("quien"), "los personajes", f"{donde}, quien revela")
            s = self.buscar("secreto", x.get("secreto"), "los secretos", f"{donde}, lo que se revela")
            a = self.buscar("personaje", x.get("a"), "los personajes", f"{donde}, a quien se le revela")
            if q and s and a:
                hay(q, "revela algo")
                hay(a, "recibe una revelación")
                L.append(f"  debe revela {q} {s} a {a}")
        for x in e.get("objetos") or []:
            accion = x.get("accion")
            o = self.buscar("objeto", x.get("objeto"), "los objetos", f"{donde}, un objeto")
            if not o or accion not in ("coge", "usa", "da", "deja", "muestra", "destruye"):
                continue
            if accion in ("muestra", "destruye"):
                L.append(f"  debe {accion} {o}")
                continue
            q = self.buscar("personaje", x.get("quien"), "los personajes", f"{donde}, quien hace «{accion}»")
            if not q:
                continue
            hay(q, f"hace «{accion}» con {o}")
            if accion == "da":
                a = self.buscar("personaje", x.get("a"), "los personajes", f"{donde}, a quien se le da {o}")
                if a:
                    hay(a, f"recibe {o}")
                    L.append(f"  debe da {q} {o} a {a}")
            else:
                L.append(f"  debe {accion} {q} {o}")
        for x in e.get("muertes") or []:
            q = self.buscar("personaje", x, "los personajes", f"{donde}, quien muere")
            if q:
                L.append(f"  debe muere {q}")

    @property
    def ghost(self):
        return "\n".join(self.lineas).rstrip() + "\n"


# ------------------------------------------------------------------ lo que el .ghost guarda para el escritor

def comentarios(ghost):
    """{nombre: descripción} de los comentarios «# Nombre: texto», y la idea."""
    return {m[1]: m[2].strip() for m in re.finditer(r"(?m)^#\s*([\w]+):\s*(.+)$", ghost)}


def bloque(ghost, escena):
    """Las líneas con sangría bajo «escena N "título"»: sus comentarios y sus «debe»."""
    m = re.search(rf'(?m)^[ \t]*escena[ \t]+{re.escape(str(escena))}(?![\w.]).*$', ghost)
    if not m:
        return {}
    datos = {}
    for linea in ghost[m.end():].split("\n")[1:]:
        if linea.strip() and not linea[:1].isspace():
            break
        c = re.match(r"\s*#\s*(cuando|qué pasa|que pasa):\s*(.+)$", linea)
        if c:
            datos["cuando" if c[1] == "cuando" else "que_pasa"] = c[2].strip()
    return datos


def anotar(h, ghost, escena):
    """Las líneas «::» de una escena, sacadas del plan: cuándo pasa y cada uno de sus «debe»."""
    lineas = []
    cuando = bloque(ghost, escena).get("cuando")
    if cuando:
        lineas.append(f":: cuando {cuando}")
    for _, f in h.escenas[escena].debe:
        lineas.append(":: " + re.sub(r"^\s*debe\s+", "", f.texto).strip())
    return lineas


def explicar(piezas, h, desc):
    """Un «debe» contado para el modelo que escribe la prosa."""
    v, p = piezas[0], list(piezas[1:])
    sec = lambda s: f"«{h.secretos.get(s, s)}»"
    hil = lambda x: f"«{h.hilos.get(x, x)}»"
    obj = lambda o: f"{o} ({desc[o]})" if o in desc else o
    tras = lambda palabra: p[p.index(palabra) + 1] if palabra in p[:-1] else "?"
    if v == "abre":
        return (f"Nace en el lector esta intriga, sin responderla: {hil(p[0])}. Que surja de lo que pasa; no la "
                "escribas con esas palabras.")
    if v == "avanza":
        return f"La intriga {hil(p[0])} da un paso (una pista, una duda nueva), sin resolverse."
    if v == "cierra":
        return f"Queda respondida, con claridad, la intriga {hil(p[0])}."
    if v == "revela":
        return f"{p[0]} le cuenta a {tras('a')}, con sus palabras, esto: {sec(p[1])}."
    if v == "descubre":
        return f"{p[0]} descubre, con sus propios ojos, esto: {sec(p[1])}."
    if v == "version":
        return (f"{p[0]} le cuenta a {', '.join(p[4:]) or 'quien lee'} algo que no es la verdad: «{p[2]}»." if len(p) > 2 else
                f"{p[0]} cuenta algo que no es la verdad sobre esto: {sec(p[1])}.")
    if v == "mismo":
        return f"Se descubre que {g.con_y(p[:2])} son la misma persona."
    if v == "menciona":
        return f"{p[0]} deja ver que sabe esto: {sec(p[1])}."
    if v == "coge":
        return f"{p[0]} coge {obj(p[1])}."
    if v == "usa":
        return f"{p[0]} usa {obj(p[1])}."
    if v == "da":
        return f"{p[0]} le da {obj(p[1])} a {tras('a')}."
    if v == "deja":
        return f"{p[0]} deja {obj(p[1])}" + (f" en {tras('en')}." if "en" in p else ".")
    if v == "muestra":
        return f"Se ve {obj(p[0])}."
    if v == "destruye":
        return f"{obj(p[0])} queda destruido."
    if v == "muere":
        return f"{p[0]} muere."
    if v == "edad":
        return f"{p[0]} tiene {p[1]} años."
    return " ".join(piezas)


def aclarar(h, motivo):
    """Un aviso del núcleo con lo que el modelo necesita para arreglarlo: los años, en el de las edades."""
    m = re.match(r"Por sus edades, (\w+) no puede ser (.+?) (\w+)$", motivo)
    if not m:
        return motivo
    a, r, b = m.groups()
    anio = lambda q: h.personajes[q][0].year if h.personajes.get(q) else "?"
    mayor, menor = (a, b) if r in ("madre de", "padre de") else (b, a)
    return (f"{motivo}: {a} nace en {anio(a)} y {b} en {anio(b)}, y {mayor} tiene que nacer al menos 10 años antes "
            f"que {menor}. Cambia un año de nacimiento, o la relación si está al revés (en «relaciones», «de» es "
            f"{a}, «es» es «{r}» y «de_quien» es {b})")


FRASES = {"type": "object", "properties": {"frases": _LISTA({"n": {"type": "integer"}, "nueva": _TEXTO},
                                                            ["n", "nueva"])}, "required": ["frases"]}
FIN_DE_FRASE = re.compile(r"(?<=[.!?…])\s+(?=[¿¡«\"A-ZÁÉÍÓÚÑ]|—\s*[¿¡«\"A-ZÁÉÍÓÚÑ])")  # «—¿Qué? —dijo» es una


def frases(prosa):
    """La prosa partida en frases: [(párrafo, frase)], sin perder los párrafos."""
    return [(i, f) for i, par in enumerate(prosa.split("\n")) for f in FIN_DE_FRASE.split(par.strip()) if f]


def localizar(prosa, cita, motivo=""):
    """Los índices (en frases(prosa)) de las frases que toca una cita: un trozo literal, con «…» en los bordes, o una
    lista de palabras sueltas («lentamente, finalmente»). Si el motivo dice qué falla («andén» sale dos veces), solo
    las frases que lo contienen. Vacío si no se encuentra."""
    fs = frases(prosa)
    planas = [" ".join(f.split()) for _, f in fs]
    nucleo = " ".join((cita or "").strip().strip("…").strip().split())
    if not nucleo:
        return []
    todo, inicios, pos = "", [], 0
    for f in planas:
        inicios.append(pos)
        todo += f + " "
        pos = len(todo)
    i = todo.find(nucleo)
    if i >= 0:  # las citas llevan algo de contexto: una frase vecina solo cuenta si entra buena parte de ella
        solape = {k: min(ini + len(planas[k]), i + len(nucleo)) - max(ini, i) for k, ini in enumerate(inicios)}
        tocadas = [k for k, n in solape.items() if n > 0]
        dichas = [x.lower() for x in re.findall(r"«([^»]{2,60})»", motivo or "")]
        con = [k for k in tocadas if any(x in planas[k].lower() for x in dichas)]
        dentro = con or [k for k in tocadas if solape[k] >= min(len(planas[k]) * 0.6, 30)]
        return dentro or [max(solape, key=solape.get)]
    palabras = [w.strip() for w in nucleo.split(",") if w.strip()]
    if len(palabras) > 1 and all(len(w.split()) <= 3 for w in palabras):
        return sorted({k for w in palabras for k, f in enumerate(planas)
                       if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", f, re.I)})
    return []


def sustituir(prosa, cambios):
    """La prosa con las frases {índice: nueva} cambiadas, párrafos incluidos."""
    pars = {}
    for k, (i, f) in enumerate(frases(prosa)):
        pars.setdefault(i, []).append(cambios.get(k, f))
    return "\n".join(" ".join(pars[i]) if i in pars else "" for i in range(len(prosa.split("\n"))))


def _tejas(texto, n=8):
    palabras = re.findall(r"\w+", texto.lower())
    return {" ".join(palabras[i:i + n]) for i in range(len(palabras) - n + 1)}


def copiadas(prosa, otras):
    """Las frases de la prosa con ocho palabras seguidas iguales a las de otra escena: [(frase, escena)]."""
    vistas = {}
    for escena, texto in otras.items():
        for t in _tejas(texto):
            vistas.setdefault(t, escena)
    salida = []
    for _, f in frases(prosa):
        donde = next((vistas[t] for t in _tejas(f) if t in vistas), None)
        if donde is not None:
            salida.append((f, donde))
    return salida


def para_el_modelo(hallazgo, h):
    """Un hallazgo de la revisión dicho para el que escribe: sin la sintaxis de las anotaciones (que acabaría copiada
    en la prosa), y con la cita como sitio que arreglar cuando el arreglo cabe en esa frase."""
    tipo, motivo, cita = hallazgo.get("tipo"), hallazgo.get("motivo", ""), hallazgo.get("cita") or None
    m = re.search(r"«([^»]+)»", motivo)
    if tipo == "sin anotar" and m:
        return {"motivo": f"Esta frase cuenta algo que no toca en esta escena ({revision.decir(m[1], h)}): que no "
                          "lo cuente, como mucho que lo insinúe; si sobra, devuélvela vacía.", "cita": cita}
    if tipo == "auditor" and m:
        return {"motivo": "La escena tiene que contar esto y no queda claro: " + revision.decir(m[1], h) + ".",
                "cita": None}
    return {"motivo": motivo, "cita": cita}


def limpiar_prosa(texto):
    """Solo la prosa: fuera títulos, números de escena, separadores, anotaciones, negritas y el razonamiento."""
    texto = re.sub(r"(?s)<think>.*?</think>", "", texto or "")
    texto = re.sub(r"\[\[[^\]]*\]\]", "", texto)
    lineas = []
    for linea in texto.strip().split("\n"):
        s = linea.strip()
        if (s.startswith("::") or arnes.ESTRUCTURA.match(s) or re.fullmatch(r"[*_=·~-]{3,}", s.replace(" ", ""))
                or (re.match(r"(?i)(escena|cap[ií]tulo)\s+[\dIVXLC]+\b", s) and len(s) < 80)):
            continue
        lineas.append(linea.rstrip())
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", "\n".join(lineas))
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


# ------------------------------------------------------------------ el escritor

class Modelo:
    """El modelo local, por extraer.charlar (la única puerta a Ollama, en este equipo y sin proxies)."""

    def __init__(self, nombre=MODELO):
        self.nombre = nombre

    def plan(self, mensajes, semilla=1):
        for intento in range(2):
            d = extraer.charlar(mensajes, self.nombre, 6000, temperatura=0.6, formato=PLAN, semilla=semilla + intento)
            if d.get("done_reason", "stop") == "stop":
                try:
                    return json.loads(d["message"]["content"])
                except (ValueError, KeyError, TypeError):
                    pass
        raise extraer.Cortada("el modelo no devolvió un plan completo")

    def frases(self, mensajes, semilla=1):
        d = extraer.charlar(mensajes, self.nombre, 2500, temperatura=0.5, formato=FRASES, semilla=semilla)
        try:
            return json.loads(d["message"]["content"]).get("frases") or []
        except (ValueError, KeyError, TypeError, AttributeError):
            return []

    def prosa(self, mensajes, palabras, semilla=1):
        d = extraer.charlar(mensajes, self.nombre, max(1200, int(palabras * 3)), temperatura=0.8, semilla=semilla)
        return limpiar_prosa((d.get("message") or {}).get("content") or "")


class Escritor:
    def __init__(self, arn, proyecto, modelo, palabras=500, rondas=2, revisar=True, decir=print):
        self.arn, self.proyecto, self.modelo = arn, proyecto, modelo
        self.palabras, self.rondas, self.con_revision, self.decir = palabras, rondas, revisar, decir
        self.problemas = []

    # -- archivos

    def ghost(self):
        rg = self.arn.carpeta / f"{self.proyecto}.ghost"
        return rg.read_text(encoding="utf-8") if rg.is_file() else ""

    def prosas(self):
        rm = self.arn.carpeta / f"{self.proyecto}.md"
        return arnes.Arnes._prosas(rm.read_text(encoding="utf-8")) if rm.is_file() else {}

    def tiene_plan(self):
        try:
            return bool(g.leer(self.ghost()).escenas)
        except g.ErrorGhost:
            return False

    # -- 1. el plan

    def comprobar_plan(self, ghost):
        """Lo que el núcleo ve mal en el plan, como si cada escena ya contara lo que su plan pide."""
        try:
            h = g.leer(ghost)
        except g.ErrorGhost as e:
            return [self._linea_mala(str(e), ghost)]
        prosas = {i: "(por escribir)\n" + "\n".join(anotar(h, ghost, i)) for i in h.escenas}
        md = arnes.Arnes._montar(h, prosas)
        try:
            n, origen = self.arn._probar(ghost, md)
        except g.ErrorGhost as e:
            try:
                d = json.loads(str(e))
            except ValueError:
                d = {"error": str(e)}
            return [f"{d.get('error')}" + (f" (escena {d['escena']})" if d.get("escena") else "")]
        salida = []
        for a in self.arn._avisos(n, origen):
            escenas = sorted({x["escena"] for x in a["hechos"] if x.get("escena")}, key=str)
            salida.append(aclarar(h, a["motivo"]) + (f" (escena {', '.join(escenas)})" if escenas else ""))
        for x in self.arn._pendiente(n):
            if x["clase"] == "plan":
                salida.append(f"La escena {x['escena']} no puede cumplir «{x['falta']}».")
            else:
                salida.append(x["motivo"] + (f" (escena {x['escena']})" if x.get("escena") else ""))
        return salida

    @staticmethod
    def _linea_mala(error, ghost):
        m = re.match(r"línea (\d+): (.*)", error, re.S)
        if not m:
            return error
        filas = ghost.split("\n")
        n = int(m[1])
        return f"{m[2]} (en «{filas[n - 1].strip() if 0 < n <= len(filas) else '?'}»)"

    def planear(self, idea, escenas=6, intentos=5):
        capitulos = max(1, round(escenas / 3))
        pedido = (f"La idea del libro: {idea}\n\nEl libro tendrá {escenas} escenas en {capitulos} "
                  f"capítulo{'s' if capitulos > 1 else ''}. Escribe el plan.")
        mensajes = [{"role": "system", "content": PLANEA}, {"role": "user", "content": pedido}]
        for intento in range(1, intentos + 1):
            self.decir(f"Plan, versión {intento}: el modelo lo está pensando…")
            plan = self.modelo.plan(mensajes, semilla=intento)
            t = Traduccion(plan, idea, self.modelo.nombre, escenas)
            problemas = t.errores or self.comprobar_plan(t.ghost)
            if not problemas:
                if not (self.arn.carpeta / f"{self.proyecto}.ghost").exists():
                    self.arn.nuevo(self.proyecto, plan.get("titulo") or self.proyecto)
                r = self.arn.declarar(self.proyecto, t.ghost)
                if r.get("aceptada"):
                    self.decir(f"Plan aceptado: «{plan.get('titulo')}», {len(g.leer(t.ghost).escenas)} escenas.")
                    return True
                problemas = [r.get("error") or json.dumps(r, ensure_ascii=False)[:300]]
            self.decir(f"  El núcleo no lo acepta ({len(problemas)}): " + "; ".join(problemas[:3]) +
                       (" …" if len(problemas) > 3 else ""))
            mensajes = mensajes[:2] + [
                {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)},
                {"role": "user", "content": "El comprobador de continuidad ha encontrado esto en tu plan:\n" +
                 "\n".join(f"- {x}" for x in problemas[:15]) +
                 "\nDevuelve el plan entero corregido, con el mismo esquema. Cambia solo lo necesario."}]
        self.decir(f"No he conseguido un plan que cuadre en {intentos} versiones.")
        return False

    # -- 2. las escenas

    def contexto(self, h, ghost, escena, st):
        """Lo que el modelo necesita para escribir la escena: el libro, los personajes, el plan y el estado."""
        desc = comentarios(ghost)
        e, ids = h.escenas[escena], list(h.escenas)
        info = bloque(ghost, escena)
        gente = {x["personaje"]: x for x in st.get("gente", [])}
        psique = {}
        for quien, tipo, texto, _ in h.psique:
            psique.setdefault(quien, []).append(f"{'desea' if tipo == 'deseo' else 'teme' if tipo == 'miedo' else tipo}"
                                                f" {texto}")
        L = [f"La novela: «{h.titulo}». {desc.get('idea', '')}".strip(), "", "Personajes:"]
        for p in h.personajes:
            edad = gente.get(p, {}).get("edad")
            rasgos = "; ".join(x for x in (desc.get(p), *psique.get(p, [])) if x)
            L.append(f"- {p}" + (f" ({edad})" if edad else "") + (f": {rasgos}" if rasgos else ""))
        L += ["", f"Escena {ids.index(escena) + 1} de {len(ids)}: «{e.titulo}»" +
              (f", del capítulo «{e.capitulo}»" if e.capitulo else "") + "."]
        if info.get("cuando"):
            L.append(f"Cuándo: {info['cuando']}.")
        presentes, cuenta = [], []
        for piezas, _ in e.debe:
            if piezas[0] == "en":
                padre = h.lugares.get(piezas[1])
                L.append(f"Dónde: {piezas[1]}" + (f" (en {padre})" if padre else "") + ".")
            elif piezas[0] == "presentes":
                presentes = [x.strip(",") for x in piezas[1:]]
            else:
                cuenta.append(explicar(piezas, h, desc))
        if presentes:
            L.append(f"En la escena están: {', '.join(presentes)}. Nadie más aparece ni habla.")
        if info.get("que_pasa"):
            L.append(f"Lo que pasa: {info['que_pasa']}")
        if cuenta:
            L += ["Tiene que quedar contado:"] + [f"- {x}" for x in cuenta]
        saben = [f"- {p}: " + "; ".join(f"«{s}»" for s in gente[p]["sabe"]) for p in presentes
                 if gente.get(p, {}).get("sabe")]
        if saben:
            L += ["Lo que ya sabe cada uno al empezar (lo demás no lo sabe):"] + saben
        llevan = [f"- {p}: {', '.join(gente[p]['lleva'])}" for p in presentes if gente.get(p, {}).get("lleva")]
        if llevan:
            L += ["Lo que lleva cada uno:"] + llevan
        lector = (st.get("lector") or {}).get("sabe") or []
        if lector:
            L.append("El lector ya sabe: " + "; ".join(f"«{x}»" if isinstance(x, str) else str(x) for x in lector))
        if st.get("anterior"):
            a = st["anterior"]
            L += ["", f"Así acaba la escena anterior («{a['titulo']}»):", a["final"]]
        L += ["", f"Escribe la escena entera, de unas {self.palabras} palabras."]
        return "\n".join(L)

    def poner(self, escena, prosa, lineas):
        """Escribe la escena con sus anotaciones y devuelve (resultado del arnés, problemas que puede arreglar)."""
        r = self.arn.escribir(self.proyecto, escena, prosa + "\n\n" + "\n".join(lineas))
        if not r.get("guardado"):
            raise g.ErrorGhost(f"la escena {escena} no se pudo guardar: {r.get('error')}")
        problemas = [{"motivo": f"Choca con el resto del libro: {a['motivo']}", "cita": None}
                     for a in r.get("en_esta_escena", [])]
        problemas += [{"motivo": p, "cita": None} for p in r.get("pistas", [])
                      if "presentes" in p and not p.startswith("Sin anotar")]
        problemas += [{"motivo": x["motivo"], "cita": x.get("cita") or None} for x in r.get("estilo", [])]
        otras = {k: anotaciones.limpiar(v) for k, v in self.prosas().items() if k != escena}
        problemas += [{"motivo": f"Esta frase repite casi igual otra de la escena {donde}: di otra cosa, o devuélvela "
                                 "vacía.", "cita": f} for f, donde in copiadas(prosa, otras)]
        return r, problemas

    def arreglar(self, mensajes, prosa, problemas, semilla):
        """(texto nuevo, cómo): frase a frase si todo lo que hay que arreglar tiene su sitio en el texto (así no se
        estropea lo demás); la escena entera si algo es de toda la escena (un choque, alguien que falta)."""
        sitios = [localizar(prosa, p["cita"], p["motivo"]) if p.get("cita") else [] for p in problemas]
        if all(sitios):
            return self.pulir(mensajes, prosa, problemas, sitios, semilla), "Pulida"
        return self.reescribir(mensajes, prosa, problemas, semilla), "Reescrita"

    def pulir(self, mensajes, prosa, problemas, sitios, semilla):
        fs = frases(prosa)
        marcadas = {}
        for p, ks in zip(problemas, sitios):
            for k in ks[:4]:
                marcadas.setdefault(k, []).append(p["motivo"])
        lista = [f"{k}. «{fs[k][1]}»\n   Problema: " + " / ".join(dict.fromkeys(m)) for k, m in sorted(marcadas.items())]
        pedido = ("La escena tal como está:\n\n" + prosa + "\n\nEstas frases tienen problemas:\n\n" +
                  "\n".join(lista[:14]) + "\n\nReescribe cada una (con su número) para corregir su problema, sin "
                  "cambiar lo que pasa, quién habla ni el tono, y sin repetir palabras de las frases vecinas. Si una "
                  "frase sobra, devuélvela vacía. Devuelve JSON: {\"frases\": [{\"n\": número, \"nueva\": frase}]}.")
        cambios = {}
        for x in self.modelo.frases(mensajes[:1] + [{"role": "user", "content": pedido}], semilla):
            n, nueva = x.get("n"), limpiar_prosa(str(x.get("nueva") or "")).replace("\n", " ").strip()
            if isinstance(n, int) and n in marcadas and len(nueva) <= 3 * len(fs[n][1]) + 40:
                cambios[n] = nueva
        return sustituir(prosa, cambios) if cambios else ""

    def reescribir(self, mensajes, prosa, problemas, semilla):
        texto = lambda p: f"«{p['cita']}»: {p['motivo']}" if p.get("cita") else p["motivo"]
        pedido = ("Reescribe la escena entera corrigiendo esto, sin cambiar lo que pasa ni quién está:\n" +
                  "\n".join(f"- {texto(x)}" for x in problemas[:12]) +
                  "\nSi el texto cuenta algo que la escena no pide (un secreto, una muerte, un objeto que cambia de "
                  "manos), quítalo. Devuelve solo la prosa.")
        return self.modelo.prosa(mensajes + [{"role": "assistant", "content": prosa},
                                             {"role": "user", "content": pedido}], self.palabras, semilla)

    def escribir_escena(self, escena):
        ghost = self.ghost()
        h = g.leer(ghost)
        st = self.arn.estado(self.proyecto, escena)
        lineas = anotar(h, ghost, escena)
        mensajes = [{"role": "system", "content": ESCRIBE},
                    {"role": "user", "content": self.contexto(h, ghost, escena, st)}]
        prosa = self.modelo.prosa(mensajes, self.palabras)
        if len(prosa.split()) < 40:
            prosa = self.modelo.prosa(mensajes, self.palabras, semilla=2)
        if not prosa.strip():
            raise g.ErrorGhost(f"el modelo no escribió nada para la escena {escena}")
        r, problemas = self.poner(escena, prosa, lineas)
        self.decir(f"  Escrita: {r['palabras']} palabras, " + ("compila" if r["compila"] else "NO compila") +
                   f", {len(problemas)} cosa{'s' if len(problemas) != 1 else ''} por pulir.")
        for ronda in range(self.rondas):
            if not problemas:
                break
            nueva, como = self.arreglar(mensajes, prosa, problemas, semilla=3 + ronda)
            if not nueva.strip():
                continue
            r2, problemas2 = self.poner(escena, nueva, lineas)
            if len(problemas2) < len(problemas) and r2["compila"] >= r["compila"]:
                self.decir(f"  {como}: {len(problemas)} → {len(problemas2)} por pulir.")
                prosa, r, problemas = nueva, r2, problemas2
            else:
                self.decir(f"  {como}, no mejora ({len(problemas2)}): me quedo con la anterior.")
                r, problemas = self.poner(escena, prosa, lineas)
        if not r["compila"]:
            self.problemas.append(f"La escena {escena} no compila: " +
                                  "; ".join(a["motivo"] for a in r.get("en_esta_escena", [])))
        return mensajes, prosa, lineas

    # -- 3. la revisión

    def revisar(self, escena, mensajes=None, prosa=None, lineas=None):
        r = self._revisar(escena)
        if r is None:
            return
        abiertos = r["abiertos"]
        self.decir(f"  Revisada: {len(abiertos)} hallazgo{'s' if len(abiertos) != 1 else ''} del auditor, el crítico "
                   "y el estilo.")
        if prosa is None:
            ghost = self.ghost()
            h = g.leer(ghost)
            st = self.arn.estado(self.proyecto, escena)
            lineas = anotar(h, ghost, escena)
            prosa = anotaciones.limpiar(self.prosas()[escena]).strip()
            mensajes = [{"role": "system", "content": ESCRIBE},
                        {"role": "user", "content": self.contexto(h, ghost, escena, st)}]
        for ronda in range(self.rondas):
            if not abiertos:
                break
            h = g.leer(self.ghost())
            problemas = [para_el_modelo(x, h) for x in abiertos]
            nueva, como = self.arreglar(mensajes, prosa, problemas, semilla=7 + ronda)
            if not nueva.strip():
                continue
            self.poner(escena, nueva, lineas)
            r2 = self._revisar(escena)
            if r2 is not None and len(r2["abiertos"]) < len(abiertos):
                self.decir(f"  {como} tras la revisión: {len(abiertos)} → {len(r2['abiertos'])} hallazgos.")
                prosa, abiertos = nueva, r2["abiertos"]
            else:
                self.decir(f"  {como} tras la revisión, no mejora: vuelvo a la anterior.")
                self.poner(escena, prosa, lineas)
                self._revisar(escena)
        if abiertos:
            self.problemas.append(f"La escena {escena} queda con {len(abiertos)} hallazgo(s) abiertos: mira «Pulir la "
                                  "escena» en la app.")

    def _revisar(self, escena):
        for _ in range(2):
            r = self.arn.revisar(self.proyecto, escena)
            if not r.get("error"):
                return r
        self.problemas.append(f"La revisión de la escena {escena} no terminó: {r.get('error')}")
        return None

    # -- todo

    def escribir_todo(self):
        h = g.leer(self.ghost())
        ids = list(h.escenas)
        for n, escena in enumerate(ids, 1):
            prosas = self.prosas()
            e = h.escenas[escena]
            if escena not in prosas:
                self.decir(f"Escena {escena} ({n}/{len(ids)}): «{e.titulo}»")
                mensajes, prosa, lineas = self.escribir_escena(escena)
                if self.con_revision:
                    self.revisar(escena, mensajes, prosa, lineas)
            elif self.con_revision:
                _, sin_revisar = self.arn._hallazgos(self.proyecto, self.arn._probar(self.ghost(),
                                                                                       self._md())[0], prosas, escena)
                if escena in sin_revisar:
                    self.decir(f"Escena {escena} ({n}/{len(ids)}): «{e.titulo}», ya escrita; la reviso.")
                    self.revisar(escena)

    def _md(self):
        rm = self.arn.carpeta / f"{self.proyecto}.md"
        return rm.read_text(encoding="utf-8") if rm.is_file() else ""

    def resumen(self):
        c = self.arn.comprobar(self.proyecto)
        self.decir("")
        self.decir(f"«{c['titulo']}»: {c['escritas']} de {c['escenas_en_plan']} escenas, {c['palabras']} palabras.")
        self.decir(f"Compila: {'sí' if c['compila'] else 'no'} · completa: {'sí' if c['completa'] else 'no'} · "
                   f"terminado: {'sí' if c['terminado'] else 'no'}.")
        rev = c["revision"]
        if rev["abiertos"] or rev["sin_revisar"]:
            tipos = ", ".join(f"{k} {v}" for k, v in rev["por_tipo"].items())
            self.decir(f"Por pulir: {rev['abiertos']} hallazgos ({tipos})" +
                       (f"; sin revisar con IA: escenas {', '.join(rev['sin_revisar'])}" if rev["sin_revisar"] else "")
                       + ".")
        for a in c["avisos"][:10]:
            self.decir(f"Aviso: {a['motivo']}")
        for p in c["pendiente"][:10]:
            self.decir("Pendiente: " + (p.get("falta") or p.get("motivo") or ""))
        for p in self.problemas:
            self.decir(p)
        self.decir(f"Ábrelo en Ghostwriter: {self.proyecto}.ghost, en {self.arn.carpeta}.")
        return 0 if c["compila"] and c["completa"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="El escritor local de Ghostwriter: un modelo de Ollama planea y escribe "
                                             "una novela a través del arnés. Nada sale del equipo.")
    ap.add_argument("carpeta", help="la carpeta de las historias")
    ap.add_argument("proyecto", help="nombre del proyecto: letras, números, - o _")
    ap.add_argument("--idea", help="de qué va el libro (para un proyecto nuevo o sin plan)")
    ap.add_argument("--escenas", type=int, default=6)
    ap.add_argument("--palabras", type=int, default=500, help="palabras por escena, más o menos")
    ap.add_argument("--modelo", default=MODELO)
    ap.add_argument("--sin-revision", action="store_true", help="sin auditor ni crítico (más rápido)")
    ap.add_argument("--rondas", type=int, default=2, help="arreglos por escena tras cada comprobación")
    ap.add_argument("--intentos", type=int, default=5, help="versiones del plan antes de rendirse")
    a = ap.parse_args(argv)
    decir = lambda t: print(t, flush=True)
    carpeta = Path(a.carpeta).expanduser()
    if not carpeta.is_dir():
        print(f"no existe la carpeta {carpeta}", file=sys.stderr)
        return 2
    try:
        extraer.comprobar_ia(a.modelo)
        if not a.sin_revision:
            extraer.comprobar_ia(revision.REVISOR)
        arn = arnes.Arnes(carpeta)
        esc = Escritor(arn, a.proyecto, Modelo(a.modelo), a.palabras, max(0, a.rondas), not a.sin_revision, decir)
        if not esc.tiene_plan():
            if not a.idea:
                print("Este proyecto aún no tiene plan: dime de qué va con --idea.", file=sys.stderr)
                return 2
            if not esc.planear(a.idea, max(1, a.escenas), max(1, a.intentos)):
                return 1
        elif a.idea:
            decir("El proyecto ya tiene plan: sigo con él (la idea nueva no se usa; cambia el plan en la app).")
        esc.escribir_todo()
        return esc.resumen()
    except g.ErrorGhost as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nParado. Lo escrito se queda; vuelve a llamarme para seguir.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
