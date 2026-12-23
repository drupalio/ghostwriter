#!/usr/bin/env python3
"""El asistente: contesta preguntas sobre una historia o una saga con el modelo local, consultando el grafo.

    python asistente.py HISTORIA.ghost "¿Quién sabe lo de la venta antes de la escena 13?"
    python asistente.py OBRA.saga "¿Qué no encaja entre los dos libros?" [--consultas]

Solo lee: no cambia nada. El modelo corre en Ollama, en este equipo, y todo pasa por extraer.charlar: la novela no sale
de aquí. El modelo propone la respuesta y el programa la repasa: si nombra una escena que no ha mirado, se la enseña y
le pide que corrija; si nombra algo que no existe y no lo quita, se avisa al escritor.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import anotaciones
import extraer
import ghostwriter as g
import grafo
import saga

PASOS = 8                 # rondas de consultas antes de contestar
TOPE_RESULTADO = 7000     # caracteres de cada consulta que lee el modelo
TOPE_ENTRADA = 4500       # caracteres de cada ficha que se le da ya mirada
TOPE_CATALOGO = 8000      # caracteres de la lista de elementos que va en las instrucciones
TOPE_CHARLA = 60000       # caracteres de toda la conversación: por encima, se sueltan las consultas más viejas
TOPE_RESPUESTA = 1200     # tokens
TOPE_PENSANDO = 4000      # tokens, contando lo que piensa
TOPE_REPASO = 5           # escenas que se le enseñan al repasar
ANTES = 4                 # preguntas anteriores que recuerda
CLASES = {"choque": "Contradicción", "hueco": "Sin explicar", "cita": "Revisar", "pendiente": "Pendiente",
          "saga": "No encaja con otro libro"}
ORDEN = ("libro", "personaje", "secreto", "hilo", "objeto", "lugar", "suceso", "trasfondo", "capitulo", "escena")
FRASES = ("secreto", "hilo", "suceso")  # su nombre es una frase entera
CITA = re.compile(r"[\[(]\s*((?:" + "|".join((*grafo.TIPOS, "impacto", "historial", "relacion")) +
                  r"):[^\[\]\n]+?)\s*(?:\]|\)(?!\w))")
LISTA = r"\d+\w*(?:(?:\s*,\s*|\s+[yeo]\s+)\d+\w*)*"  # «7, 8 y 20»
ESCENAS = re.compile(rf"\bescenas?\s+({LISTA})(?:\s+(?:del\s+libro\s+(\d+)|de\s+«([^»\n]+)»))?", re.I)
MENTIRAS = re.compile(r"\b(mient|minti|menti|engan|verdad|fals|version|cree\b|creen\b|creia|creyo)")
MUERTE = re.compile(r"\b(muer|muri|mata|fallec)")
CAMBIO = re.compile(r"\b(releer|cambi|si no|si nunca|hubiera|hubiese|muriera|muriese)")
SE_LLAMA = re.compile(r"\b(llama|llamaba|nombre|nombra)")
VACIAS = {"llega", "saber", "sabe", "sabia", "quien", "donde", "cuand", "algun", "tiene", "estab", "hacer", "puede", "sobre",
          "entre", "desde", "hasta", "despu", "antes", "nunca", "siemp", "porqu", "libro", "escen"}  # no dicen de qué se habla
AL_REVES = {**dict.fromkeys(("madre", "padre"), ("hijo", "hija", "hijos")), "esposa": ("esposo", "marido"),
            "esposo": ("esposa", "mujer"), **dict.fromkeys(("tio", "tia"), ("sobrino", "sobrina", "sobrinos")),
            **dict.fromkeys(("abuelo", "abuela"), ("nieto", "nieta", "nietos")),
            **dict.fromkeys(("hermano", "hermana"), ("hermano", "hermana"))}  # Ana es madre de Eva: Eva es su hija
ORDEN_LIBROS = re.compile(r"\b(antes|despues|primer\w*|orden|epoca|cuando|ano|anos|cuantos)\b")
QUIEN_SABE = re.compile(r"\bquien(es)?\b.*\b(sab|conoc|enter)")
QUITADA = "(Consulta quitada por espacio: repítela si la necesitas.)"

SISTEMA = """Ayudas a un escritor con su novela y contestas a sus preguntas sobre ella. Todo lo de la novela (personajes, \
lugares, objetos, secretos, hilos, escenas) está en un grafo que consultas con las herramientas.

Cómo trabajar:
- Consulta antes de contestar. No contestes de memoria ni inventes: si las consultas no lo dicen, dilo.
- Los identificadores son tipo:nombre, como en la lista de abajo. Si no encuentras uno, usa «buscar».
{como}
- Antes de contar cómo o por qué pasa algo en una escena, mírala con «ver».
- «Al empezar la escena» dice lo que cada uno sabe y lleva ANTES de esa escena; lo que pasa en ella está en «Qué pasa».
- Si la pregunta da por hecho algo que no pasa en la novela, dilo.
- No puedes cambiar la novela: propones, y el escritor decide.

Cómo contestar:
- En español, breve y concreto, en frases normales, sin tablas ni títulos. Solo lo que se pregunta, sin ofrecerte a más.
- Di en qué escena pasa cada cosa, con su número: «en la escena {ej}»."""
COMO_HISTORIA = """- Quién es alguien, con quién se relaciona, en qué escenas sale: «ver» su ficha (personaje:…).
- Qué pasa en una escena: «ver» escena:{ej}; su texto, «leer». Quién sabe un secreto y desde cuándo: «ver» secreto:…
- Dónde está cada uno, qué edad tiene, qué sabe y qué lleva al empezar una escena: «estado».
- Qué pasaría si algo cambia, o qué hay que releer: «impacto» sobre la escena donde pasa y sobre el personaje.
- Si hay contradicciones o algo pendiente: «avisos». Es quien lo decide: si no da un aviso, no hay error.
- Qué ha cambiado desde la última versión guardada: «cambios»."""
COMO_SAGA = """- Es una saga: varios libros. En los identificadores, la escena lleva su libro delante: escena:L2-3 es la \
escena 3 del libro 2, y así hay que decirla.
- Un libro entero: «ver» libro:2. Quién es alguien y en qué libros sale: «ver» su ficha (personaje:…).
- Qué pasa en una escena: «ver» escena:{ej}; su texto, «leer». Quién sabe un secreto y desde cuándo: «ver» secreto:…
- Si algo no encaja entre los libros: «avisos». Es quien lo decide: si no da un aviso, no hay error.
- Qué pasaría si algo cambia, también en otros libros: «impacto» sobre la escena donde pasa y sobre el personaje."""
CORRIGE = """Tu respuesta nombra cosas que no existen en la novela: {malas}. Contesta otra vez a «{pregunta}» solo con \
lo que dicen las consultas; si algo no consta, dilo. Da solo la respuesta, sin hablar de esta corrección."""
MIRA = """Además de lo que ya has visto, esto es lo que pasa de verdad en las escenas que vienen al caso, en orden:

{escenas}

Contesta a «{pregunta}» solo con lo que dicen las consultas y estas escenas. Cuenta las cosas como pasan ahí: quién lo \
hace, cómo y por qué. Sé breve: si algo no lo dicen, no lo pongas ni lo supongas. Si la pregunta da por hecho algo que en esta \
historia no pasa, empieza por decirlo."""
BREVE = ("Contesta en una a tres frases, solo con hechos que consten arriba o en tus consultas. No añadas motivos, "
         "sentimientos ni consecuencias de tu cosecha.")
CONSULTA = "Antes de contestar, consulta la novela con las herramientas: busca de qué trata la pregunta y míralo."
YA = "Contesta ya a la pregunta con lo que has consultado, sin más consultas."

_T = {"type": "string"}
HERRAMIENTAS = [
    ("ver", "Una ficha o una vista de la novela. Cada nombre lleva detrás, entre corchetes, el identificador que puedes "
            "pedir después.",
     {"que": {**_T, "description": "Un identificador (personaje:…, escena:…, objeto:…, secreto:…, hilo:…, lugar:…, "
                                   "capitulo:…), «historia» para verla entera, o una capa: capa:tiempo, "
                                   "capa:personajes, capa:objetos, capa:saber, capa:trama (con las reglas)."}}, ["que"]),
    ("buscar", "El identificador de algo por su nombre.", {"nombre": _T}, ["nombre"]),
    ("leer", "El texto de una escena, como lo leerá el lector.", {"escena": _T}, ["escena"]),
    ("estado", "Al empezar una escena: dónde está cada uno, su edad, qué sabe, qué lleva, qué heridas tiene, qué sabe el "
               "lector y qué hilos siguen abiertos.", {"escena": _T}, ["escena"]),
    ("impacto", "Qué escenas habría que releer si cambia algo, y por qué.",
     {"que": {**_T, "description": "Un identificador: la escena donde pasa, un personaje, un objeto…"}}, ["que"]),
    ("avisos", "Las contradicciones, lo que queda sin explicar y lo pendiente.", {}, []),
    ("cambios", "Qué ha cambiado desde la última versión guardada y qué hay que releer.", {}, []),
]
SOLO_HISTORIA = ("estado", "cambios")
PRUEBAN = ("impacto", "avisos", "cambios")  # dicen el porqué de cada escena: nombrarlas después no pide mirarlas


class Parada(Exception):
    """El escritor ha pedido parar."""


def _corto(texto, tope):
    return texto if len(texto) <= tope else texto[:tope].rsplit("\n", 1)[0] + "\n… (cortado: pide algo más concreto)"


class Asistente:
    def __init__(self, taller, archivo, modelo=None, mundo=None, avisa=None, sigue=None, pensar=False):
        """«avisa(consulta)» se llama en cada consulta, para contarlo; «sigue()» dice si hay que continuar. Con
        «pensar», el modelo razona antes de contestar: acierta más y tarda unas cinco veces más."""
        self.pensar = pensar
        self.taller, self.archivo, self.mundo = taller, archivo, mundo
        self.modelo = modelo or extraer.MODELO
        self.avisa, self.sigue = avisa or (lambda t: None), sigue or (lambda: True)
        self.es_saga = archivo.endswith(saga.EXTENSION)
        with taller.turno:  # Z3, de uno en uno; entre consulta y consulta, la app sigue atendiendo
            gr = taller._grafo(archivo, mundo)
        self.nodos, self.aristas, self.lectura = dict(gr.nodos), list(gr.aristas), list(gr.lectura)
        self.prosa, self.dicha, self.cronologia = gr.prosa, gr.dicha, list(gr.cronologia)
        self.nombrados = gr.saga.nombrados if gr.saga else {}
        self.epocas = {b.numero: x for b in gr.saga.libros if (x := gr.epoca(b.numero))} if gr.saga else {}
        self.dudosos = {p: m for p, _, m, _ in taller._saga(archivo, mundo)["dudas"]} if self.es_saga else {}
        self.libros = {n["numero"]: n for n in self.nodos.values() if n["tipo"] == "libro"}
        self.escenas = {n["clave"] for n in self.nodos.values() if n["tipo"] == "escena"}
        self.campos = {n: (c, o) for n, _, c, o in HERRAMIENTAS if not (self.es_saga and n in SOLO_HISTORIA)}
        self.herramientas = [{"type": "function", "function": {
            "name": n, "description": d, "parameters": {"type": "object", "properties": c, "required": o}}}
            for n, d, c, o in HERRAMIENTAS if n in self.campos]

    # -- lo que sabe antes de empezar

    def nombre(self, ident):
        n = self.nodos[ident]
        if not self.es_saga:
            return n["nombre"]
        return saga.legible(re.sub(r"^L\d+-" if n["tipo"] == "escena" else r"^L\d+ · ", "", n["nombre"]), {})

    def _titulo(self, ident):
        return re.sub(r"^\S+\. ", "", self.nombre(ident))

    def catalogo(self):
        """Cada cosa con su identificador, para que el modelo no tenga que adivinarlo. Las escenas, al final: si no
        caben todas, ya las encontrará con «buscar»."""
        partes = [f"La novela es «{self.nodos['historia']['nombre']}». Identificadores:"]
        for tipo in ORDEN:
            for i, n in self.nodos.items():
                if n["tipo"] == tipo:
                    nombre = self._titulo(i) if tipo == "escena" else self.nombre(i)  # el número ya está en el id
                    partes.append(f"[{i}]" + ("" if nombre == n["clave"] else f" {nombre}") +
                                  (f" (también se llama {grafo.con_y(n['tambien'])})" if n.get("tambien") else "") +
                                  (f" ({grafo.decir_epoca(self.epocas[n['numero']]).lower()})" if tipo == "libro" and
                                   n["numero"] in self.epocas else ""))
        if len(self.epocas) > 1:
            orden = sorted(self.epocas, key=self.epocas.get)
            partes.insert(1, f"Los libros se leen por su número; por cuándo pasan, van así: {', '.join(map(str, orden))}.")
        return _corto("\n".join(partes), TOPE_CATALOGO)

    def instrucciones(self):
        ej = next((n["clave"] for n in self.nodos.values() if n["tipo"] == "escena"), "1")
        como = (COMO_SAGA if self.es_saga else COMO_HISTORIA).format(ej=ej)
        return SISTEMA.format(como=como, ej="3 del libro 2" if self.es_saga else ej) + "\n\n" + self.catalogo()

    # -- las consultas

    def consultar(self, nombre, args):
        """Una consulta del modelo. Los errores vuelven como texto: que los lea y corrija."""
        if nombre not in self.campos:
            return f"No existe la herramienta «{nombre}». Las que hay: {', '.join(self.campos)}."
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except ValueError:
                return "Error: los argumentos no son JSON."
        campos, obligados = self.campos[nombre]
        args = {k: str(v).strip().strip("[]") for k, v in args.items() if k in campos and v not in (None, "")} \
            if isinstance(args, dict) else {}
        faltan = [k for k in obligados if not args.get(k)]
        if faltan:
            return f"Error: a «{nombre}» le falta «{faltan[0]}»."
        try:
            with self.taller.turno:
                texto = getattr(self, "_" + nombre)(**args)
        except (g.ErrorGhost, grafo.ErrorGrafo, KeyError, ValueError, TypeError, OSError) as e:
            return f"Error: {e}"
        if nombre in PRUEBAN:
            self.miradas |= set(self.citadas(texto))
        return _corto(texto, TOPE_RESULTADO)

    def _vista(self, vista, args=None):
        d = self.taller.grafo({"archivo": self.archivo, "vista": vista, "args": args, "mundo": self.mundo})
        if vista == "escena":
            self.miradas.add(args)
        return d

    def _ver(self, que):
        return grafo.a_ia(self._vista(*grafo.destino(self._ident(que))))

    def _buscar(self, nombre):
        xs = self.taller.grafo_buscar({"archivo": self.archivo, "q": nombre, "mundo": self.mundo})
        return "\n".join(f"{self.nombre(x['id'])} ({x['tipo']}) [{x['id']}]" for x in xs) or "Nada con ese nombre."

    def _impacto(self, que):
        return grafo.a_ia(self._vista("impacto", self._ident(que).removeprefix("impacto:")))

    def _cambios(self):
        return grafo.a_ia(self._vista("revisar"))

    def _leer(self, escena):
        eid = self._escena(escena)
        g.conocido(eid, self.escenas, "escena")
        archivo, local = self.archivo, eid
        if self.es_saga:
            libro, local = saga.de_escena(eid)
            archivo = self.libros[libro]["archivo"]
        prosa = dict(extraer.partir(anotaciones.limpiar(self.taller._todo(self.taller.ruta(archivo))[2]))).get(local)
        if not (prosa or "").strip():
            raise g.ErrorGhost("esa escena todavía no tiene texto")
        self.miradas.add(eid)
        return prosa.strip()

    def _estado(self, escena):
        eid = self._escena(escena)
        ruta = self.taller.ruta(self.archivo)
        d = self.taller.estado_en({"archivo": self.archivo, "ghost": ruta.read_text(encoding="utf-8"), "escena": eid})
        self.miradas.add(eid)
        def y(xs):
            return "; ".join(xs)
        lineas = [f"Al empezar la escena {eid}, «{d['titulo']}» ({d['cuando'] or 'sin fecha'}, "
                  f"{d['lugar'] or 'sin lugar'}). En escena: {', '.join(d['presentes']) or 'nadie'}."]
        for p in d["gente"]:
            lineas.append(f"{' / '.join([p['personaje'], *p.get('tambien', [])])} [personaje:{p['personaje']}]: {p['edad']}; {p['donde']}" +
                          "".join(f"; {que}: {y(p[k])}" for k, que in
                                  (("lleva", "lleva"), ("sufre", "sufre"), ("sabe", "sabe"),
                                   ("cree", "no sabe la verdad y cree")) if p.get(k)))
        lineas.append(f"El lector sabe: {y(d['lector']['sabe'] + d['lector'].get('mismos', [])) or 'nada todavía'}")
        if d["lector"].get("cree"):
            lineas.append(f"Al lector le han contado otra cosa, y no sabe la verdad: {y(d['lector']['cree'])}")
        lineas.append(f"Hilos abiertos: {y(d['lector']['hilos']) or 'ninguno'}")
        return "\n".join(lineas)

    def _avisos(self):
        h = self.taller.historia_saga(self.archivo) if self.es_saga else self.taller.historia(self.archivo)
        lineas = []
        for a in h["avisos"]:
            if a["clase"] in CLASES:
                donde = f" [escena:{a['escena']}]" if a.get("escena") else ""
                pista = f" Cómo arreglarlo: {a['pista']}." if a.get("pista") else ""
                lineas.append(f"- {CLASES[a['clase']]}: {a['motivo']}{donde}.{pista}")
        hechos = sum(a["clase"] == "intencional" for a in h["avisos"])
        if hechos:  # sin contarlas: el modelo mezclaría sus motivos con los avisos de verdad
            lineas.append(f"(Otras {hechos} cosas que chocan son a propósito: el escritor lo ha dejado dicho.)")
        for b in h["saga"]["libros"] if self.es_saga else ():
            lineas += [f"- Contradicción dentro del libro {b['numero']}, «{b['titulo']}»: {m}." for m in b["contradicciones"]]
        for x in h["saga"]["dudas"] if self.es_saga else ():
            lineas.append(f"(Duda para el escritor, no es un error: {x['nombre']} podría ser dos personas con el mismo "
                          f"nombre. {x['motivo']}.)")
        for x in () if self.es_saga else h["senales"]["recibidas"]:
            if x["tipo"] == "cambio":  # los choques ya van arriba
                de = " y ".join(f"el libro {y['numero']}, «{y['titulo']}»" for y in x["de"])
                lineas += [f"- Ha cambiado algo en {de}, que este libro usa: {c['texto']}." +
                           (f" Relee la escena {grafo.con_y(c['escenas'])}." if c["escenas"] else "") for c in x["cosas"]]
        entre = " entre los libros" if self.es_saga else ""
        return "\n".join(lineas) if any(l.startswith("- ") for l in lineas) else \
            "\n".join([f"No hay ninguna contradicción ni nada pendiente{entre}.", *lineas])

    def _escena(self, que):
        """La escena que pide el modelo, por su clave: «8», «escena 8», «escena:8», «3 del libro 2»."""
        return self._ident("escena:" + re.sub(r"^\s*(?:la\s+)?escena[:\s]+", "", str(que), flags=re.I)).partition(":")[2]

    def _ident(self, que):
        """Lo que escribe el modelo, llevado a un identificador que exista: «Clara», «escena 8», «escena:8»…"""
        que = str(que).strip().strip("[]").strip()
        m = re.fullmatch(r"escena[:\s]+(\S+)(?:\s+del\s+libro\s+(\d+))?", que, re.I)
        if m:
            return f"escena:L{m[2]}-{m[1]}" if m[2] else f"escena:{m[1]}"
        tipo, _, clave = que.partition(":")
        if clave and que not in self.nodos:  # «personaje:Emilio», que en la saga es el Narrador
            return next((i for i, n in self.nodos.items() if n["tipo"] == tipo and clave in n.get("tambien", ())), que)
        if clave or que in ("historia", "revisar", "lector"):
            return que
        iguales = [i for i, n in self.nodos.items()
                   if grafo._llano(que) in map(grafo._llano, (n["clave"], *n.get("tambien", ())))]
        return iguales[0] if len(iguales) == 1 else que

    # -- la conversación

    def preguntar(self, pregunta, antes=()):
        """{«texto»: la respuesta, «dudas»: lo que nombra y no existe, «consultas»: qué miró}."""
        pregunta = " ".join(str(pregunta or "").split())[:2000]
        if not pregunta:
            raise g.ErrorGhost("escribe una pregunta")
        self.consultas, self.miradas, self.leidas = [], set(), []
        self.mensajes = [{"role": "system", "content": self.instrucciones()}]
        for x in list(antes)[-ANTES:]:
            self.mensajes += [{"role": "user", "content": str(x["pregunta"])[:1000]},
                              {"role": "assistant", "content": str(x["respuesta"])[:2000]}]
        entrada = self._de_entrada(pregunta)
        self.mensajes.append({"role": "user", "content": f"{entrada}{BREVE}\n\nPregunta: {pregunta}" if entrada else pregunta})
        texto = self._ronda()
        if not self.consultas:  # ha contestado de memoria, con lo que le sonaba de la lista
            self.mensajes.pop()
            self.mensajes.append({"role": "user", "content": CONSULTA})
            texto = self._ronda()
        escenas = self._sin_mirar(texto)
        if escenas:  # sin su borrador delante: si lo ve, lo repite aunque el texto diga otra cosa
            self._anotar("Comprueba " + self._decir_escenas(escenas) + " antes de contestar")
            self.mensajes.pop()
            self.mensajes.append({"role": "user", "content": MIRA.format(
                escenas="\n\n".join(self._resumen(e) for e in sorted({*self.leidas, *escenas}, key=self._puesto)),
                pregunta=pregunta)})
            texto = self._charlar(False)["content"].strip() or texto
        malas = self.inventadas(texto)
        if malas:
            self._anotar("Corrige lo que no existe en la historia: " + ", ".join(malas))
            self.mensajes.append({"role": "user", "content": CORRIGE.format(malas=", ".join(malas), pregunta=pregunta)})
            texto = self._charlar(False)["content"].strip() or texto
        if not texto:
            raise g.ErrorGhost("el modelo no ha contestado nada: prueba a preguntarlo de otra forma")
        return {"texto": texto, "dudas": self.inventadas(texto), "consultas": self.consultas}

    def _de_entrada(self, pregunta):
        """Lo que el grafo dice de lo que nombra la pregunta: la relación entre dos personajes, la ficha de uno, una
        escena, un secreto o un objeto. Se lo damos ya mirado, porque el modelo no siempre mira lo que toca."""
        nombra = [t["ir"] for fila in self.trozos(pregunta) for t in fila if isinstance(t, dict)] + self._en_minusculas(pregunta)
        gente = [i for i in dict.fromkeys(nombra) if i.startswith("personaje:")]
        familia = self._parientes(pregunta, gente)
        gente = [*gente, *familia][:3]
        llano = grafo._llano(pregunta)
        vistas = [("relacion", f"{a}|{b}") for n, a in enumerate(gente) for b in gente[n + 1:]] or \
                 [("ficha", i) for i in gente]
        muerte = self._su_muerte(gente) if MUERTE.search(llano) else None
        if muerte and CAMBIO.search(llano):  # «si no muriera»: lo que cambia es esa escena, no todo lo que hizo antes
            vistas.append(("impacto", ("escena:" if muerte in self.escenas else "trasfondo:") + muerte))
            muerte = None
        vistas += [("escena", i.partition(":")[2]) for i in dict.fromkeys(nombra) if i.startswith("escena:")][:3]
        trata = self._de_que_trata(pregunta, familia)
        vistas += [("ficha", i) for i in trata]
        vistas += [("ficha", i) for i in familia if ("ficha", i) not in vistas][:1]
        partes = [f"En la pregunta, «{palabra}» es {self.nombre(i)}." for i, palabra in familia.items()]
        if len(self.epocas) > 1 and re.search(r"\blibros?\b", llano) and ORDEN_LIBROS.search(llano):
            self._anotar("Mira cuándo pasa cada libro")
            orden = sorted(self.epocas, key=self.epocas.get)
            partes.append(f"La saga tiene {len(self.libros)} libros. Por cuándo pasan, del más antiguo al más reciente:\n" +
                          "\n".join(f"- Libro {self.nombre(f'libro:{n}')}: {grafo.decir_epoca(self.epocas[n]).lower()}"
                                    for n in orden) + "\nSe leen por su número.")
        for vista, args in vistas:
            if vista == "relacion":
                self._anotar("Mira la relación entre " + grafo.con_y(self.nombre(i) for i in args.split("|")))
            elif vista == "impacto":
                self._anotar(f"Mira qué depende de {self._decir_escenas([args.partition(':')[2]])}")
            else:
                self._anotar(self._contar("ver", {"que": args if vista == "ficha" else f"escena:{args}"}))
            with self.taller.turno:
                d = self._vista(vista, args)
            partes.append(_corto(grafo.a_ia(d), TOPE_ENTRADA))
            for b in d["bloques"]:  # ahí ya dice qué cambió en cada escena y por qué
                if b["h"] == "Lo que sienten y cómo cambia":
                    self.miradas |= set(self.citadas(grafo.a_ia({"titulo": "", "bloques": [b]})))
            if vista == "impacto":
                self.miradas |= set(self.citadas(partes[-1]))
        if QUIEN_SABE.search(llano):
            suyas = [i.partition(":")[2] for i in dict.fromkeys(nombra) if i.startswith("escena:")]
            partes += [self._quien_sabe(i, suyas[0] if suyas else None, "despues de" in llano)
                       for i in trata if i.startswith("secreto:")][:1]
        partes += [t for i in gente if (t := self._tocayos(i))]
        if SE_LLAMA.search(llano):
            partes += [t for i in gente if (t := self._quien_lo_nombra(i))]
        if muerte:  # la última vez que sale y, si nadie lo cuenta en una escena, el trasfondo
            suyas = [a["escena"] for a in self.aristas if a["tipo"] == "está" and a["a"] == gente[0] and a.get("escena") in
                     self.escenas]
            self.leidas = ([] if muerte in self.escenas else suyas[-1:]) + [muerte]
            self._anotar("Lee " + self._decir_escenas(self.leidas))
            partes += [self._resumen(e) for e in self.leidas]
        mentiras = self._mentiras(gente) if MENTIRAS.search(grafo._llano(pregunta)) else ""
        if mentiras:
            self._anotar("Mira quién cuenta algo que no es verdad")
            partes.append(mentiras)
        if not muerte and re.search(r"\b(por qu[eé]|c[oó]mo|motivo|raz[oó]n)\b", pregunta, re.I):
            motivos = self._donde_se_cuenta(trata, gente)
            if motivos:
                self.leidas = motivos
                self._anotar("Lee " + self._decir_escenas(motivos))
                partes += [self._resumen(e) for e in motivos]
        return "Esto es lo que dice el grafo de lo que nombra la pregunta. Si no basta, consulta más.\n\n" + \
            "\n\n".join(partes) + "\n\n" if partes else ""

    def _en_minusculas(self, pregunta):
        """Los personajes que la pregunta nombra sin mayúscula o sin tilde: «el narrador», «rodrigo»."""
        dicho = grafo._llano(pregunta)
        return [i for i, n in self.nodos.items() if n["tipo"] == "personaje" and any(
            re.search(rf"(?<!\w){re.escape(grafo._llano(x))}(?!\w)", dicho) for x in (n["clave"], *n.get("tambien", ())))]

    def _puesto(self, e):
        """El sitio de una escena en el libro; un trasfondo va justo después de la última escena que le precede."""
        if e in self.lectura:
            return self.lectura.index(e), 0
        antes = [self.lectura.index(x) for x in self.cronologia[:self.cronologia.index(e)] if x in self.lectura]
        return (antes[-1] if antes else -1), 1

    def _parientes(self, pregunta, gente):
        """{personaje: palabra}: a quién se refiere «su abuela» cuando la pregunta nombra al nieto. La abuela es la madre
        de la madre o del padre, aunque nadie lo haya anotado."""
        dichas = set(re.findall(r"\w+", grafo._llano(pregunta)))
        lazos = {}  # personaje -> [(pariente, cómo lo llama)]
        for a in self.aristas:
            palabra, _, de = grafo._llano(a["tipo"]).rpartition(" ")
            if de == "de" and a["de"].startswith("personaje:") and a["a"].startswith("personaje:"):
                lazos.setdefault(a["a"], []).append((a["de"], (palabra,)))
                lazos.setdefault(a["de"], []).append((a["a"], AL_REVES.get(palabra, ())))
        salida = {}
        for i in gente:
            suyos = list(lazos.get(i, ()))
            for x, como in lazos.get(i, ()):
                if como in (("madre",), ("padre",)):
                    suyos += [(y, ("abuel" + ("a" if c == ("madre",) else "o"),)) for y, c in lazos.get(x, ())
                              if c in (("madre",), ("padre",))]
                elif como == AL_REVES["madre"]:
                    suyos += [(y, ("nieto", "nieta", "nietos")) for y, c in lazos.get(x, ()) if c == AL_REVES["madre"]]
            for x, como in suyos:
                if x not in gente and dichas & set(como):
                    salida.setdefault(x, next(p for p in como if p in dichas))
        return salida

    def _su_muerte(self, gente):
        """La escena o el trasfondo donde muere el primero de ellos que muere."""
        return next((a["escena"] for i in gente for a in self.aristas if a["tipo"] == "muere" and a["a"] == i), None)

    def _frase_con(self, ident, nombre):
        """(escena, frase) donde el texto nombra a alguien por primera vez con ese nombre, si está escrito."""
        libros = self.nombrados.get(self.nodos[ident]["clave"], {}).get(nombre)
        for e in self.lectura:
            if libros and saga.de_escena(e)[0] not in libros:
                continue
            m = re.search(rf"[^.!?\n]*(?<!\w){re.escape(nombre)}(?!\w)[^.!?\n]*[.!?]?", self.prosa.get(e) or "")
            if m:
                return e, _corto(m[0].strip(), 300)
        return None, None

    def _quien_lo_nombra(self, ident):
        """La primera vez que el texto usa cada uno de sus nombres: quién lo dice se ve en esa escena."""
        n, frases = self.nodos[ident], []
        for nombre in dict.fromkeys((*n.get("tambien", ()), n["clave"])):
            e, frase = self._frase_con(ident, nombre)
            if e:
                frases.append(f"- La primera vez que el texto dice «{nombre}» es en {self._decir_escenas([e])}: «{frase}»")
                self.leidas = [e] if not self.leidas else self.leidas
        if not frases:
            return ""
        self._anotar(f"Busca dónde se dice su nombre: {self._decir_escenas(self.leidas)}")
        return f"Cómo se le nombra ({self.nombre(ident)}):\n" + "\n".join(frases) + "\n\n" + self._resumen(self.leidas[0])

    def _tocayos(self, ident):
        """Los que se llaman igual en otro libro y no son la misma persona: el modelo los mezcla si nadie se lo dice."""
        if not self.es_saga:
            return ""
        def pila(i):
            return saga.DEL_LIBRO.sub("", self.nodos[i]["clave"])
        iguales = [i for i, n in self.nodos.items() if n["tipo"] == "personaje" and pila(i) == pila(ident)]
        if len(iguales) == 1:
            motivo = self.dudosos.get(pila(ident))
            return f"No está claro si {pila(ident)} es la misma persona en todos los libros, y el escritor no lo ha " \
                   f"dicho todavía. {motivo}." if motivo else ""
        self._anotar(f"Distingue a los que se llaman {pila(ident)}")
        lineas = []
        for i in iguales:
            libros = sorted({n for ns in self.nombrados.get(self.nodos[i]["clave"], {}).values() for n in ns})
            e, frase = self._frase_con(i, pila(i))
            lineas.append(f"- {pila(i)}, {'del libro' if len(libros) == 1 else 'de los libros'} {grafo.con_y(map(str, libros))}"
                          + (f". Así sale por primera vez: «{frase.rstrip('.')}»." if e else "."))
        return f"Ojo: {pila(ident)} es el nombre de {len(iguales)} personas distintas, y no hay que mezclarlas:\n" + \
            "\n".join(lineas)

    def saben(self, secreto, escena=None, incluida=False):
        """{quien: desde qué escena, o None si es desde el principio} de los que saben un secreto al empezar una escena
        (o al acabarla), o al final. El lector va por el orden del libro; los demás, por el de la historia."""
        salida = {}
        for orden, es_lector in ((self.cronologia, False), (self.lectura, True)):
            puesto = {e: k for k, e in enumerate(orden)}
            tope = puesto.get(escena, len(orden)) + incluida
            for a in self.aristas:
                if a["a"] == secreto and a["tipo"] in ("sabe", "descubre", "se entera") and \
                        (a["de"] == "lector") == es_lector and (a["de"] == "lector" or a["de"].startswith("personaje:")):
                    e = a.get("escena")
                    if (-1 if e is None else puesto.get(e, len(orden))) < tope and (
                            a["de"] not in salida or puesto.get(e, -1) < puesto.get(salida[a["de"]], -1)):
                        salida[a["de"]] = e
        return salida

    def _quien_sabe(self, secreto, escena, incluida):
        saben = self.saben(secreto, escena, incluida)
        def desde(i):
            m = self._su_muerte([i])
            muerto = m and (escena is None or self.cronologia.index(m) < self.cronologia.index(escena))
            return ("desde el principio" if saben[i] is None else "desde " + self._decir_escenas([saben[i]])) + \
                (f"; muere en {self._decir_escenas([m])}" if muerto else "")
        gente = [f"{self.nombre(i)} ({desde(i)})" for i in saben if i != "lector"]
        lector = f"El lector lo sabe {desde('lector')}." if "lector" in saben else "El lector todavía no lo sabe."
        cuando = "Al final" if escena is None else f"Al {'acabar' if incluida else 'empezar'} {self._decir_escenas([escena])}"
        return f"{cuando}, saben que «{self.nombre(secreto)}» {len(gente)} personajes: {grafo.con_y(gente) or 'ninguno'}. " \
               f"{lector} Nadie más lo sabe."

    def _mentiras(self, gente):
        """Lo que alguien cuenta de un secreto y no es la verdad, en frases: la ficha lo dice, pero el modelo no lo ve."""
        xs = [a for a in self.aristas if a["tipo"] in ("miente sobre", "cuenta otra versión de")]
        suyas = [a for a in xs if not gente or a["de"] in gente or
                 {"personaje:" + p for p in a["oyentes"].split(", ")} & set(gente)]
        if not suyas:
            return ""
        self.miradas |= {a["escena"] for a in suyas if a.get("escena") in self.escenas}
        frases = []
        for a in suyas:
            quien, dice = self.nombre(a["de"]), a["dice"]
            a_quien = grafo.con_y(a["oyentes"].split(", "))
            verbo = "miente" if a["tipo"] == "miente sobre" else "le cuenta, sin saber la verdad,"
            le = f"{quien} {verbo} {'al lector' if a_quien == 'el lector' else 'a ' + a_quien}: dice que «{dice}»"
            donde = "En " + self._decir_escenas([a["escena"]]) + ", " if a.get("escena") in self.escenas else ""
            frases.append(f"- {donde}{le}. La verdad: {self.nombre(a['a'])}."
                          + "".join(" " + self._cuando_lo_sabe(p, a) for p in a["oyentes"].split(", ")))
        return "Quién cuenta sobre un secreto algo que no es verdad, y a quién:\n" + "\n".join(frases)

    def _cuando_lo_sabe(self, quien, mentira):
        """«Clara se entera de la verdad en la escena 11.»"""
        lector = quien == "el lector"
        ident, nombre = ("lector", "El lector") if lector else ("personaje:" + quien, quien)
        suyas = [a for a in self.aristas if (a["de"], a["a"]) == (ident, mentira["a"])]
        sabe = [a["escena"] for a in suyas if a["tipo"] in ("descubre", "se entera") and a.get("escena") in self.escenas]
        antes = sabe and mentira.get("escena") in self.escenas and \
            min(map(self.lectura.index, sabe)) < self.lectura.index(mentira["escena"])
        if any(a["tipo"] == "oye mentir sobre" and a.get("linea") == mentira.get("linea") for a in suyas) or lector and antes:
            return f"{nombre} ya sabía la verdad."
        if not sabe:
            return f"No consta que {nombre[0].lower() + nombre[1:] if lector else nombre} se entere de la verdad."
        return f"{nombre} se entera de la verdad en {self._decir_escenas([min(sabe, key=self.lectura.index)])}."

    def _donde_se_cuenta(self, trata, gente):
        """Dónde mirar un porqué: la escena donde pasa aquello de lo que trata la pregunta y la anterior en que sale
        alguno de los personajes que nombra, que es donde suele contarse el motivo."""
        for i in trata:
            pasa = [a["escena"] for a in self.aristas if i in (a["de"], a["a"]) and a.get("escena") in self.escenas
                    and (a["tipo"] in ("ocurre", "cierra") or a["tipo"] == "descubre" and (a["de"] in gente or not gente))]
            if pasa:
                e = min(pasa, key=self.lectura.index)
                antes = [x for x in self.lectura[:self.lectura.index(e)] if any(
                    a["tipo"] == "está" and a["a"] in gente and a.get("escena") == x for a in self.aristas)]
                return antes[-1:] + [e]
        return []

    def _de_que_trata(self, pregunta, familia=(), tope=3):
        """Los secretos, hilos, sucesos y objetos de los que habla la pregunta: los que nombra («la venta», «la llave») y,
        de los que son una frase, el que más palabras comparte con ella (dos o más, y no solo nombres de personajes)."""
        def raices(texto):
            return {p[:5] for p in re.findall(r"\w{4,}", grafo._llano(texto))} - VACIAS
        dichas = set(re.findall(r"\w+", grafo._llano(pregunta)))
        suyas = raices(" ".join([pregunta, *(self.nodos[i]["clave"] for i in familia)]))
        gente = set().union(*(raices(n["clave"]) for n in self.nodos.values() if n["tipo"] == "personaje"), set())
        puntos = {}
        for i, n in self.nodos.items():
            if n["tipo"] in (*FRASES, "objeto"):
                comunes = suyas & raices(n["nombre"]) if n["tipo"] in FRASES else set()
                puntos[i] = (3 if grafo._llano(n["clave"]) in dichas and n["tipo"] in ("secreto", "objeto") else 0) + \
                    (len(comunes) if len(comunes) > 1 and comunes - gente else 0)
        orden = {t: k for k, t in enumerate(ORDEN)}
        mejores = sorted((i for i in puntos if puntos[i]), key=lambda i: (-puntos[i], orden[self.nodos[i]["tipo"]]))
        return mejores[:tope]

    def _sin_mirar(self, texto):
        """Las escenas de las que habla la respuesta sin haberlas mirado: ahí es donde el modelo adorna."""
        return [e for e in self.citadas(texto) if e in self.escenas and e not in self.miradas][:TOPE_REPASO]

    def _resumen(self, e):
        """Lo que pasa en una escena y su texto."""
        with self.taller.turno:
            d = self._vista("escena", e)
            vista = grafo.a_ia({**d, "enlaces": [], "bloques": [b for b in d["bloques"]
                                                                 if b["h"] in ("La escena", "Qué pasa", "Avisos")]})
            try:
                return vista + "\nTexto:\n" + _corto(self._leer(e), 1800)
            except g.ErrorGhost:  # aún no está escrita
                return vista

    def _charlar(self, con_consultas=True):
        if not self.sigue():
            raise Parada
        self._aligerar()
        m = extraer.charlar(self.mensajes, self.modelo, TOPE_PENSANDO if self.pensar else TOPE_RESPUESTA,
                            herramientas=self.herramientas if con_consultas else None,
                            pensar=self.pensar).get("message") or {}
        if not self.sigue():
            raise Parada
        limpio = {"role": "assistant", "content": m.get("content") or ""}
        if m.get("tool_calls") and con_consultas:
            limpio["tool_calls"] = m["tool_calls"]
        self.mensajes.append(limpio)
        return limpio

    def _ronda(self):
        for _ in range(PASOS):
            m = self._charlar()
            if not m.get("tool_calls"):
                if m["content"].strip():
                    return m["content"].strip()
                break
            for c in m["tool_calls"]:
                f = c.get("function") or {}
                nombre, args = f.get("name") or "", f.get("arguments") or {}
                self._anotar(self._contar(nombre, args))
                self.mensajes.append({"role": "tool", "tool_name": nombre, "content": self.consultar(nombre, args)})
        self.mensajes.append({"role": "user", "content": YA})
        return self._charlar(False)["content"].strip()

    def _decir_escenas(self, claves):
        """«las escenas 7 y 8»; en una saga, «la escena 3 del libro 2»."""
        fuera = [k for k in claves if k not in self.escenas and f"trasfondo:{k}" in self.nodos]
        if fuera:
            dentro = [k for k in claves if k not in fuera]
            return grafo.con_y([*([self._decir_escenas(dentro)] if dentro else []),
                                *(f"«{self.nodos[f'trasfondo:{k}']['nombre']}»" for k in fuera)])
        if self.es_saga:
            nombres = ["la escena {1} del libro {0}".format(*saga.de_escena(k)) for k in claves]
        else:
            nombres = list(claves) if len(claves) > 1 else [f"la escena {claves[0]}"]
        texto = grafo.con_y(nombres)
        return texto if self.es_saga or len(claves) == 1 else f"las escenas {texto}"

    def _contar(self, nombre, args):
        """Lo que consulta el modelo, dicho para el escritor."""
        que = next((str(v).strip().strip("[]") for v in args.values() if v), "") if isinstance(args, dict) else ""
        ident = f"escena:{self._escena(que)}" if nombre in ("leer", "estado") else self._ident(que)
        tipo, _, clave = ident.partition(":")
        if clave in self.escenas:
            cosa = self._decir_escenas([clave])
        elif tipo == "capa" and clave in grafo.CAPAS:
            cosa = f"la capa «{grafo.CAPAS[clave]}»"
        elif ident in self.nodos and tipo != "historia":
            cosa = ("" if tipo in FRASES or nombre == "impacto" else "la ficha de ") + self._llamar(ident)
        else:
            cosa = f"«{que}»" if que and que != "historia" else "la historia entera"
        return {"ver": f"Mira {cosa}", "leer": f"Lee {cosa}", "buscar": f"Busca «{que}»",
                "impacto": f"Mira qué depende de {cosa}", "avisos": "Mira los avisos",
                "estado": f"Mira cómo está todo al empezar {cosa}",
                "cambios": "Mira qué ha cambiado desde la última versión"}.get(nombre, nombre)[:120]

    def _anotar(self, consulta):
        self.consultas.append(consulta)
        self.avisa(consulta)

    def _aligerar(self):
        """Si la conversación ya no cabe, suelta las consultas más viejas; las dos últimas se quedan siempre."""
        total = sum(len(m["content"]) for m in self.mensajes)
        for m in [m for m in self.mensajes if m["role"] == "tool"][:-2]:
            if total <= TOPE_CHARLA:
                return
            if m["content"] != QUITADA:
                total -= len(m["content"]) - len(QUITADA)
                m["content"] = QUITADA

    # -- la respuesta

    def existe(self, ident):
        """¿Lleva a algún sitio este identificador?"""
        tipo, _, clave = ident.partition(":")
        if tipo in ("impacto", "historial"):
            return clave in self.nodos
        if tipo == "relacion":
            return all(x in self.nodos for x in clave.split("|"))
        return ident in self.nodos

    def _de_escenas(self, m):
        """Las escenas de una mención («escenas 7, 8 y 20», «escena 3 del libro 2»): [(número, clave o None)]. None: en
        una saga, no dice de qué libro."""
        numeros = re.findall(r"\d+\w*", m[1])
        if not self.es_saga:  # «la escena 3 de «Otro libro»» no es de esta historia
            otra = m[2] or m[3] and m[3] != self.nodos["historia"]["nombre"]
            return [(x, None if otra else x) for x in numeros]
        titulos = {self._titulo(n["id"]): k for k, n in self.libros.items()}
        libro = int(m[2]) if m[2] else titulos.get(m[3])
        if libro is None and not m[3]:  # «en el libro 1, en las escenas 7 y 8»: el último libro que ha nombrado
            antes = re.findall(r"\blibro\s+(\d+)|«([^»\n]+)»", m.string[:m.start()], re.I)
            libro = next((int(a) if a else titulos[b] for a, b in reversed(antes) if a or b in titulos), None)
        return [(x, f"L{libro}-{x}" if libro else None) for x in numeros]

    def citadas(self, texto):
        """Las escenas que nombra la respuesta, en orden."""
        salida = [i.partition(":")[2] for i in CITA.findall(texto) if i.startswith("escena:")]
        for m in ESCENAS.finditer(texto):
            salida += [k for _, k in self._de_escenas(m) if k]
        salida += [f"L{a}-{b}" for a, b in re.findall(r"(?<!:)\bL(\d+)-(\d+\w*)", texto)]
        return list(dict.fromkeys(salida))

    def inventadas(self, texto):
        """Lo que nombra la respuesta y no existe: identificadores y números de escena."""
        malas = [i for i in CITA.findall(texto) if not self.existe(i)]
        malas += [f"escena {e}" for e in self.citadas(texto) if e not in self.escenas and f"escena:{e}" not in malas]
        return list(dict.fromkeys(malas))

    def trozos(self, texto):
        """La respuesta por párrafos y, dentro, enlaces al grafo: los identificadores que haya puesto el modelo y, aunque
        no los ponga, las escenas, los personajes y los lugares que nombra."""
        salida = []
        for linea in re.sub(r"\*\*|__|`|^#+ +", "", texto, flags=re.M).splitlines():
            if not linea.strip():
                continue
            fila, desde = [], 0
            for m in CITA.finditer(linea):
                previo, desde_antes = linea[desde:m.start()], desde
                desde = m.end()
                if not self.existe(m[1]):
                    fila.append(linea[desde_antes:m.end()])
                elif dicho := self._dicho(previo.rstrip(" "), m[1]):
                    fila += [previo.rstrip(" ")[:-len(dicho)], {"t": dicho, "ir": m[1]}]
                else:
                    fila += [previo, {"t": self._llamar(m[1]), "ir": m[1]}]
            fila.append(linea[desde:])
            ya = {x["ir"] for x in fila if isinstance(x, dict)}
            salida.append([y for x in fila for y in ([x] if isinstance(x, dict) else self._enlazar(x, ya)) if y])
        return salida

    def _enlazar(self, texto, ya):
        """Las escenas («escenas 7, 8 y 20»), y la primera vez de cada personaje y lugar, hechos enlaces."""
        huecos = []
        for m in ESCENAS.finditer(texto):
            lista = self._de_escenas(m)
            if len(lista) == 1:
                if f"escena:{lista[0][1]}" in self.nodos:
                    huecos.append((m.start(), m.end(), f"escena:{lista[0][1]}"))
                continue
            for x, (_, clave) in zip(re.finditer(r"\d+\w*", m[1]), lista):
                if f"escena:{clave}" in self.nodos:
                    huecos.append((m.start(1) + x.start(), m.start(1) + x.end(), f"escena:{clave}"))
        for m in re.finditer(r"(?:\bescena\s+)?\bL(\d+)-(\d+\w*)", texto):  # el código de una saga, dicho para leerlo
            if f"escena:L{m[1]}-{m[2]}" in self.nodos:
                huecos.append((m.start(), m.end(), f"escena:L{m[1]}-{m[2]}", f"escena {m[2]} del libro {m[1]}"))
        for i, n in self.nodos.items():
            if n["tipo"] in ("personaje", "lugar") and i not in ya:
                nombres = sorted((n["clave"], *n.get("tambien", ())), key=len, reverse=True)
                m = re.search(rf"(?<!\w)(?:{'|'.join(map(re.escape, nombres))})(?!\w)", texto)
                if m and not any(a < m.end() and m.start() < b for a, b, *_ in huecos):
                    huecos.append((m.start(), m.end(), i))
                    ya.add(i)
        salida, desde = [], 0
        for a, b, i, *dicho in sorted(huecos):
            if a >= desde:
                salida += [texto[desde:a], {"t": dicho[0] if dicho else texto[a:b], "ir": i}]
                desde = b
        return [*salida, texto[desde:]]

    def _llamar(self, ident):
        base = ident.partition(":")[2] if ident.startswith(("impacto:", "historial:")) else ident
        if base not in self.nodos:
            return ident
        nombre, tipo = self.nombre(base), self.nodos[base]["tipo"]
        return f"escena {nombre}" if tipo == "escena" else f"«{nombre}»" if tipo in FRASES else nombre

    def _dicho(self, previo, ident):
        """Las palabras de delante que ya nombran a eso mismo («la escena 8», «Clara», «8. Abril»): van en el enlace."""
        n = self.nodos.get(ident)
        if not n:
            return ""
        nombre = self.nombre(ident)
        posibles = [nombre, n["clave"], *n.get("tambien", ())]
        if n["tipo"] == "escena":
            for m in ESCENAS.finditer(previo):  # «la escena 8 de «Las horas»»
                if m.end() == len(previo) and [k for _, k in self._de_escenas(m)] == [n["clave"]]:
                    return m[0]
            numero, titulo = nombre.partition(".")[0], self._titulo(ident)
            posibles = [f"escena {nombre}", nombre, f"escena {numero}, «{titulo}»", f"escena {numero}", f"«{titulo}»",
                        titulo, n["clave"], numero]
        for p in sorted(set(posibles), key=len, reverse=True):
            if re.search(rf"(?<!\w){re.escape(p)}$", previo, re.I):
                return previo[len(previo) - len(p):]
        return ""


def main(argv=None):
    ap = argparse.ArgumentParser(prog="asistente", description="Preguntas sobre una historia, con el modelo local.")
    ap.add_argument("historia", help="un archivo .ghost o .saga")
    ap.add_argument("pregunta")
    ap.add_argument("--consultas", action="store_true", help="enseña qué mira el modelo")
    ap.add_argument("--pensar", action="store_true", help="que lo piense más: acierta más y tarda más")
    a = ap.parse_args(argv)
    import interfaz  # aquí y no arriba: la app, que es quien usa este módulo, es la propia interfaz.py
    ruta = Path(a.historia)
    try:
        if not ruta.is_file():
            raise g.ErrorGhost(f"no existe {ruta}")
        extraer.comprobar_ia(extraer.MODELO)
        avisa = (lambda t: print("  ·", t, file=sys.stderr)) if a.consultas else None
        r = Asistente(interfaz.Taller(ruta.parent), ruta.name, avisa=avisa, pensar=a.pensar).preguntar(a.pregunta)
    except (g.ErrorGhost, grafo.ErrorGrafo) as e:
        print(e, file=sys.stderr)
        return 2
    print(r["texto"])
    if r["dudas"]:
        print(f"\nOjo: nombra cosas que no están en la historia ({', '.join(r['dudas'])}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
