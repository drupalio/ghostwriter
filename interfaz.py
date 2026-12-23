#!/usr/bin/env python3
"""Interfaz de Ghostwriter en el navegador. Solo responde a este equipo.

    python interfaz.py [carpeta] [--puerto 8420]
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys
import textwrap
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import anotaciones
import cambios
import exportar
import extraer
import flujo
import ghostwriter as g
import grafo
import saga
import senales
import versiones

AQUI = Path(__file__).resolve().parent
MARCA = extraer.MARCA
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
IMAGENES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
OMITIR = {".venv", "node_modules", ".git", ".ghostwriter"}


def _es_proyecto_ghost(manifiesto):
    """¿Es la carpeta de un proyecto de GHOST Novel Engine? Su manifest.json dice «"format": "GHOST"»."""
    try:
        return json.loads(manifiesto.read_text(encoding="utf-8")).get("format") == "GHOST"
    except (OSError, ValueError, AttributeError):
        return False
MAXIMO = 200  # cambios que se pueden deshacer por historia


AFECTO, CONFIANZA = grafo.AFECTO, grafo.CONFIANZA
NOMBRES = {"limite": "límite"}


def frase_vinculo(a):
    v = dict(zip(a[2::2], a[3::2]))
    partes = [AFECTO[int(v['afecto'])]] if "afecto" in v else []
    partes += [f"confianza {CONFIANZA[int(v['confianza'])]}"] if "confianza" in v else []
    return f"{a[0]} hacia {a[1]}: {', '.join(partes)}" + (f", porque {v['porque']}" if "porque" in v else "")


def motivo(a):
    return f", porque {a[-1]}" if len(a) > 2 and a[-2] == "porque" else ""


def quien_y_motivo(a):
    m = motivo(a)
    return (f" a {a[1]}" if len(a) - (2 if m else 0) > 1 else "") + m


def regla_en_frase(a):
    i = next(i for i, x in enumerate(a) if x in g.EFECTOS)
    dice = {"causa": "pasa", "puede": "puede pasar", "impide": "no puede pasar"}[a[i]]
    return f"Si {' y '.join(f'«{x}»' for x in a[:i:2])}, {dice} «{a[i + 1]}»" + (f": {a[i + 2]}" if len(a) > i + 2 else "")


HECHO_LEY = {"usa": "{0} usa {1}", "coge": "{0} coge {1}", "da": "{0} da {1} a {2}", "deja": "{0} deja {1}",
             "destruye": "se destruye {0}", "muestra": "se ve {0}", "descubre": "{0} descubre «{1}»",
             "revela": "{0} cuenta «{1}»", "sufre": "{0} sufre una herida o un mal", "sana": "{0} se recupera",
             "presenta": "aparece {0} por primera vez", "muere": "{0} muere", "presente": "{0} está en la escena",
             "en": "{0} está en {1}", "tiene": "{0} lleva {1}", "sabe": "{0} sabe «{1}»", "vivo": "{0} está vivo",
             "muerto": "{0} está muerto"}
COMPARA_LEY = {"=": "es", "≠": "no es", "<": "es menor que", ">": "es mayor que", "≤": "es como mucho", "≥": "es al menos"}


def ley_en_frase(h, ley):
    """«Para cualquier personaje p: si p usa filtro, entonces “olvida lo que pasó” (p), antes de 1d.»"""
    def hecho(lit, no="no es cierto que "):
        negada, (pred, args, op, valor) = lit
        if op:
            v = str(valor).removesuffix(".0")
            texto = f"{'la edad' if pred == 'edad' else pred} de {args[0]} {COMPARA_LEY[op]} {v}"
        elif pred in HECHO_LEY:
            texto = HECHO_LEY[pred].format(*[h.secretos.get(a, a) if pred in ("sabe", "descubre", "revela") and k
                                             else a for k, a in enumerate(args)])
        else:
            texto = f"«{h.posibles.get(pred, pred)}»" + (f" ({args[0]})" if args else "")
        return (no if negada else "") + texto
    clases = {}
    for v, clase in ley.variables.items():
        clases.setdefault(clase, []).append(v)
    para = "; ".join(f"cualquier {c} {', '.join(vs)}" for c, vs in clases.items())
    plazo = f", {ley.modo} de {g.formato_duracion(ley.plazo)}".replace("durante de", "durante") if ley.modo else ""
    return ((f"Para {para}: " if para else "") + f"si {' y '.join(hecho(l) for l in ley.condicion)}, entonces "
            + hecho(ley.conclusion, "no puede ser que ") + plazo + ".")


def frase(piezas):
    """Una línea .ghost contada en español corriente."""
    v, a = piezas[0], piezas[1:]
    unir = lambda x: " y ".join(filter(None, [", ".join(x[:-1]), x[-1]])) if x else ""
    try:
        return {
            "cuando": lambda: "Fecha: " + " ".join(a) + (" (sin decir el año)" if re.fullmatch(r"\d\d-\d\d", a[0]) else ""),
            "dia": lambda: f"Cae en {a[0]}",
            "dato": lambda: f"{a[1][:1].upper() + a[1][1:]} de {a[0]}: {a[2]}",
            "cambia": lambda: f"Cambia {a[1]} de {a[0]}: ahora, {a[2]}" + (f", porque {a[4]}" if len(a) > 4 else ""),
            "dura": lambda: f"Dura {a[0]}",
            "en": lambda: f"Ocurre en {a[0]}",
            "presentes": lambda: ("Está " if len(a) == 1 else "Están ") + unir(a),
            "tras": lambda: "Va después de la escena " + " ".join(a),
            "durante": lambda: f"Pasa mientras dura la escena {a[0]}",
            "edad": lambda: f"{a[0]} tiene {a[1]} años",
            "descubre": lambda: f"{a[0]} descubre «{a[1]}»",
            "menciona": lambda: f"{a[0]} ya sabe «{a[1]}» y lo menciona",
            "soliloquio": lambda: f"{a[0]} habla para sí" + (f" y revela «{a[1]}»: lo sabe el lector, nadie más" if len(a) > 1 else ""),
            "aparte": lambda: f"{a[0]} dice un aparte" + (f" y revela «{a[1]}»: lo sabe el lector, no quien está delante" if len(a) > 1 else ""),
            "revela": lambda: f"{a[0]} cuenta «{a[1]}» a {unir(a[3:])}",
            "version": lambda: f"{a[0]} cuenta {'a ' + unir(a[4:]) if len(a) > 4 else 'al lector'} otra versión de "
                               f"«{a[1]}», que no es la verdad: «{a[2]}»",
            "mismo": lambda: f"Se descubre que {g.con_y(a[:2])} son la misma persona",
            "intencional": lambda: f"Choque de {a[0]} intencional: {a[1]}",
            "pendiente": lambda: f"Pendiente: {a[0]}",
            "personaje": lambda: f"Personaje: {a[0]}" + (f", nace {a[2]}" if len(a) > 2 else ""),
            "lugar": lambda: f"Lugar: {a[0]}" + (f", en {a[2]}" if len(a) > 2 else ""),
            "viaje": lambda: f"De {a[0]} a {a[1]}: {a[2]} como mínimo",
            "secreto": lambda: f"Secreto «{a[0]}»: {a[1]}" + (f" (el lector no lo sabrá: {a[3]})" if len(a) > 3 else ""),
            "psique": lambda: f"{NOMBRES.get(a[1], a[1]).capitalize()} de {a[0]}: {a[2]}",
            "emocion": lambda: f"{a[0]} siente {a[1]} ({a[2]} de 5)",
            "supera": lambda: f"{a[0]} supera su {NOMBRES.get(a[1], a[1])}: {a[2]}" + (f", porque {a[4]}" if len(a) > 4 else ""),
            "contradice": lambda: f"{a[0]} actúa contra su {NOMBRES.get(a[1], a[1])}: {a[2]}"
                                  + (f", porque {a[4]}" if len(a) > 4 else ""),
            "vinculo": lambda: frase_vinculo(a),
            "relacion": lambda: f"{a[0]}, {a[1]} {a[2]}",
            "hilo": lambda: f"Hilo «{a[0]}»: {a[1]}" + (f" (queda abierto: {a[3]})" if len(a) > 3 else ""),
            "suceso": lambda: f"Suceso: {a[1]}",
            "regla": lambda: regla_en_frase(a),
            "ocurre": lambda: f"Ocurre «{a[0]}»" + quien_y_motivo(a),
            "evita": lambda: f"Se evita o deja de valer «{a[0]}»" + quien_y_motivo(a),
            "abre": lambda: f"Abre el hilo «{a[0]}»",
            "avanza": lambda: f"Avanza el hilo «{a[0]}»",
            "cierra": lambda: f"Cierra el hilo «{a[0]}»",
            "lector": lambda: {"sabe": "El lector se entera de «{}»", "pista": "El lector recibe una pista de «{}»",
                               "necesita": "El lector necesita saber «{}»",
                               "ignora": "El lector aún no conoce «{}», a propósito"}[a[0]].format(a[1]),
            "presenta": lambda: f"Presenta a {a[0]}",
            "objeto": lambda: f"Objeto: {a[0]}" + (f", {'lo tiene' if a[1] == 'de' else 'está en'} {a[2]}" if len(a) > 2 else ""),
            "muestra": lambda: f"Se ve «{a[0]}»" + motivo(a),
            "destruye": lambda: f"Se destruye «{a[0]}»",
            "coge": lambda: f"{a[0]} coge «{a[1]}»" + motivo(a),
            "usa": lambda: f"{a[0]} usa «{a[1]}»" + motivo(a),
            "da": lambda: f"{a[0]} da «{a[1]}» a {a[3]}" + motivo(a),
            "deja": lambda: f"{a[0]} deja «{a[1]}»" + (f" en {a[3]}" if len(a) > 3 and a[2] == "en" else "") + motivo(a),
            "muere": lambda: f"{a[0]} muere",
            "sufre": lambda: f"{a[0]} sufre: {a[1]}",
            "sana": lambda: f"{a[0]} se recupera de: {a[1]}",
            "sabe": lambda: f"{a[0]} sabe «{a[1]}» desde " + (a[3] if len(a) > 3 else "el principio"),
            "trasfondo": lambda: f"Fuera de las páginas: {a[1]}",
            "tipo": lambda: f"Tipo {a[0].rstrip(':')}: " + ", ".join(x for x in a[1:] if x not in (':=', ':', '|', '=')),
            "propiedad": lambda: f"Propiedad «{a[0].rstrip(':')}»: no cambia sin motivo",
            "estado": lambda: f"Estado «{a[0].rstrip(':')}»: cambia con la historia",
            "ley": lambda: f"Ley «{a[0].rstrip(':')}»: " + " ".join(a[1:]).lstrip(": "),
        }[v]()
    except (KeyError, IndexError):
        return " ".join(piezas)


def sin_marca(l):
    return l.rstrip()[:-len(MARCA)].rstrip() if l.rstrip().endswith(MARCA) else l


def escribir(ruta, texto):
    """De una vez: si algo falla a medias, el archivo anterior sigue entero."""
    provisional = ruta.with_name(f".{ruta.name}.tmp")
    provisional.write_text(texto, encoding="utf-8")
    provisional.replace(ruta)


def senales_id(sg, mundo, tipo, clave):
    """Un nombre corto y estable para una señal: la página lo usa para saber si sigue en pie."""
    return tipo + "-" + hashlib.sha256(json.dumps([sg, mundo, tipo, clave]).encode()).hexdigest()[:12]


def una_linea(s):
    return " ".join(str(s).split())


class Taller:
    """Los archivos de una carpeta y lo que se puede hacer con ellos."""

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta).resolve()
        self.turno = threading.RLock()  # Z3 no admite varios hilos a la vez; el mismo hilo puede volver a entrar
        self.memoria = (None, None)
        self.memoria_grafo = (None, None)  # (historia y texto, grafo de grafos)
        self.memoria_caminos = (None, {})  # (historia y texto, {escena: caminos posibles})
        self.memoria_saga = {}  # (saga, mundo) -> (lo leído, la saga unida y comprobada)
        self.emitidas = {}  # libro -> señales que han provocado sus cambios y aún no se le han contado al escritor
        self.grafos_version = {}  # (historia, versión) -> grafo: una versión guardada no cambia
        self.tarea = None
        self.pregunta = None  # la última pregunta al asistente y cómo va
        self.words = {}  # ruta del .docx -> (firma, manuscrito que sale de él)
        self.visto = time.monotonic()  # última vez que la página dio señales
        self.versiones = versiones.Versiones(self.carpeta)

    def _lista(self, final):
        """Los archivos con ese final, recorriendo la carpeta una sola vez. Se salta lo que no es de Ghostwriter:
        OMITIR, los proyectos de GHOST Novel Engine (sus escenas y documentos .md no son manuscritos) y sus
        paquetes .ghost, que son ZIP."""
        out = []
        for raiz, carpetas, nombres in os.walk(self.carpeta):
            raiz = Path(raiz)
            if raiz != self.carpeta and "manifest.json" in nombres and _es_proyecto_ghost(raiz / "manifest.json"):
                carpetas[:] = []
                continue
            carpetas[:] = [c for c in carpetas if c not in OMITIR]
            for n in nombres:
                if n.endswith(final) and not (final == ".ghost" and g.es_paquete_ghost(raiz / n)):
                    out.append(str((raiz / n).relative_to(self.carpeta)))
        return sorted(out)

    def archivos(self):
        textos = [m for m in self._lista(".md") if Path(m).name.lower() != "readme.md"]
        words = [w for w in self._lista(".docx") if not Path(w).name.startswith("~$")]  # ~$: el bloqueo de Word
        return {"historias": self._lista(".ghost"), "sagas": self._lista(saga.EXTENSION), "manuscritos": textos,
                "words": words, "tarea": self.tarea}

    def imagen(self, d):
        """Guarda una imagen en la carpeta «imagenes» de las historias y devuelve su ruta para el Markdown."""
        nombre = Path(d.get("nombre") or "imagen.png").name
        base, ext = Path(nombre).stem, Path(nombre).suffix.lower()
        if ext not in IMAGENES:
            raise g.ErrorGhost("solo imágenes PNG, JPG, GIF o WebP")
        datos = base64.b64decode(d["datos"])
        if len(datos) > 15_000_000:
            raise g.ErrorGhost("la imagen pesa más de 15 MB")
        base = re.sub(r"[^\w-]+", "-", base, flags=re.UNICODE).strip("-")[:60] or "imagen"
        carpeta = self.carpeta / "imagenes"
        carpeta.mkdir(exist_ok=True)
        destino, n = carpeta / f"{base}{ext}", 1
        while destino.exists() and destino.read_bytes() != datos:
            n += 1
            destino = carpeta / f"{base}-{n}{ext}"
        destino.write_bytes(datos)
        return {"ruta": f"imagenes/{destino.name}"}

    def leer_imagen(self, nombre):
        ruta = (self.carpeta / "imagenes" / Path(nombre).name)
        if ruta.suffix.lower() not in IMAGENES or not ruta.is_file():
            return None
        return ruta.read_bytes(), IMAGENES[ruta.suffix.lower()]

    def ruta(self, nombre, final=".ghost"):
        if final == ".ghost" and str(nombre).endswith(saga.EXTENSION):
            raise g.ErrorGhost(f"{nombre} es una saga: eso se hace en cada uno de sus libros")
        if nombre not in self._lista(final):  # solo lo que hay en la carpeta
            candidato = (self.carpeta / nombre).resolve()
            if (final == ".ghost" and self.carpeta.resolve() in candidato.parents and candidato.is_file()
                    and g.es_paquete_ghost(candidato)):
                raise g.ErrorGhost(f"{nombre} es un paquete de GHOST Novel Engine (un archivo ZIP), "
                                   "no una historia de Ghostwriter")
            raise g.ErrorGhost(f"no encuentro {nombre}")
        return self.carpeta / nombre

    def _nucleo(self, texto):
        if self.memoria[0] != texto:
            h = g.leer(texto)
            self.memoria = (texto, g.Nucleo(h))
        return self.memoria[1]

    def _md_de(self, ruta, ghost):
        """El manuscrito (con anotaciones) que nombra este .ghost, o None."""
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', ghost)
        if not m:
            return None
        md = (ruta.parent / m[1]).resolve()
        if not md.is_relative_to(self.carpeta) or not md.is_file():
            return None
        return md

    def _todo(self, ruta, ghost=None, md=None):
        """(.ghost con las anotaciones del texto al final, origen de esas líneas en el texto, texto con anotaciones)."""
        ghost = ruta.read_text(encoding="utf-8") if ghost is None else ghost
        if md is None:
            camino = self._md_de(ruta, ghost)
            md = camino.read_text(encoding="utf-8") if camino else ""
        texto, origen = anotaciones.combinar(ghost, md)
        return texto, origen, md

    def historia(self, nombre):
        if str(nombre).endswith(saga.EXTENSION):
            return self.historia_saga(nombre)
        aviso_word = self._seguir_word(nombre)
        ruta = self.ruta(nombre)
        texto, origen, md = self._todo(ruta)
        n = self._nucleo(texto)
        h = n.libro  # las escenas del libro; los trasfondos solo cuentan para el núcleo
        prosa = dict(extraer.partir(anotaciones.limpiar(md))) if md and h.manuscrito else {}
        dentro = [k for k, i in enumerate(n.orden()) if i in h.escenas]
        orden, momentos = [n.orden()[k] for k in dentro], [n.momentos[k] for k in dentro] + n.momentos[-1:]
        def legible(p):  # en las reglas, el texto del suceso en vez de su nombre corto
            hasta = {"ocurre": 2, "evita": 2, "regla": len(p)}.get(p[0], 0)
            return [h.posibles.get(x, x) if 0 < j < hasta else x for j, x in enumerate(p)]

        hechos, escena = [], None
        for i, l in enumerate(texto.splitlines(), 1):
            piezas = g.trocear(l)
            if not piezas or piezas[0][0] in ("historia", "manuscrito", "capitulo"):
                continue
            if piezas[0][0] in ("escena", "sigue"):
                escena = piezas[1][0]
                continue
            cita = None
            if ("|", False) in piezas:
                corte = piezas.index(("|", False))
                cita, piezas = piezas[-1][0], piezas[:corte]
            duda = l.rstrip().endswith(MARCA)
            hechos.append({"linea": i, "escena": escena, "cita": cita, "duda": duda, "original": l,
                           "crudo": (l.rstrip()[:-len(MARCA)] if duda else l).strip(),
                           "frase": frase(legible([p[0] for p in piezas])), "verbo": piezas[0][0],
                           "args": [p[0] for p in piezas[1:] if p != (MARCA, False)],
                           "texto": origen.get(i)})  # [línea, desde, hasta] si está anotado en el texto
        por_linea = {x["linea"]: x["frase"] for x in hechos}
        fuera = {i: f"«{e.titulo}»" for i, e in n.h.trasfondos.items()}

        def aviso(clase, tipo, motivo, lineas, pista="", escena=None):
            fs = [{"linea": f.linea, "escena": f.escena, "cita": f.cita,
                   "frase": por_linea.get(f.linea, f.texto)} for f in lineas]
            return {"clase": clase, "tipo": tipo, "motivo": saga.con_trasfondos(motivo, fuera), "hechos": fs, "pista": pista,
                    "escena": escena or next((f.escena for f in reversed(lineas) if f.escena), None)}

        avisos = [aviso("choque", c.regla.tipo, c.regla.motivo, c.hechos, c.regla.pista,
                        c.regla.escenas[0] if c.regla.escenas else None) for c in n.conflictos]
        resueltos = self._resueltos(nombre, texto, n)
        avisos += [aviso("hueco", "sin explicar", t, [f]) for t, f in n.sin_explicar if t not in resueltos]
        avisos += [aviso("cita", "cita", "Esta cita no está en el manuscrito", [f])
                   for f in g.citas_perdidas(h, ruta.parent) if f.linea not in origen] if prosa else []
        avisos += [aviso("cita", "sin resolver", "No se pudo decidir: " + r.motivo, r.hechos)
                   for r in n.sin_resolver]
        avisos += [aviso("abierto", "abierto", t, [f]) for t, f in n.abiertos if t not in resueltos]
        avisos += [aviso("pendiente", "pendiente", t, [f]) for t, f in h.pendientes]
        avisos += [aviso("abierto", "plan", f"La escena {e} tiene que contar: {t}", [f], "", e) for e, t, f in n.por_escribir]
        avisos += [aviso("intencional", c.regla.tipo, f"{c.regla.motivo}. Motivo: {m}", c.hechos, "", e)
                   for c, e, m in n.intencionales]
        avisos += self._avisos_de_sagas(nombre, por_linea)
        de_otros = self.senales(nombre)
        sitio = lambda f: {"escena": f.escena, "linea": f.linea}
        return {
            "archivo": nombre, "titulo": h.titulo if h.titulo != "Sin título" else Path(nombre).stem,
            "deshacer": bool(self._previos(nombre)), "hechos": hechos, "avisos": avisos, "senales": de_otros,
            "versiones": self._resumen_versiones(nombre),
            "sagas": [{"archivo": sg, "libro": k, "titulo": t, "resuelve": sum(x == t for x in resueltos.values())}
                      for sg, k, _, t in self._sagas_de(nombre)],
            "personajes": list(h.personajes), "secretos": h.secretos, "lugares": list(h.lugares),
            "relaciones": [{"a": a, "tipo": t, "b": b, "escena": f.escena, "linea": f.linea}
                           for a, t, b, f in h.relaciones],
            "orden": orden, "hilos": h.hilos, "objetos": list(h.objetos),
            "posibles": h.posibles, "momentos": momentos,
            "futuros": self._futuros(nombre, orden, prosa),
            "reglas": [{"causas": c, "efecto": e, "suceso": s, "porque": m, "linea": f.linea} for c, e, s, m, f in h.reglas],
            "leyes": [{"nombre": l.nombre, "frase": ley_en_frase(h, l), "porque": l.explicacion, "linea": l.hecho.linea}
                      for l in h.leyes],
            "tipos": h.tipos, "propiedades": {k: {"de": d, "tipo": t, "cambia": c} for k, (d, t, c, _) in h.propiedades.items()},
            "abiertos": [list(k) for k in h.abiertos],
            "psique": [{"quien": p, "tipo": t, "texto": x, **sitio(f)} for p, t, x, f in h.psique],
            "giros": [{"verbo": v, "quien": p, "tipo": t, "texto": x, "porque": m, **sitio(f)}
                      for v, p, t, x, m, f in h.giros],
            "emociones": [{"quien": p, "emocion": x, "intensidad": i, **sitio(f)} for p, x, i, f in h.emociones],
            "vinculos": [{"a": a, "b": b, **v, "porque": m, **sitio(f)} for a, b, v, m, f in h.vinculos],
            "cuentan": [v for v in n.versiones if v["escena"] in h.escenas],  # quién dice otra cosa de un secreto
            "mismos": [{"a": a, "b": b, **sitio(f)} for a, b, f in h.identidades],
            "escalas": {"afecto": AFECTO, "confianza": CONFIANZA},
            "manuscrito": bool(self._manuscrito(ruta, h)[0]),
            "origen": h.origen, "word": aviso_word,
            "escenas": [{"id": e.id, "titulo": e.titulo, "prosa": prosa.get(e.id), "capitulo": e.capitulo,
                         "lugar": e.lugar[0] if e.lugar else None, "presentes": e.presentes,
                         "lector": n.lector[e.id], "situacion": n.situacion[e.id],
                         "cuando": " ".join([x[-1].texto.partition(" ")[2] for x in (e.dia, e.cuando, e.sin_anio) if x]) or None,
                         "momento": self._momento(n, e),
                         "numero": i} for i, e in enumerate(h.escenas.values())]}

    @staticmethod
    def _momento(n, e):
        """Cuándo empieza la escena, en minutos (día ordinal × 1440), para dibujarla en el calendario.
        «exacta» si se sabe la hora; si solo se sabe el día, «dia»; si el núcleo lo deduce, «deducida»; si no, None."""
        a, b = n.ventanas[e.id]
        if b - a < g.DIA:
            return {"minuto": a, "precision": "exacta" if a == b else "dia"}
        if e.sin_anio:  # el año lo pone el orden: el posible más cercano al de las escenas con fecha de al lado
            import calendar as cal
            from datetime import date
            mes, dia, m1, m2, _ = e.sin_anio
            ids = list(n.h.escenas)
            i = ids.index(e.id)
            vecinas = sorted((abs(j - i), n.h.escenas[x].cuando[0]) for j, x in enumerate(ids) if n.h.escenas[x].cuando)
            ref = date.fromordinal(vecinas[0][1] // g.DIA).year if vecinas else None
            anios = sorted(n.anios, key=lambda y: abs(y - ref)) if ref else list(n.anios)
            for y in anios[:200]:
                if (mes, dia) == (2, 29) and not cal.isleap(y):
                    continue
                d = date(y, mes, dia).toordinal() * g.DIA
                if n.posible(g.z3.And(n.inicio[e.id] >= d + m1, n.inicio[e.id] <= d + m2)):
                    return {"minuto": d + m1, "precision": "deducida"}
        return None

    # -- sagas: varias historias como libros de una obra

    def _saga(self, nombre, mundo=None):
        """La saga unida (un mundo), su núcleo, sus avisos y su grafo. Se rehace solo si cambia algún libro."""
        ruta = self.ruta(nombre, saga.EXTENSION)
        crudo = ruta.read_text(encoding="utf-8")
        s = saga.leer(crudo)
        mundo = mundo or s.mundos()[0]
        if mundo not in s.mundos():
            raise g.ErrorGhost(f"la saga no tiene el mundo «{mundo}»")
        rutas, textos, prosas = {}, {}, {}
        hay = self._lista(".ghost")
        for b in s.libros:
            rel = saga.ruta_libro(nombre, b.ruta)
            if rel not in hay:
                raise g.ErrorGhost(f"la saga nombra el libro {b.ruta}, y no está en la carpeta")
            rutas[b.numero] = rel
            if b.mundo == mundo:
                textos[b.ruta], _, md = self._todo(self.carpeta / rel)
                prosas[b.numero] = md
        leido = (crudo, tuple(sorted(textos.items())))
        viejo = self.memoria_saga.get((nombre, mundo))
        if viejo and viejo[0] == leido:
            return viejo[1]
        u = saga.unir(s, textos, mundo)
        n = g.Nucleo(saga.leer_unida(u))
        historias = {b.numero: g.leer(textos[b.ruta]) for b in u.libros}
        suyos = {numero: g.Nucleo(h) for numero, h in historias.items()}
        solos = {numero: saga.lo_que_ve(x) for numero, x in suyos.items()}
        propias = {numero: [saga.con_trasfondos(c.regla.motivo, {i: f"«{e.titulo}»" for i, e in x.h.trasfondos.items()})
                            for c in x.conflictos] for numero, x in suyos.items()}
        prosa, limpias = {}, {numero: anotaciones.limpiar(md) for numero, md in prosas.items() if md}
        for numero, md in limpias.items():
            prosa.update({saga.id_escena(numero, e): t for e, t in extraer.partir(md)})
        x = {"saga": s, "unida": u, "nucleo": n, "textos": textos, "avisos": saga.comprobar(u, n, solos), "rutas": rutas,
             "propias": propias,  # las contradicciones de cada libro por su cuenta
             "dudas": saga.tocayos(u, n, historias, limpias), "mundo": mundo, "grafo": grafo.Grafo(n, prosa, nombre, u, rutas)}
        if len(self.memoria_saga) > 8:
            self.memoria_saga.clear()
        self.memoria_saga[(nombre, mundo)] = (leido, x)
        return x

    @staticmethod
    def _clase_saga(a):
        return {"choque": "choque", "hueco": "hueco", "abierto": "abierto"}.get(a.clase, "choque")

    def historia_saga(self, nombre):
        """Una saga se abre para ordenar sus libros y mirarla (en el grafo); escribir se hace en cada libro. Si no se
        puede comprobar (falta un libro, o uno tiene un error), se abre igual y lo dice: desde ahí se arregla."""
        s = saga.leer(self.ruta(nombre, saga.EXTENSION).read_text(encoding="utf-8"))
        historias, fallos, rutas = {}, {}, {b.numero: saga.ruta_libro(nombre, b.ruta) for b in s.libros}
        hay = self._lista(".ghost")
        for n, r in rutas.items():
            if r not in hay:
                fallos[n] = "No está en la carpeta"
                continue
            try:
                historias[n] = g.leer(self._todo(self.carpeta / r)[0])
            except g.ErrorGhost as e:
                fallos[n] = f"Tiene un error: {e}"
        titulos = {n: Path(r).stem if n not in historias or historias[n].titulo == "Sin título" else historias[n].titulo
                   for n, r in rutas.items()}
        avisos, error, mundos, desde = [], None, [], {}
        try:
            pulsos = [self._pulso(nombre, m) for m in s.mundos()]  # cada mundo se comprueba por su lado
            mundos = [x for x, _ in pulsos]
            for _, estado in pulsos:
                desde.update(estado["choques"])
        except g.ErrorGhost as e:
            error = str(e)
        propias = {k: v for y in mundos for k, v in y["propias"].items()}
        for y, a in [(y, a) for y in mundos for a in y["avisos"]]:
            avisos.append({"clase": self._clase_saga(a), "tipo": {"estado": "estado al empezar", "distinto":
                                                                  "declaración"}.get(a.clase, a.tipo),
                           "motivo": saga.legible(a.motivo, titulos, None, y["nucleo"].h.trasfondos), "escena": a.escena,
                           "pista": saga.SEPARALOS if saga.quiza_tocayos(a) else "",
                           "por": [n for n, r in rutas.items() if r in
                                   desde.get(senales.clave_choque(a, y["rutas"], y["unida"].titulos), {}).get("por", ())],
                           "hechos": [{"linea": li, "escena": esc, "cita": None, "libro": lb,
                                       "archivo": rutas[lb], "frase": f"libro {lb}"} for lb, li, esc in a.sitios]})
        x = mundos[0]["nucleo"] if mundos else None
        escenas = [{"id": e, "titulo": x.libro.escenas[e].titulo} for e in x.libro.escenas] if x else []
        return {"archivo": nombre, "titulo": s.titulo, "deshacer": bool(self._previos(nombre)), "hechos": [],
                "avisos": avisos, "versiones": {"borrador": None, "aviso": None}, "escenas": escenas, "origen": None,
                "word": None, "personajes": list(x.h.personajes) if x else [],
                "saga": {"mundo": s.mundos()[0], "mundos": s.mundos(), "error": error,
                         "dudas": [{"nombre": p, "numero": n, "motivo": saga.legible(m, titulos), "escena": e and
                                    saga.de_escena(e)[1], "archivo": rutas[n]} for y in mundos for p, n, m, e in y["dudas"]],
                         "quien": {m: saga.quien_es_quien(s, historias, m) for m in s.mundos()},
                         "libros": [{"numero": b.numero, "archivo": rutas[b.numero], "mundo": b.mundo,
                                     "titulo": titulos[b.numero], "falta": rutas[b.numero] not in hay,
                                     "fallo": fallos.get(b.numero), "contradicciones": propias.get(b.numero, []),
                                     "senales": sum(x["saga"] == nombre for x in self.senales(rutas[b.numero], False)["recibidas"])
                                     if mundos and rutas[b.numero] in hay else 0,
                                     "escenas": len(historias[b.numero].escenas) if b.numero in historias else 0}
                                    for b in s.libros]}}

    def cambiar_saga(self, d):
        """Un cambio de la pantalla de la saga. No se guarda si con él los libros dejan de poder leerse juntos."""
        nombre = d["archivo"]
        ruta = self.ruta(nombre, saga.EXTENSION)
        if d["accion"] == "deshacer":
            self._deshacer(nombre)
            return self.historia_saga(nombre)
        datos = {k: d[k] for k in ("titulo", "orden", "numero", "mundo", "nombre", "otro") if k in d}
        if d["accion"] == "anadir":
            self.ruta(d["libro"])
            datos["ruta"] = posixpath.relpath(d["libro"], posixpath.dirname(nombre) or ".")
        antes = ruta.read_text(encoding="utf-8")
        nuevo = saga.cambiar(antes, d["accion"], **datos)
        iba = self.historia_saga(nombre)["saga"]["error"] is None
        self._guardar(nombre, [(ruta, antes, nuevo)])
        h = self.historia_saga(nombre)
        if iba and h["saga"]["error"]:
            self._deshacer(nombre)
            raise g.ErrorGhost(f"No lo he cambiado, porque así no se pueden leer los libros juntos: {h['saga']['error']}")
        return h

    def _sagas_de(self, nombre):
        """Las sagas de la carpeta que tienen este libro: [(saga, número de libro, mundo, título de la saga)]."""
        salida = []
        for sg in self._lista(saga.EXTENSION):
            try:
                s = saga.leer((self.carpeta / sg).read_text(encoding="utf-8"))
            except (g.ErrorGhost, OSError, UnicodeDecodeError):
                continue
            for b in s.libros:
                if saga.ruta_libro(sg, b.ruta) == nombre:
                    salida.append((sg, b.numero, b.mundo, s.titulo))
        return salida

    def _resueltos(self, nombre, texto, n):
        """Lo que este libro deja sin explicar a solas y explican los demás libros de sus sagas: {motivo: saga}. El
        texto puede ser el del editor, sin guardar todavía."""
        salida = {}
        if not (n.sin_explicar or n.abiertos):
            return salida
        for sg, numero, mundo, titulo in self._sagas_de(nombre):
            try:
                x = self._saga(sg, mundo)
                u, junto = x["unida"], x["nucleo"]
                ruta = next(b.ruta for b in u.libros if b.numero == numero)
                if x["textos"][ruta] != texto:
                    u = saga.unir(x["saga"], {**x["textos"], ruta: texto}, mundo)
                    junto = g.Nucleo(saga.leer_unida(u))
            except (g.ErrorGhost, OSError):
                continue  # si la saga no se puede leer, el libro avisa de todo lo suyo
            for t in saga.resueltos(u, junto, numero, n):
                salida.setdefault(t, titulo)
        return salida

    # -- señales: cuando un libro cambia, se enteran los que usan lo que cambió (senales.py)

    def _cajon_senales(self, nombre):
        return self._historial(nombre).with_name(self._historial(nombre).name + ".senales.json")

    def _leer_senales(self, nombre):
        try:
            todo = json.loads(self._cajon_senales(nombre).read_text(encoding="utf-8"))
            return todo if isinstance(todo, dict) else {}
        except (OSError, ValueError):
            return {}

    def _pulso(self, sg, mundo):
        """(la saga unida, el estado de sus señales) con lo de ahora: compara con la última vez y apunta qué libros han
        cambiado y a cuáles les afecta. Vale para cualquier cambio: el editor, Word, deshacer o un archivo tocado fuera."""
        x = self._saga(sg, mundo)
        u, rutas = x["unida"], x["rutas"]
        if "leen" not in x:
            leen, donde = senales.lecturas(u, x["nucleo"], x["grafo"])
            x["leen"], x["donde"] = {rutas[n]: v for n, v in leen.items()}, {rutas[n]: v for n, v in donde.items()}
            x["claves"] = {}
            for a in x["avisos"]:
                x["claves"].setdefault(senales.clave_choque(a, rutas, u.titulos), []).append(a)
            x["huellas"] = {rutas[b.numero]: hashlib.sha256(x["textos"][b.ruta].encode()).hexdigest()[:16] for b in u.libros}
        todo = self._leer_senales(sg)
        antes = todo.get(mundo)
        try:
            ahora, nuevas = senales.pulso(antes, x["huellas"], x["claves"], x["leen"],
                                          datetime.now().isoformat(timespec="minutes"))
        except (KeyError, TypeError, AttributeError):  # un estado de otra versión o estropeado: se empieza de cero
            ahora, nuevas = senales.pulso(None, x["huellas"], x["claves"], x["leen"], None)
        if ahora != antes:
            self._escribir_senales(sg, {**todo, mundo: ahora})
        for s in nuevas:
            for libro in s["por"]:
                self.emitidas.setdefault(libro, []).append(
                    senales_id(sg, mundo, s["tipo"], s["clave"] if s["tipo"] == "choque" else s["para"]))
        return x, ahora

    def _escribir_senales(self, sg, todo):
        cajon = self._cajon_senales(sg)
        cajon.parent.mkdir(parents=True, exist_ok=True)
        escribir(cajon, json.dumps(todo, ensure_ascii=False))

    def _avisar_a_los_demas(self, nombre):
        """Después (y antes, para tener con qué comparar) de cambiar un libro. Nunca impide guardar."""
        if nombre.endswith(saga.EXTENSION):
            return
        for sg, _, mundo, _ in self._sagas_de(nombre):
            try:
                self._pulso(sg, mundo)
            except (g.ErrorGhost, OSError):  # la saga no se puede leer ahora; se comparará cuando se pueda
                pass

    def senales(self, nombre, contar=True):
        """Las señales de un libro: `recibidas` (otro libro ha cambiado algo que este usa, o choca con él), `provocadas`
        (lo que ha cambiado este y afecta a otros) y `nuevas`: las provocadas que aún no se le han contado al escritor
        (con `contar`, dejan de ser nuevas)."""
        recibidas, provocadas = [], []
        for sg, numero, mundo, titulo in self._sagas_de(nombre):
            try:
                x, estado = self._pulso(sg, mundo)
            except (g.ErrorGhost, OSError):
                continue
            u, rutas, h = x["unida"], x["rutas"], x["nucleo"].h
            ficha = lambda n: {"numero": n, "titulo": u.titulos[n], "archivo": rutas[n]}  # noqa: B023, E731
            numeros = {rutas[b.numero]: b.numero for b in u.libros}
            de = {"saga": sg, "saga_titulo": titulo}

            def cosas(libro):  # [(clave, frase, por qué libros, desde cuándo, escenas donde mirarlo)]
                visto, lee, ch = estado["visto"].get(libro, {}), x["leen"].get(libro, {}), numeros[libro]  # noqa: B023
                salida = []
                for k, o in estado["origen"].get(libro, {}).items():  # noqa: B023
                    di = lambda p, q, v: frase_vinculo([p, q, *(str(z) for kv in v.items() for z in kv)])
                    t = saga.legible(senales.decir(k, visto.get(k), lee.get(k), h, di), u.titulos, ch)  # noqa: B023
                    salida.append((k, t, [z for z in o["por"] if z in numeros], o["desde"],  # noqa: B023
                                   x["donde"].get(libro, {}).get(k, [])))  # noqa: B023
                return salida

            choques = []
            for clave, o in estado["choques"].items():
                for a in x["claves"].get(clave, []):
                    libros = {n for n, _, _ in a.sitios} | {int(m[1]) for m in saga.ESCENA_SAGA.finditer(a.motivo)}
                    choques.append((clave, o, a, libros, [numeros[z] for z in o["por"] if z in numeros]))
            nombra = lambda a, k: re.search(rf"(?<!\w){re.escape(k.split('|')[1])}(?!\w)", a.motivo)  # noqa: E731

            def ya_choca(k, por, libro):  # el mismo cambio ha provocado un choque que lo dice: no se repite
                return any(libro in libros and set(por) & set(o["por"]) and nombra(a, k)
                           for _, o, a, libros, _ in choques)  # noqa: B023

            distintos = []  # [(aviso, señal)]: dos fichas que no coinciden; la señal dice también qué cambió
            for clave, o, a, libros, por in choques:
                sitio = next(((n, li, esc) for n, li, esc in a.sitios if n != numero), None)
                uno = {**de, "id": senales_id(sg, mundo, "choque", clave), "tipo": "choque", "desde": o["desde"]}
                if numero in por:
                    otros = sorted(libros - {numero})
                    if otros:
                        va, linea, esc = sitio or (otros[0], None, None)
                        provocadas.append({**uno, "para": [ficha(n) for n in otros], "va": {
                            **ficha(va), "escena": esc or self._escena_de(a, va), "linea": linea},
                            "texto": saga.legible(a.motivo, u.titulos, numero, h.trasfondos)})
                elif por and numero in libros:
                    aqui = next(((li, esc) for n, li, esc in a.sitios if n == numero), (None, None))
                    recibidas.append({**uno, "de": [ficha(n) for n in por], "cosas": [{
                        "texto": saga.legible(a.motivo, u.titulos, numero, h.trasfondos),
                        "escenas": [z] if (z := aqui[1] or self._escena_de(a, numero)) else [], "linea": aqui[0]}]})
                    if a.clase == "distinto":
                        distintos.append((a, recibidas[-1]))
            grupos = {}
            for k, t, por, desde, escenas in cosas(nombre):
                if not ya_choca(k, por, numero):
                    y = grupos.setdefault(tuple(por), {**de, "id": senales_id(sg, mundo, "cambio", "+".join(por)),
                                                       "tipo": "cambio", "mundo": mundo, "por": por, "desde": desde,
                                                       "de": [ficha(numeros[z]) for z in por], "cosas": []})
                    y["desde"] = max(y["desde"] or "", desde or "")
                    y["cosas"].append({"texto": t, "escenas": escenas})
                for a, y in distintos:
                    if k.split("|")[0] in ("nace", "secreto", "pregunta") and nombra(a, k):
                        y["cosas"].append({"texto": t, "escenas": []})
            recibidas += grupos.values()
            for libro, n in numeros.items():
                mias = [c for c in cosas(libro) if nombre in c[2] and not ya_choca(c[0], c[2], n)] if libro != nombre else []
                if mias:
                    provocadas.append({**de, "id": senales_id(sg, mundo, "cambio", libro), "tipo": "cambio",
                                       "desde": max(c[3] or "" for c in mias), "para": [ficha(n)],
                                       "texto": "; ".join(c[1] for c in mias), "va": {
                                           **ficha(n), "escena": next((c[4][0] for c in mias if c[4]), None), "linea": None}})
        activas = {x["id"] for x in provocadas}
        nuevas = [x for x in dict.fromkeys(self.emitidas.get(nombre, [])) if x in activas]
        if contar:
            self.emitidas.pop(nombre, None)
        return {"recibidas": recibidas, "provocadas": provocadas, "nuevas": nuevas}

    @staticmethod
    def _escena_de(a, numero):
        """La escena de un libro que nombra un aviso, si nombra alguna."""
        for m in saga.ESCENA_SAGA.finditer(f"{a.motivo} {a.escena or ''}"):
            if int(m[1]) == numero:
                return m[2]
        return None

    def dar_por_visto(self, d):
        """El escritor ya ha mirado lo que cambió en otro libro (o en todos, sin «id»)."""
        nombre = d["archivo"]
        self.ruta(nombre)
        for x in self.senales(nombre, False)["recibidas"]:
            if x["tipo"] == "cambio" and d.get("id") in (None, x["id"]):
                todo = self._leer_senales(x["saga"])
                for libro in x["por"]:
                    senales.dar_por_visto(todo[x["mundo"]], nombre, libro)
                self._escribir_senales(x["saga"], todo)
        return self.senales(nombre)

    def _avisos_de_sagas(self, nombre, por_linea):
        """Lo que no encaja con los otros libros de sus sagas, dicho desde este libro."""
        salida = []
        for sg, numero, mundo, _ in self._sagas_de(nombre):
            try:
                x, _ = self._pulso(sg, mundo)
            except (g.ErrorGhost, OSError) as e:
                salida.append({"clase": "saga", "tipo": "saga", "motivo": f"No se puede comprobar la saga {sg}: {e}",
                               "hechos": [], "pista": "", "escena": None})
                continue
            titulo = x["saga"].titulo
            causa = {clave for clave, o in self._leer_senales(sg).get(mundo, {}).get("choques", {}).items() if nombre in o["por"]}
            for a in x["avisos"]:
                aqui = [(li, esc) for lb, li, esc in a.sitios if lb == numero]
                if not aqui:
                    if senales.clave_choque(a, x["rutas"], x["unida"].titulos) in causa:
                        lb, li, esc = a.sitios[0]
                        salida.append({"clase": "saga", "tipo": a.clase, "saga": sg, "saga_titulo": titulo, "libro": numero,
                                       "motivo": saga.legible(a.motivo, x["unida"].titulos, numero, x["nucleo"].h.trasfondos) +
                                       ". Empezó con un cambio en este libro", "hechos": [], "pista": "", "escena": None,
                                       "va": {"numero": lb, "titulo": x["unida"].titulos[lb], "archivo": x["rutas"][lb],
                                              "escena": esc or self._escena_de(a, lb), "linea": li}})
                    continue
                otros = sorted({lb for lb, _, _ in a.sitios if lb != numero} |
                               {int(m[1]) for m in saga.ESCENA_SAGA.finditer(a.motivo)} - {numero})
                salida.append({"clase": "saga", "tipo": a.clase, "saga": sg, "saga_titulo": titulo, "libro": numero,
                               "motivo": saga.legible(a.motivo, x["unida"].titulos, numero, x["nucleo"].h.trasfondos) +
                               ("" if otros or a.clase == "estado" else " (solo se ve con los demás libros)"),
                               "hechos": [{"linea": li, "escena": esc, "cita": None,
                                           "frase": por_linea.get(li, f"línea {li}")} for li, esc in aqui],
                               "pista": "", "escena": next((esc for _, esc in aqui if esc), None)})
        return salida

    def nueva_saga(self, d):
        titulo = extraer.limpio(d.get("titulo") or "")
        libros = [str(b) for b in d.get("libros") or []]
        for b in libros:
            self.ruta(b)
        texto = saga.escribir(titulo, libros)
        nombre = re.sub(r"[^\w-]+", "-", titulo.lower()).strip("-") + saga.EXTENSION
        destino = self.carpeta / nombre
        if destino.exists():
            raise g.ErrorGhost(f"ya existe una saga llamada {nombre}")
        saga.leer(texto)
        destino.write_text(texto, encoding="utf-8")
        return self.historia_saga(nombre)

    # -- el grafo de grafos: la historia como capas que se cruzan, para navegarla

    def _grafo(self, nombre, mundo=None):
        if str(nombre).endswith(saga.EXTENSION):
            return self._saga(nombre, mundo)["grafo"]
        ruta = self.ruta(nombre)
        texto, _, md = self._todo(ruta)
        if self.memoria_grafo[0] != (nombre, texto):
            n = self._nucleo(texto)
            prosa = dict(extraer.partir(anotaciones.limpiar(md))) if md and n.libro.manuscrito else {}
            self.memoria_grafo = ((nombre, texto), grafo.Grafo(n, prosa, nombre))
        return self.memoria_grafo[1]

    def _grafo_version(self, nombre, rev):
        """El grafo de una versión guardada, leído de lo que guardó (el .ghost y su texto)."""
        if (nombre, rev) not in self.grafos_version:
            cont = self.versiones.contenido(nombre, rev)
            if nombre not in cont:
                raise grafo.ErrorGrafo("esa versión no tiene esta historia")
            md = next((v for k, v in cont.items() if k.endswith(".md")), b"").decode("utf-8")
            texto, _, md = self._todo(self.ruta(nombre), cont[nombre].decode("utf-8"), md)
            try:
                n = g.Nucleo(g.leer(texto))
            except g.ErrorGhost as e:
                raise grafo.ErrorGrafo(f"esa versión no se puede leer: {e}") from None
            prosa = dict(extraer.partir(anotaciones.limpiar(md))) if md and n.libro.manuscrito else {}
            if len(self.grafos_version) >= 40:
                self.grafos_version.clear()
            self.grafos_version[(nombre, rev)] = grafo.Grafo(n, prosa, nombre)
        return self.grafos_version[(nombre, rev)]

    def grafo(self, q):
        f = grafo.Filtro(q.get("desde"), q.get("hasta"), q.get("ocultar", ""), q.get("profundidad", 1))
        nombre, vista, args = q["archivo"], q.get("vista") or "historia", q.get("args") or None
        if str(nombre).endswith(saga.EXTENSION):
            return self._grafo_saga(nombre, vista, args, f, q.get("mundo"))
        if vista in ("revisar", "historial"):
            self.ruta(nombre)
            lista = [] if versiones.sin_git() else self.versiones.lista(nombre)
            ahora = self._grafo(nombre)
            if vista == "historial":
                viejas = [(v["titulo"], v["cuando"], self._grafo_version(nombre, v["id"])) for v in reversed(lista[:30])]
                return ahora.terminar(cambios.historial(args, viejas, ahora, f), vista, args, f)
            rev = q.get("version") or (lista[0]["id"] if lista else None)
            if rev and rev not in {v["id"] for v in lista}:
                raise grafo.ErrorGrafo("no encuentro esa versión")
            if not rev:
                raise grafo.ErrorGrafo("Aún no hay ninguna versión guardada con la que comparar. Guarda una en "
                                       "Archivo → Versiones y, cuando cambies algo, mira aquí qué hay que releer.")
            desde = next((f"{v['titulo']}, {v['cuando']}" for v in lista if v["id"] == rev), "esa versión")
            d = cambios.revisar(self._grafo_version(nombre, rev), ahora, desde, f)
            d["version"] = rev
            d["versiones"] = [{"id": v["id"], "titulo": v["titulo"], "cuando": v["cuando"]} for v in lista[:30]]
            return ahora.terminar(d, vista, args, f)
        return self._grafo(nombre).ver(vista, args, f)

    def _grafo_saga(self, nombre, vista, args, f, mundo=None):
        if vista in ("revisar", "historial"):
            raise grafo.ErrorGrafo("Las versiones se guardan por libro: abre uno de sus libros para ver qué cambió.")
        x = self._saga(nombre, mundo)
        gr, u = x["grafo"], x["unida"]
        d = gr.ver(vista, args, f)
        d["mundo"] = x["mundo"]
        if vista != "historia":
            return d
        if len(x["saga"].mundos()) > 1:
            d["bloques"].insert(0, {"h": "Mundos", "lineas": [[
                {"t": m, "mundo": m} if m != x["mundo"] else f"{m} (el que ves)",
                f" · {grafo._n(sum(b.mundo == m for b in x['saga'].libros), 'libro')}"]
                for m in x["saga"].mundos()]})
        lineas = []
        for a in x["avisos"]:
            fila = [saga.legible(a.motivo, u.titulos, None, x["nucleo"].h.trasfondos)]
            if a.escena and gr.id_escena(a.escena) in gr.nodos:
                fila += [" · ", gr.ir(gr.id_escena(a.escena), saga.legible(f"ir a la escena {a.escena}", u.titulos, None,
                                                                            x["nucleo"].h.trasfondos))]
            vistos = set()
            for lb, li, esc in a.sitios:
                if (lb, esc) not in vistos:
                    vistos.add((lb, esc))
                    fila.append({"t": f"libro {lb}" + (f", escena {esc}" if esc else ", fichas"),
                                 "editar": [esc, li, x["rutas"][lb]]})
            lineas.append(fila)
        d["bloques"].insert(0, {"h": f"Entre libros · {grafo._n(len(lineas), 'aviso')}",
                                "lineas": lineas or [["Los libros encajan entre sí."]], "aviso": bool(lineas)})
        return d

    def grafo_buscar(self, q):
        xs = self._grafo(q["archivo"], q.get("mundo")).buscar(q.get("q", ""))
        return [{**x, "nombre": saga.DEL_LIBRO.sub(r" (del libro \1)", x["nombre"])} for x in xs]

    def grafo_exportar(self, q):
        if q.get("formato") not in grafo.EXPORTADORES:
            raise grafo.ErrorGrafo(f"no sé exportar a «{q.get('formato')}»")
        return grafo.exportar(self.grafo(q), q["formato"]).encode()

    def estado(self, nombre, escena):
        n = self._nucleo(self._todo(self.ruta(nombre))[0])
        g.conocido(escena, n.h.escenas, "escena")
        return [{"personaje": p, "edad": e, "donde": d, "sabe": [n.h.secretos[s] for s in ss]}
                for p, e, d, ss in n.estado(escena)]

    # -- el editor: se escribe el texto y el .ghost, y el núcleo contesta mientras tanto

    def editor(self, nombre):
        """Los dos archivos que se editan: el .ghost y, si lo hay, su manuscrito con anotaciones."""
        ruta = self.ruta(nombre)
        ghost = ruta.read_text(encoding="utf-8")
        md = self._md_de(ruta, ghost)
        try:
            origen = g.leer(ghost).origen
        except g.ErrorGhost:
            origen = None
        return {"ghost": {"nombre": ruta.name, "texto": ghost},
                "md": {"nombre": md.name, "texto": md.read_text(encoding="utf-8")} if md else None,
                "origen": origen}

    def comprobar(self, d):
        """Revisa lo que hay en el editor, guardado o no. Cada aviso dice en qué archivo, línea y columnas está."""
        ruta = self.ruta(d["archivo"])
        ghost = d["ghost"]
        md = d.get("md")
        texto, origen, md = self._todo(ruta, ghost, md)
        lineas_ghost = ghost.count("\n") + (not ghost.endswith("\n"))
        tramos = extraer.tramos(md) if md else []
        escenas_md = [{"id": i, "linea": md.count("\n", 0, a) + 1} for i, a, _ in tramos]
        escenas_ghost = [{"id": m[1], "linea": ghost.count("\n", 0, m.start()) + 1}
                         for m in re.finditer(r'(?m)^\s*escena\s+"?([^"\s]+)', ghost)]
        salida = {"diagnosticos": [], "escenas": {"md": escenas_md, "ghost": escenas_ghost}, "pendiente": []}

        def donde(linea):
            if linea in origen:
                return {"fichero": "md", "linea": origen[linea][0], "desde": origen[linea][1], "hasta": origen[linea][2]}
            if linea <= lineas_ghost:
                l = ghost.split("\n")[linea - 1]
                return {"fichero": "ghost", "linea": linea, "desde": len(l) - len(l.lstrip()), "hasta": len(l)}
            return None
        try:
            n = self._nucleo(texto)
        except g.ErrorGhost as e:
            m = re.match(r"línea (\d+): (.*)", str(e), re.DOTALL)
            sitio = donde(int(m[1])) if m else None
            salida["diagnosticos"].append({**(sitio or {"fichero": "ghost", "linea": 1, "desde": 0, "hasta": 0}),
                                           "clase": "error", "texto": m[2] if m else str(e)})
            return salida

        def avisa(clase, texto, hechos):
            sitios = [x for x in map(donde, (f.linea for f in hechos)) if x]
            for i, x in enumerate(sitios):  # el aviso se subraya en cada línea que interviene
                otros = [y for y in sitios if y is not x]
                salida["diagnosticos"].append({**x, "clase": clase, "texto": texto,
                                               "con": otros, "principal": i == len(sitios) - 1})
        for c in n.conflictos:
            avisa("choque", c.regla.motivo, c.hechos)
        resueltos = self._resueltos(d["archivo"], texto, n)
        for t, f in n.sin_explicar:
            if t not in resueltos:
                avisa("hueco", t, [f])
        for r in n.sin_resolver:
            avisa("hueco", "No se pudo decidir: " + r.motivo, r.hechos)
        if md:
            for f in g.citas_perdidas(n.h, ruta.parent) if n.h.manuscrito else []:
                if f.linea not in origen:
                    avisa("hueco", "Esta cita no está en el manuscrito", [f])
        for c, _, m in n.intencionales:
            avisa("intencional", f"{c.regla.motivo}. Motivo: {m}", c.hechos)
        salida["pendiente"] = [{"texto": t, **(donde(f.linea) or {})} for t, f in n.abiertos if t not in resueltos] + \
                              [{"texto": t, **(donde(f.linea) or {})} for t, f in n.h.pendientes] + \
                              [{"texto": f"La escena {e} tiene que contar: {t}", **(donde(f.linea) or {})}
                               for e, t, f in n.por_escribir]
        salida["nombres"] = sorted({*n.h.personajes, *n.h.lugares, *n.h.secretos, *n.h.hilos, *n.h.objetos, *n.h.posibles})
        salida["sugerencias"] = self._sugerir_presentes(n.h, md, tramos)
        return salida

    @staticmethod
    def _sugerir_presentes(h, md, tramos):
        """Sin IA: en una escena sin «presentes», propone a los personajes declarados cuyo nombre sale en su texto.
        Solo es una propuesta: nombrar a alguien no siempre es que esté."""
        salida = []
        for ident, a, b in tramos:
            e = h.escenas.get(ident)
            if not e or e.presentes:
                continue
            limpio = anotaciones.limpiar(md[a:b])
            nombrados = [p for p in h.personajes if re.search(rf"(?<![\w]){re.escape(p)}(?![\w])", limpio)]
            if nombrados:
                fin = a + len(md[a:b].rstrip())
                salida.append({"escena": ident, "linea": md.count("\n", 0, fin) + 1,  # se añade tras esta línea
                               "texto": ":: presentes " + ", ".join(nombrados)})
        return salida

    def estado_en(self, d):
        """Cómo están las cosas al empezar una escena: lo que Lean llama el estado de la prueba."""
        texto = self._todo(self.ruta(d["archivo"]), d["ghost"], d.get("md"))[0]
        n = self._nucleo(texto)
        e = d["escena"]
        g.conocido(e, n.libro.escenas, "escena")
        orden = n.orden()
        momento = n.momentos[orden.index(e)] if e in orden else {"activos": [], "predicciones": []}
        sit = n.situacion.get(e, {})
        rasgos = n.rasgos(e)
        una = n.personas(n.h.escenas[e].presentes)
        gente = [{"personaje": p, **({"tambien": n.nombres(p)[1:]} if n.nombres(p)[1:] else {}), "edad": edad, "donde": donde, "sabe": [n.h.secretos[s] for s in ss],
                  **({"rasgos": rasgos[p]} if p in rasgos else {}),
                  **({"cree": [f"{n.h.secretos[s]}: {g.decir_version(v, p)}" for s, v in sit[p]["cree"].items()]}
                     if sit.get(p, {}).get("cree") else {}),
                  "lleva": sit.get(p, {}).get("lleva", []), "sufre": sit.get(p, {}).get("sufre", [])}
                 for p, edad, donde, ss in n.estado(e) if p in una]
        esc = n.h.escenas[e]
        return {"escena": e, "titulo": esc.titulo, "capitulo": esc.capitulo,
                "cuando": " ".join(x[-1].texto.partition(" ")[2] for x in (esc.dia, esc.cuando, esc.sin_anio) if x) or None,
                "lugar": esc.lugar[0] if esc.lugar else None, "presentes": esc.presentes, "gente": gente,
                **({"cosas": {q: r for q, r in rasgos.items() if q not in n.h.personajes}}
                   if any(q not in n.h.personajes for q in rasgos) else {}),
                "lector": {"sabe": [n.h.secretos[s] for s in n.lector[e]["sabe"]],
                           **({"cree": [f"{n.h.secretos[s]}: {g.decir_version(v)}" for s, v in n.lector[e]["cree"].items()]}
                              if n.lector[e].get("cree") else {}),
                           **({"mismos": [f"{g.con_y(x)} son la misma persona" for x in n.lector[e]["mismos"]]}
                              if n.lector[e].get("mismos") else {}),
                           "hilos": [n.h.hilos[x] for x in n.lector[e]["hilos"]]},
                "reglas": [{"suceso": n.h.posibles.get(p["suceso"], p["suceso"]), "seguro": p["seguro"]}
                           for p in momento["predicciones"]],
                **({"revision": self._pulir(d, n, e)} if d.get("md") else {})}

    def _pulir(self, d, n, e):
        """Lo que queda por pulir en una escena: estilo (al momento) y lo que dijeron el auditor y el crítico."""
        import revision
        prosas = self._prosas_de(d["md"])
        if e not in prosas:
            return {"abiertos": [], "revisada": False, "escrita": False}
        ruta = self.ruta(d["archivo"])  # lo revisado se guarda junto a la historia, como hace el arnés
        abiertos, sin_revisar = revision.abiertos(ruta.parent, ruta.stem, n.libro, prosas, e)
        return {"abiertos": abiertos, "revisada": e not in sin_revisar, "escrita": True}

    @staticmethod
    def _prosas_de(md):
        return {i: md[a:b] for i, a, b in extraer.tramos(md) if i} if md and extraer.numerado(md) else {}

    def revisar(self, d):
        """Pasa el auditor y el crítico por la escena del cursor (tarda alrededor de un minuto) y guarda lo que digan."""
        import revision
        ruta = self.ruta(d["archivo"])
        texto, origen, md = self._todo(ruta)
        n = self._nucleo(texto)
        prosas = self._prosas_de(md)
        e = d["escena"]
        if e not in prosas:
            raise g.ErrorGhost("esta escena todavía no tiene texto guardado")
        fallos = revision.revisar_escena(ruta.parent, ruta.stem, n, origen, e, prosas[e])
        if fallos:
            raise g.ErrorGhost(f"el {', '.join(fallos)} no dio una respuesta completa; prueba otra vez")
        return {"hecho": True}

    def descartar(self, d):
        import revision
        ruta = self.ruta(d["archivo"])
        texto, _, md = self._todo(ruta)
        n = self._nucleo(texto)
        return {"quedan": revision.descartar(ruta.parent, ruta.stem, n.libro, self._prosas_de(md), d["id"], d["motivo"])}

    def guardar(self, d):
        """Guarda lo escrito en el editor, si nadie ha cambiado los archivos mientras tanto. Se puede deshacer."""
        ruta = self.ruta(d["archivo"])
        with self.turno:
            ghost_antes = ruta.read_text(encoding="utf-8")
            if ghost_antes != d["ghost_original"]:
                raise g.ErrorGhost("el .ghost ha cambiado mientras escribías; recarga el editor")
            md = self._md_de(ruta, ghost_antes)
            md_antes = md.read_text(encoding="utf-8") if md else None
            if md and d.get("md") is not None and md_antes != d.get("md_original"):
                raise g.ErrorGhost("el texto ha cambiado mientras escribías; recarga el editor")
            try:
                word = g.leer(ghost_antes).origen
            except g.ErrorGhost:  # se puede guardar un .ghost a medio escribir, como en cualquier editor
                word = None
            if word and d.get("md") is not None and d["md"] != md_antes:
                raise g.ErrorGhost("el texto sale de Word: cámbialo allí")
            nuevo_md = self._md_de(ruta, d["ghost"])
            if md and nuevo_md != md:
                raise g.ErrorGhost("el editor no cambia de manuscrito; hazlo en el .ghost a mano")
            self._guardar(d["archivo"], [(ruta, ghost_antes, d["ghost"]),
                                         (md, md_antes, d["md"] if d.get("md") is not None else md_antes)])
        return self.editor(d["archivo"])

    # -- cambios

    def cambiar(self, d):
        ruta = self.ruta(d["archivo"])
        if d["accion"] == "deshacer":
            self._deshacer(d["archivo"])
            return self.historia(d["archivo"])
        texto = ruta.read_text(encoding="utf-8")
        antes, lineas = g.leer(texto), texto.splitlines()
        manuscrito, prosa = self._manuscrito(ruta, antes)
        nueva_prosa, escenas = prosa, len(antes.escenas)
        accion = d["accion"]
        if antes.origen and accion in ("prosa", "escena", "organizar", "borrar_escena", "capitulo", "nuevo_capitulo", "partir"):
            raise g.ErrorGhost(f"El texto sale de {antes.origen}: cámbialo en Word y Ghostwriter lo seguirá.")
        if accion in ("aprobar", "rechazar", "editar"):
            if d["linea"] > len(lineas):
                raise g.ErrorGhost("este hecho está anotado en el texto: cámbialo en el Editor")
            self._cambiar_linea(lineas, accion, d)
        elif accion == "anadir":
            a, b = self._tramo(lineas, d.get("escena"))
            lineas[b:b] = [("  " if d.get("escena") else "") + una_linea(t) for t in d.get("textos") or [d["texto"]]]
        elif accion == "aprobar_escena":
            a, b = self._tramo(lineas, d["escena"])
            lineas[a:b] = map(sin_marca, lineas[a:b])
        elif accion == "tiempo":
            self._cambiar_tiempo(lineas, d)
        elif accion == "fecha":
            nueva_prosa = self._cambiar_fecha(ruta, texto, lineas, prosa, d)
        elif accion == "prosa":
            if any(i == d.get("escena") and ("[[" in t or re.search(r"(?m)^\s*::", t)) for i, t in extraer.partir(prosa or "")):
                raise g.ErrorGhost("esta escena tiene anotaciones en el texto: edítala en el Editor")
            nueva_prosa = self._cambiar_prosa(prosa, d)
        elif accion == "partir":  # una escena nueva empieza donde está el cursor del Editor
            if prosa is None or prosa != d["md"]:
                raise g.ErrorGhost("el texto ha cambiado; vuelve a intentarlo")
            sitio = next((t for t in extraer.tramos(prosa) if t[1] <= d["en"] <= t[2]), None)
            if sitio is None:
                raise g.ErrorGhost("pon el cursor dentro del texto de una escena")
            ident, ini, fin = sitio
            antes_, despues_ = prosa[ini:d["en"]].strip(), prosa[d["en"]:fin].strip()
            if not antes_ or not despues_:
                raise g.ErrorGhost("pon el cursor donde empieza lo que irá en la escena nueva, no al principio ni al final")
            lineas, nueva_prosa = self._organizar(lineas, prosa, {**d, "escena": ident, "antes": antes_, "despues": despues_})
            escenas += 1
        elif accion in ("escena", "organizar", "borrar_escena", "capitulo", "nuevo_capitulo"):
            lineas, nueva_prosa = self._organizar(lineas, prosa, d)
            escenas += {"escena": 1, "organizar": 0, "borrar_escena": -1, "capitulo": 0, "nuevo_capitulo": 0}[accion]
        else:
            raise g.ErrorGhost("acción desconocida")
        nuevo = "\n".join(lineas).rstrip() + "\n"
        if len(g.leer(nuevo).escenas) != escenas:  # si no se puede leer, no se guarda
            raise g.ErrorGhost("aquí no se añaden ni quitan escenas; usa «Nueva escena»")
        self._guardar(d["archivo"], [(ruta, texto, nuevo), (manuscrito, prosa, nueva_prosa)])
        return self.historia(d["archivo"])

    # Cada cambio se guarda en .ghostwriter/ para poder deshacerlo otro día.

    # -- el texto en Word

    def _desde_word(self, docx):
        """El manuscrito que sale del Word, leído de nuevo solo si el archivo ha cambiado."""
        firma = (docx.stat().st_mtime_ns, docx.stat().st_size)
        if self.words.get(docx, (None,))[0] != firma:
            titulo, capitulos = extraer.desde_word(docx)
            if not capitulos:
                raise ValueError(f"{docx.name} no tiene texto")
            self.words[docx] = (firma, extraer.a_manuscrito(titulo, capitulos))
        return self.words[docx][1]

    def _seguir_word(self, nombre):
        """Si el Word ha cambiado, actualiza el manuscrito y lleva cada escena del .ghost con su texto."""
        ruta = self.ruta(nombre)
        texto = ruta.read_text(encoding="utf-8")
        try:
            h = g.leer(texto)
        except g.ErrorGhost:
            return None
        if not h.origen:
            return None
        docx = (ruta.parent / h.origen).resolve()
        md = (ruta.parent / h.manuscrito[0]).resolve()
        if not docx.is_relative_to(self.carpeta) or not docx.is_file():
            return f"No encuentro {h.origen}. Lo que ves es la última versión que leí."
        if not md.is_relative_to(self.carpeta) or md.suffix != ".md":
            return f"El manuscrito de esta historia tiene que ser un .md dentro de la carpeta."
        try:
            nueva = self._desde_word(docx)
        except ValueError as e:
            return f"{e}. Lo que ves es la última versión que leí."
        with self.turno:
            prosa = md.read_text(encoding="utf-8") if md.is_file() else ""
            texto = ruta.read_text(encoding="utf-8")
            if prosa == nueva:
                return None
            lineas, cambios = self._rehacer_escenas(texto.splitlines(), prosa, nueva)
            nuevo = "\n".join(lineas) + "\n"
            g.leer(nuevo)
            self._guardar(nombre, [(ruta, texto, nuevo), (md, prosa, nueva)])
        partes = [f"{t} {', '.join(v)}" for t, v in cambios.items() if v and t != "hechos"]
        if not partes:
            return None
        quitados = f" Con las escenas quitadas se fueron {cambios['hechos']} hechos (Deshacer no los recupera: vuelve a escribirlas en Word)." if cambios["hechos"] else ""
        return f"Actualizado desde {h.origen}: " + "; ".join(partes) + "." + quitados + \
            " Si una cita ya no está, sale en Avisos. Las escenas cambiadas se pueden releer con IA."

    @staticmethod
    def _cabecera(ident, titulo, capitulo, anterior):
        """Las líneas que abren una escena, con su «capitulo» delante si empieza uno."""
        cap = f'\ncapitulo "{extraer.limpio(capitulo)}"' if capitulo and capitulo != anterior else ""
        return f'{cap}\nescena {ident} "{titulo}"\n'

    @staticmethod
    def _titulos(md):
        """[(título, texto)] de cada escena: el de su capítulo si es la única que tiene, o ""."""
        caps = extraer.capitulos_de(md)
        return [(c if caps.count(c) == 1 else "", t) for c, (_, t) in zip(caps, extraer.partir(md))]

    @staticmethod
    def _sin_capitulos(lineas):
        return [l for l in lineas if not re.match(r"\s*capitulo\b", l)]

    @staticmethod
    def _rehacer_escenas(lineas, prosa, nueva):
        """Las escenas del .ghost, en el orden del texto nuevo. Cada una conserva sus hechos, y los capítulos
        salen de los títulos del texto nuevo."""
        lineas = Taller._sin_capitulos(lineas)
        cortes = [i for i, l in enumerate(lineas) if re.match(r"\s*escena\b", l)]
        ids = [g.trocear(lineas[i])[1][0] for i in cortes]
        cabeza = lineas[:cortes[0]] if cortes else lineas + [""]
        bloques = [lineas[i:j] for i, j in zip(cortes, cortes[1:] + [len(lineas)])]
        viejas = Taller._titulos(prosa) if prosa.strip() else []
        if len(viejas) != len(ids):  # el .ghost y el texto no iban a la par: se emparejan por posición lo que se pueda
            viejas = (viejas + [("", "")] * len(ids))[:len(ids)]
        nuevas, caps = Taller._titulos(nueva), extraer.capitulos_de(nueva)
        pares = extraer.emparejar(viejas, nuevas)
        mapa = {ids[i]: str(j + 1) for j, i in enumerate(pares) if i is not None}
        cambios = {"escenas nuevas": [], "con cambios": [], "cambiadas de sitio": [], "quitadas": [], "hechos": 0}
        for k, i in enumerate(ids):
            if i not in mapa:
                cambios["quitadas"].append(f"«{g.trocear(bloques[k][0])[2][0]}»")
                cambios["hechos"] += sum(1 for l in bloques[k][1:] if l.strip())
        salida, previa = list(cabeza), -1
        while salida and not salida[-1].strip():
            salida.pop()
        salida.append("")
        for j, (tit, texto) in enumerate(nuevas):
            i = pares[j]
            if caps[j] and caps[j] != (caps[j - 1] if j else None):
                salida.append(f'capitulo "{extraer.limpio(caps[j])}"')
            nombre = extraer.limpio(tit) or f"Escena {j + 1}"
            if i is None:
                salida += [f'escena {j + 1} "{nombre}"', ""]
                cambios["escenas nuevas"].append(f"{j + 1} «{nombre}»")
                continue
            bloque = bloques[i]
            while bloque and not bloque[-1].strip():
                bloque = bloque[:-1]
            cabecera = re.sub(r'^(\s*escena\s+)("[^"]*"|\S+)', rf"\g<1>{j + 1}", bloque[0])
            if tit and g.trocear(bloque[0])[2][0] == viejas[i][0] and tit != viejas[i][0]:
                cabecera = re.sub(r'"[^"]*"', lambda _: f'"{nombre}"', cabecera, count=1)  # seguía al título de Word
            salida.append(cabecera)
            for l in bloque[1:]:
                m = re.match(r'(\s*tras\s+)"?([^"\s]+)"?(.*)', l)
                if m and m[2] not in mapa:
                    continue  # el orden respecto a una escena quitada ya no significa nada
                salida.append(f"{m[1]}{mapa[m[2]]}{m[3]}" if m else l)
            salida.append("")
            ahora = f"{j + 1} «{g.trocear(cabecera)[2][0]}»"
            if texto != viejas[i][1]:
                cambios["con cambios"].append(ahora)
            if i < previa:
                cambios["cambiadas de sitio"].append(ahora)
            previa = max(previa, i)
        return salida, cambios

    def abrir_word(self, d):
        """Abre el Word de la historia con la aplicación del equipo."""
        ruta = self.ruta(d["archivo"])
        h = g.leer(ruta.read_text(encoding="utf-8"))
        docx = (ruta.parent / (h.origen or "")).resolve()
        if not h.origen or not docx.is_relative_to(self.carpeta) or not docx.is_file():
            raise g.ErrorGhost("esta historia no sale de un Word")
        subprocess.run(["open", str(docx)], check=False)
        return {}

    def _historial(self, nombre):
        return self.carpeta / ".ghostwriter" / nombre.replace("/", "__")

    def _previos(self, nombre):
        return sorted(self._historial(nombre).glob("*.json"))

    def _guardar(self, nombre, cambios):
        cambios = [(str(r.relative_to(self.carpeta)), a, b) for r, a, b in cambios if r and a != b]
        if not cambios:
            return
        previos = self._previos(nombre)
        self._avisar_a_los_demas(nombre)  # cómo estaba todo, por si es la primera vez
        destino = self._historial(nombre)
        destino.mkdir(parents=True, exist_ok=True)
        n = int(previos[-1].stem) + 1 if previos else 1
        escribir(destino / f"{n:08}.json", json.dumps(cambios, ensure_ascii=False))
        for r, _, b in cambios:
            escribir(self.carpeta / r, b)
        for viejo in previos[:-MAXIMO + 1]:
            viejo.unlink()
        self._tras_guardar(nombre)

    # -- versiones, borradores y copia (versiones.py)

    def _tras_guardar(self, nombre):
        """Tras cada cambio, una versión automática si toca, y su copia en segundo plano. Nunca impide guardar."""
        if nombre.endswith(saga.EXTENSION):  # las versiones van por libro
            return
        self._avisar_a_los_demas(nombre)
        try:
            if self.versiones.automatica(nombre):
                self.versiones.copiar_luego(nombre)
        except (versiones.ErrorVersiones, OSError):
            pass

    def _tras_cambiar_archivos(self, nombre):
        """Versiones o borradores han reescrito los archivos: Deshacer empieza de cero (lo de antes quedó guardado
        como versión) y se olvida lo leído."""
        for previo in self._previos(nombre):
            previo.unlink()
        self.memoria = (None, None)
        self.words = {}

    def _resumen_versiones(self, nombre):
        try:
            rama = self.versiones.borrador_actual(nombre)
            return {"borrador": None if rama == versiones.PRINCIPAL else versiones.titulo_rama(rama),
                    "aviso": self.versiones.aviso(nombre)}
        except (versiones.ErrorVersiones, OSError, ValueError):
            return {"borrador": None, "aviso": None}

    def lista_versiones(self, nombre):
        self.ruta(nombre)
        return {**self.versiones.estado(nombre), "copia": self.versiones.estado_copia(nombre)}

    def comparar_versiones(self, nombre, viejo, nuevo="ahora"):
        self.ruta(nombre)
        return self.versiones.comparar(nombre, viejo, nuevo or "ahora")

    def version(self, d):
        self.ruta(d["archivo"])
        self.versiones.guardar_version(d["archivo"], d.get("titulo"))
        self.versiones.copiar_luego(d["archivo"])
        return self.lista_versiones(d["archivo"])

    def volver(self, d):
        self.ruta(d["archivo"])
        self.versiones.volver(d["archivo"], d["version"])
        self._tras_cambiar_archivos(d["archivo"])
        self.versiones.copiar_luego(d["archivo"])
        return self.lista_versiones(d["archivo"])

    def borrador(self, d):
        nombre, accion = d["archivo"], d["accion"]
        self.ruta(nombre)
        if accion == "crear":
            self.versiones.crear_borrador(nombre, d.get("titulo"))
        elif accion == "cambiar":
            self.versiones.cambiar_borrador(nombre, d["id"])
            self._tras_cambiar_archivos(nombre)
        elif accion == "quedarse":
            self.versiones.quedarse(nombre)
        elif accion == "borrar":
            self.versiones.borrar_borrador(nombre, d["id"])
        else:
            raise g.ErrorGhost("acción desconocida")
        self.versiones.copiar_luego(nombre)
        return self.lista_versiones(nombre)

    def copia(self, d):
        """Elige dónde copiar y copia ya, en segundo plano (subir a internet puede tardar)."""
        self.ruta(d["archivo"])
        self.versiones.configurar(carpeta=d.get("carpeta"), remoto=d.get("remoto"))
        self.versiones.copiar_luego(d["archivo"])
        return self.lista_versiones(d["archivo"])

    def copiar(self, d):
        self.ruta(d["archivo"])
        if not self.versiones.copiar_luego(d["archivo"]) and d["archivo"] not in self.versiones.copiando:
            raise g.ErrorGhost("aún no has elegido dónde copiar")
        return self.lista_versiones(d["archivo"])

    def recuperables(self, d):
        """Las historias de una copia; sin origen, solo los sitios probables (para un equipo nuevo, sin historias)."""
        if not str(d.get("origen") or "").strip():
            return {"historias": None, "lugares": versiones.lugares()}
        return {"historias": self.versiones.recuperables(d.get("origen")), "lugares": versiones.lugares()}

    def recuperar(self, d):
        nombre = d["historia"]
        self.versiones.recuperar(d.get("origen"), nombre)
        return {"archivo": nombre, **self.archivos()}

    @staticmethod
    def instalar_git(_d=None):
        """Abre el instalador de Apple de las herramientas de desarrollo, que traen git."""
        if sys.platform != "darwin":
            raise g.ErrorGhost("instala git con el gestor de paquetes de tu sistema y vuelve a abrir Ghostwriter")
        subprocess.Popen(["xcode-select", "--install"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        versiones._GIT = None  # que se vuelva a mirar cuando acabe la instalación
        return {"ok": True}

    def _deshacer(self, nombre):
        previos = self._previos(nombre)
        if not previos:
            return
        cambios = json.loads(previos[-1].read_text(encoding="utf-8"))
        validas = set(self._lista(".ghost") + self._lista(".md") + self._lista(saga.EXTENSION))
        if any(r not in validas or (self.carpeta / r).read_text(encoding="utf-8") != b for r, _, b in cambios):
            raise g.ErrorGhost("el archivo se ha cambiado fuera de Ghostwriter; no puedo deshacer")
        for r, a, _ in cambios:
            escribir(self.carpeta / r, a)
        previos[-1].unlink()

    def _manuscrito(self, ruta, h):
        if not h.manuscrito:
            return None, None
        md = (ruta.parent / h.manuscrito[0]).resolve()
        if not md.is_relative_to(self.carpeta) or not md.is_file():
            return None, None
        return md, md.read_text(encoding="utf-8")

    @staticmethod
    def _tramo(lineas, escena):
        """Líneas de una escena (o de las fichas, si no se indica), sin blancos al final."""
        cabeceras = [i for i, l in enumerate(lineas) if re.match(r"\s*escena\b", l)]
        if escena is None:  # las fichas acaban en la primera escena o capítulo, y antes de los comentarios que los anuncian
            b = next((i for i, l in enumerate(lineas) if re.match(r"\s*(escena|capitulo)\b", l)), len(lineas))
            a = 0
            while b > 0 and b < len(lineas) and (not lineas[b - 1].strip() or lineas[b - 1].lstrip().startswith("#")):
                b -= 1
        else:
            a = next((i for i in cabeceras if g.trocear(lineas[i])[1][0] == escena), None)
            if a is None:
                raise g.ErrorGhost(f"no encuentro la escena {escena}")
            b = next((i for i, l in enumerate(lineas) if i > a and re.match(r"\s*(escena|capitulo)\b", l)), len(lineas))
        while b > a and not lineas[b - 1].strip():
            b -= 1
        return a, b

    @staticmethod
    def _cambiar_linea(lineas, accion, d):
        i = d["linea"] - 1
        if not 0 <= i < len(lineas) or lineas[i] != d["original"]:
            raise g.ErrorGhost("el archivo ha cambiado; vuelve a cargarlo")
        if accion == "aprobar":
            lineas[i] = sin_marca(lineas[i])
        elif accion == "editar":
            lineas[i] = re.match(r"\s*", lineas[i])[0] + una_linea(d["texto"])
        else:
            piezas = [p[0] for p in g.trocear(lineas.pop(i))]
            if piezas[0] in ("hilo", "objeto"):  # lo propuesto que dependía de esta ficha se va con ella
                verbos = ("abre", "avanza", "cierra") if piezas[0] == "hilo" else \
                    ("muestra", "destruye", "coge", "usa", "da", "deja")
                def suya(l):
                    p = [x[0] for x in g.trocear(l)]
                    return bool(p) and l.rstrip().endswith(MARCA) and p[0] in verbos and \
                        piezas[1] == p[1 if p[0] in ("abre", "avanza", "cierra", "muestra", "destruye") else 2]
                lineas[:] = [l for l in lineas if not suya(l)]

    def _cambiar_fecha(self, ruta, texto, lineas, prosa, d):
        """Pone a la escena otra fecha (y hora, si se da), allí donde esté escrito su «cuando»: en el .ghost o
        anotado dentro del texto. Si no tenía, se añade en el .ghost. Devuelve el texto, cambiado o no."""
        fecha, hora = d["fecha"], d.get("hora")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha) or hora and not re.fullmatch(r"\d{1,2}:\d{2}", hora):
            raise g.ErrorGhost("fecha AAAA-MM-DD y hora HH:MM")
        nuevo = f"cuando {fecha}" + (f" {hora}" if hora else "")
        junto, origen = anotaciones.combinar(texto, prosa or "")
        e = g.leer(junto).escenas.get(d["escena"])
        if e is None:
            raise g.ErrorGhost(f"no encuentro la escena {d['escena']}")
        viejo = e.cuando or e.sin_anio
        if viejo and viejo[-1].linea in origen:  # anotado en el texto: se cambia allí mismo
            n, desde, hasta = origen[viejo[-1].linea]
            ls = prosa.split("\n")
            trozo = ls[n - 1][desde:hasta]
            ls[n - 1] = ls[n - 1][:desde] + re.sub(r"cuando\s+[^\]|]*?(?=\s*(\]\]|\||$))", nuevo, trozo, count=1) + ls[n - 1][hasta:]
            return "\n".join(ls)
        if viejo:  # en el .ghost: se cambia la línea y se conserva su cita
            l = lineas[viejo[-1].linea - 1]
            lineas[viejo[-1].linea - 1] = re.sub(r"cuando\s+[^|#]*?(?=\s*(\||#|$))", nuevo, l, count=1)
            return prosa
        a, b = self._tramo(lineas, d["escena"])  # no tenía fecha
        lineas[b:b] = ["  " + nuevo]
        return prosa

    def _cambiar_tiempo(self, lineas, d):
        """Sustituye cuándo ocurre la escena; lo que no cambia conserva su cita."""
        a, b = self._tramo(lineas, d["escena"])
        nuevas = [una_linea(x) for x in d["lineas"]]
        quedan = []
        for l in lineas[a + 1:b]:
            piezas = [p[0] for p in g.trocear(l)]
            if piezas and piezas[0] in ("cuando", "dia", "dura", "tras"):
                hecho = " ".join(piezas[:piezas.index("|")] if "|" in piezas else piezas)
                if hecho.removesuffix(MARCA).strip() not in nuevas:
                    continue
                nuevas.remove(hecho.removesuffix(MARCA).strip())
            quedan.append(l)
        lineas[a + 1:b] = ["  " + x for x in nuevas] + quedan

    @staticmethod
    def _cambiar_prosa(prosa, d):
        if prosa is None:
            raise g.ErrorGhost("no encuentro el manuscrito")
        tramo = next((t for t in extraer.tramos(prosa) if t[0] == d["escena"]), None)
        if not tramo or prosa[tramo[1]:tramo[2]] != d["original"]:
            raise g.ErrorGhost("el manuscrito ha cambiado; vuelve a cargarlo")
        nuevo = d["texto"].replace("\r\n", "\n").strip()
        salida = prosa[:tramo[1]] + nuevo + prosa[tramo[2]:]
        espera = [(i, nuevo if i == d["escena"] else t) for i, t in extraer.partir(prosa)]
        if extraer.partir(salida) != espera:
            raise g.ErrorGhost("el texto no puede quedar vacío ni contener separadores de escena (***, ## o **1.**)")
        return salida

    def _organizar(self, lineas, prosa, d):
        """Crea, mueve, renombra o borra una escena, la cambia de capítulo o renombra un capítulo,
        y renumera ambos archivos a la vez."""
        h = g.leer("\n".join(lineas))
        capitulo_de = {e.id: e.capitulo for e in h.escenas.values()}
        if not h.capitulos and prosa is not None and len(extraer.capitulos_de(prosa)) == len(h.escenas):
            # un .ghost de antes de los capítulos: los títulos ## del texto lo eran
            capitulo_de = dict(zip(h.escenas, (c or None for c in extraer.capitulos_de(prosa))))
        lineas = self._sin_capitulos(lineas)
        cortes = [i for i, l in enumerate(lineas) if re.match(r"\s*escena\b", l)]
        ids = [g.trocear(lineas[i])[1][0] for i in cortes]
        cabeza = lineas[:cortes[0]] if cortes else lineas + [""]
        bloques = [lineas[i:j] for i, j in zip(cortes, cortes[1:] + [len(lineas)])]
        textos = [t for _, t in extraer.partir(prosa)] if prosa is not None else [None] * len(ids)
        if prosa is not None and [i for i, _ in extraer.partir(prosa)] != ids:
            raise g.ErrorGhost("las escenas del manuscrito y las del .ghost no coinciden; iguálalas antes")
        escenas = [[i, b, t, capitulo_de.get(i)] for i, b, t in zip(ids, bloques, textos)]
        titulo = extraer.limpio(d.get("titulo") or "")
        capitulo = extraer.limpio(d["capitulo"]) or None if "capitulo" in d else False  # False: no se toca
        borrada = None
        if d["accion"] == "nuevo_capitulo":  # empieza en una escena y se lleva las que la siguen en su capítulo
            nuevo = extraer.limpio(d["titulo"])
            if not nuevo:
                raise g.ErrorGhost("el capítulo necesita un título")
            if nuevo in {e[3] for e in escenas}:
                raise g.ErrorGhost(f"ya hay un capítulo «{nuevo}»")
            if d["desde"] not in ids:
                raise g.ErrorGhost(f"no encuentro la escena {d['desde']}")
            k = ids.index(d["desde"])
            viejo = escenas[k][3]
            while k < len(escenas) and escenas[k][3] == viejo:
                escenas[k][3] = nuevo
                k += 1
        elif d["accion"] == "partir":
            k = ids.index(d["escena"])
            viejo = escenas[k][3]
            nuevo = extraer.limpio(d.get("capitulo_nuevo") or "") or None
            if nuevo and nuevo in {e[3] for e in escenas}:
                raise g.ErrorGhost(f"ya hay un capítulo «{nuevo}»")
            escenas[k][2] = d["antes"]
            escenas.insert(k + 1, [None, [f'escena 0 "{titulo or "Escena nueva"}"', ""], d["despues"], nuevo or viejo])
            if nuevo:  # el capítulo nuevo se lleva también las escenas que seguían en el viejo
                j = k + 2
                while j < len(escenas) and escenas[j][3] == viejo:
                    escenas[j][3] = nuevo
                    j += 1
        elif d["accion"] == "capitulo":
            viejo, nuevo = d["viejo"], extraer.limpio(d["nuevo"])
            if not nuevo:
                raise g.ErrorGhost("el capítulo necesita un título")
            for e in escenas:
                if e[3] == viejo:
                    e[3] = nuevo
        elif d["accion"] == "escena":
            texto = d["texto"].replace("\r\n", "\n").strip()
            if prosa is not None and not texto:
                raise g.ErrorGhost("escribe al menos una frase para la escena")
            sitio = [e[0] for e in escenas].index(d["despues_de"]) + 1 if d["despues_de"] is not None else 0
            if capitulo is False:  # la escena nueva entra en el capítulo de la de antes
                vecina = escenas[sitio - 1] if sitio else escenas[0] if escenas else None
                capitulo = vecina[3] if vecina else None
            esta = [None, [f'escena 0 "{titulo or "Escena nueva"}"', *("  " + una_linea(l) for l in d.get("hechos", [])), ""],
                    texto, capitulo]
            escenas.insert(sitio, esta)
        else:
            if d["escena"] not in ids:
                raise g.ErrorGhost(f"no encuentro la escena {d['escena']}")
            esta = escenas.pop(ids.index(d["escena"]))
            if d["accion"] == "borrar_escena":
                borrada = esta[0]
            else:
                sitio = [e[0] for e in escenas].index(d["despues_de"]) + 1 if d["despues_de"] is not None else 0
                if titulo:
                    viejo = g.trocear(esta[1][0])[2][0]
                    esta[1] = [re.sub(r'"[^"]*"', lambda _: f'"{titulo}"', esta[1][0], count=1), *esta[1][1:]]
                    if esta[3] == viejo and all(e[3] != viejo for e in escenas):
                        esta[3] = titulo  # un capítulo de una sola escena con su mismo título: siguen juntos
                if capitulo is not False:
                    esta[3] = capitulo
                escenas.insert(sitio, esta)
        base = int(ids[0]) if ids and ids[0].isdecimal() else 1
        nuevos = {e[0]: str(base + i) for i, e in enumerate(escenas) if e[0] is not None}
        salida, previo = list(cabeza), None
        while salida and not salida[-1].strip():
            salida.pop()
        salida.append("")
        for i, (_, bloque, _, cap) in enumerate(escenas):
            while bloque and not bloque[-1].strip():
                bloque = bloque[:-1]
            if cap and cap != previo:
                salida.append(f'capitulo "{cap}"')
            previo = cap
            salida.append(re.sub(r'^(\s*escena\s+)("[^"]*"|\S+)', rf"\g<1>{base + i}", bloque[0]))
            for l in bloque[1:]:
                m = re.match(r'(\s*tras\s+)"?([^"\s]+)"?(.*)', l)
                if m and m[2] == borrada:
                    continue  # el orden respecto a una escena borrada ya no significa nada
                salida.append(f"{m[1]}{nuevos[m[2]]}{m[3]}" if m else l)
            salida.append("")
        if prosa is None:
            return salida, None
        montado = [(e[3] or "", e[2]) for e in escenas]
        nueva = extraer.recomponer(prosa, montado)
        if extraer.partir(nueva) != [(str(base + i), t) for i, (_, t) in enumerate(montado)]:
            raise g.ErrorGhost("el texto no puede contener separadores de escena (***, ## o **1.**)")
        return salida, nueva

    def crear(self, d):
        titulo = extraer.limpio(d["titulo"])
        nombre = re.sub(r"[^\w-]+", "-", titulo.lower()).strip("-")
        if not nombre:
            raise g.ErrorGhost("la historia necesita un título")
        ghost, md = self.carpeta / f"{nombre}.ghost", self.carpeta / f"{nombre}.md"
        if ghost.exists() or md.exists():
            raise g.ErrorGhost(f"ya existe una historia llamada {nombre}")
        origen = self.ruta(d["word"], ".docx") if d.get("word") else None
        if origen:
            try:
                capitulos = extraer.desde_word(origen)[1]
            except ValueError as e:
                raise g.ErrorGhost(str(e)) from None
        else:
            capitulos = extraer.importar(d["texto"]) if d.get("texto", "").strip() else []
        prosa = extraer.a_manuscrito(titulo, capitulos)
        if [t for _, t in extraer.partir(prosa)] != [t.strip() for _, _, t in capitulos]:
            raise g.ErrorGhost("no he sabido partir ese texto en capítulos")
        escenas = "".join(self._cabecera(i, extraer.limpio(t) or f"Escena {i}", c, capitulos[i - 2][0] if i > 1 else None)
                          for i, (c, t, _) in enumerate(capitulos, 1))
        desde = f' desde "{origen.relative_to(ghost.parent).as_posix()}"' if origen else ""
        texto = f'historia "{titulo}"\nmanuscrito "{md.name}"{desde}\n{escenas}'
        g.leer(texto)
        md.write_text(prosa, encoding="utf-8")
        ghost.write_text(texto, encoding="utf-8")
        self._tras_guardar(ghost.name)
        return self.historia(ghost.name)

    # -- lectura con IA

    def _en_marcha(self):
        if self.tarea and self.tarea["estado"] == "leyendo":
            raise g.ErrorGhost("ya hay una lectura en marcha")
        extraer.comprobar_ia(extraer.MODELO)

    def releer(self, d):
        """Relee una sola escena y añade, por aprobar, lo que no estuviera anotado."""
        self._en_marcha()
        ruta = self.ruta(d["archivo"])
        h = g.leer(ruta.read_text(encoding="utf-8"))
        if not h.personajes:
            raise g.ErrorGhost("añade antes los personajes en Fichas")
        escena = dict(extraer.partir(anotaciones.limpiar(self._manuscrito(ruta, h)[1] or ""))).get(d["escena"])
        if not escena:
            raise g.ErrorGhost("esta escena no tiene texto")
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": 0, "archivo": d["archivo"],
                              "manuscrito": f"la escena {d['escena']}", "escena": d["escena"]}

        def trabajar():
            try:
                _, lineas, fuera = extraer.leer_escena(d["escena"], escena, h, extraer.MODELO, False)
                with self.turno:
                    texto = ruta.read_text(encoding="utf-8")
                    e = g.leer(texto).escenas.get(d["escena"])
                    todas = texto.splitlines()
                    a, b = self._tramo(todas, d["escena"])
                    nuevas = self._no_anotadas(lineas, todas[a + 1:b], e)
                    todas[b:b] = [f"  {l}  {MARCA}" for l in nuevas]
                    nuevo = "\n".join(todas) + "\n"
                    g.leer(nuevo)
                    self._guardar(d["archivo"], [(ruta, texto, nuevo)] if nuevas else [])
                tarea.update(estado="listo", descartes=fuera, nuevos=len(nuevas))
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea

    # -- preguntas al asistente: el modelo local consulta el grafo, sin cambiar nada

    def preguntar(self, d):
        """Empieza a contestar una pregunta sobre una historia o una saga. Va por su cuenta: mientras, se sigue
        escribiendo. La respuesta se recoge en /api/respuesta."""
        import asistente
        if self.pregunta and self.pregunta["estado"] == "pensando":
            raise g.ErrorGhost("ya hay una pregunta en marcha")
        archivo = d["archivo"]
        self.ruta(archivo, saga.EXTENSION if str(archivo).endswith(saga.EXTENSION) else ".ghost")
        texto = str(d.get("pregunta") or "").strip()
        if not texto:
            raise g.ErrorGhost("escribe una pregunta")
        self._en_marcha()
        p = self.pregunta = {"id": (self.pregunta or {}).get("id", 0) + 1, "estado": "pensando", "archivo": archivo,
                             "pasos": []}

        def contestar():
            try:
                a = asistente.Asistente(self, archivo, mundo=d.get("mundo") or None, avisa=p["pasos"].append,
                                        sigue=lambda: p["estado"] == "pensando", pensar=bool(d.get("pensar")))
                r = a.preguntar(texto, d.get("antes") or [])
                p.update(respuesta=r["texto"], trozos=a.trozos(r["texto"]), dudas=r["dudas"], estado="listo")
            except asistente.Parada:
                pass
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                p.update(error=str(e), estado="error")

        threading.Thread(target=contestar, daemon=True).start()
        return p

    def parar_pregunta(self, d):
        if self.pregunta and self.pregunta["estado"] == "pensando" and self.pregunta["id"] == d.get("id"):
            self.pregunta["estado"] = "parada"
        return self.pregunta or {}

    def relacionar(self, d):
        """Busca en todo el texto relaciones entre personajes y las deja por aprobar."""
        self._en_marcha()
        ruta = self.ruta(d["archivo"])
        h = g.leer(ruta.read_text(encoding="utf-8"))
        prosa = anotaciones.limpiar(self._manuscrito(ruta, h)[1] or "") or None
        if len(h.personajes) < 2 or not prosa or not extraer.partir(prosa):
            raise g.ErrorGhost("hacen falta al menos dos personajes y algo de texto")
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": 0, "archivo": d["archivo"],
                              "manuscrito": "las relaciones", "relaciones": True}

        def trabajar():
            try:
                lineas, fuera = extraer.buscar_relaciones(prosa, list(h.personajes), extraer.MODELO)
                with self.turno:
                    texto = ruta.read_text(encoding="utf-8")
                    clave = lambda a, t, b: (extraer._raiz(t), *sorted((a, b)))  # A con B = B con A
                    ya = {clave(a, t, b) for a, t, b, _ in g.leer(texto).relaciones}
                    nuevas = []
                    for l in lineas:
                        p = [x[0] for x in g.trocear(l)]
                        if clave(*p[1:4]) not in ya:
                            ya.add(clave(*p[1:4]))
                            nuevas.append(f"{l}  {MARCA}")
                    todas = texto.splitlines()
                    _, b = self._tramo(todas, None)
                    todas[b:b] = nuevas
                    nuevo = "\n".join(todas) + "\n"
                    g.leer(nuevo)
                    self._guardar(d["archivo"], [(ruta, texto, nuevo)] if nuevas else [])
                tarea.update(estado="listo", descartes=fuera, nuevos=len(nuevas))
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea

    def emociones(self, d):
        """Propone la emoción de cada personaje donde el autor aún no ha anotado ninguna."""
        self._en_marcha()
        ruta = self.ruta(d["archivo"])
        h = g.leer(ruta.read_text(encoding="utf-8"))
        textos = dict(extraer.partir(anotaciones.limpiar(self._manuscrito(ruta, h)[1] or "")))

        def faltan(h, e):
            hechas = {p for p, _, _, f in h.emociones if f.escena == e.id}
            return [p for p in dict.fromkeys(e.presentes) if p not in hechas]

        escenas = [(e.id, faltan(h, e)) for e in h.escenas.values() if e.id in textos and faltan(h, e)]
        if not escenas:
            raise g.ErrorGhost("no hay escenas con texto y personajes presentes sin emoción anotada")
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": len(escenas), "archivo": d["archivo"],
                              "manuscrito": "las emociones", "emociones": True}

        def trabajar():
            try:
                hallado, fuera = {}, []
                for i, (ident, quienes) in enumerate(escenas):
                    tarea["hecho"] = i
                    presentes = list(dict.fromkeys(h.escenas[ident].presentes))
                    hallado[ident], x = extraer.buscar_emociones(textos[ident], presentes, extraer.MODELO)
                    fuera += x
                with self.turno:
                    texto = ruta.read_text(encoding="utf-8")
                    actual, todas, nuevos = g.leer(texto), texto.splitlines(), 0
                    for ident, lineas in hallado.items():
                        if ident not in actual.escenas:
                            continue
                        pendientes = faltan(actual, actual.escenas[ident])
                        for l in lineas:
                            if g.trocear(l)[1][0] in pendientes:
                                _, b = self._tramo(todas, ident)
                                todas.insert(b, f"  {l}  {MARCA}")
                                nuevos += 1
                    nuevo = "\n".join(todas) + "\n"
                    g.leer(nuevo)
                    self._guardar(d["archivo"], [(ruta, texto, nuevo)] if nuevos else [])
                tarea.update(estado="listo", descartes=fuera, nuevos=nuevos)
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea

    def trama(self, d):
        """Propone hilos, objetos, heridas y muertes que el autor no haya anotado."""
        self._en_marcha()
        ruta = self.ruta(d["archivo"])
        h = g.leer(ruta.read_text(encoding="utf-8"))
        escenas = [(i, t) for i, t in extraer.partir(anotaciones.limpiar(self._manuscrito(ruta, h)[1] or "")) if i in h.escenas]
        if not escenas or not h.personajes:
            raise g.ErrorGhost("hacen falta personajes en Fichas y escenas con texto")
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": 3 * len(escenas) + 1, "archivo": d["archivo"],
                              "manuscrito": "la trama", "trama": True}

        def trabajar():
            try:
                fichas, hechos, fuera = extraer.buscar_trama(
                    escenas, list(h.personajes), list(h.lugares), extraer.MODELO,
                    lambda i, t: tarea.update(hecho=i - 1, total=t))
                with self.turno:
                    texto = ruta.read_text(encoding="utf-8")
                    nuevo, nuevos = self._sumar_trama(texto, fichas, hechos)
                    self._guardar(d["archivo"], [(ruta, texto, nuevo)] if nuevos else [])
                tarea.update(estado="listo", descartes=fuera, nuevos=nuevos)
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea

    # Las sugerencias no son hechos: se guardan aparte y no tocan la historia.

    def _cajon(self, nombre):
        return self._historial(nombre).with_name(self._historial(nombre).name + ".futuros.json")

    def _futuros(self, nombre, orden=(), prosa=None):
        """{escena: {plazos, vieja}}: lo sugerido tras cada escena, y si el texto ha cambiado desde entonces."""
        try:
            todo = json.loads(self._cajon(nombre).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if prosa is None:
            return todo
        for x in todo.values():
            for o in [o for lista in x["plazos"].values() for o in lista]:
                o["hechos"] = [{"texto": l, "frase": frase([p[0] for p in g.trocear(l)])} for l in o.get("hechos", [])]
        return {i: {"plazos": x["plazos"], "vieja": x["huella"] != self._huella(orden, prosa, i)}
                for i, x in todo.items() if i in orden}

    @staticmethod
    def _huella(orden, prosa, escena):
        leido = [prosa.get(i) for i in orden[:orden.index(escena) + 1]]
        return hashlib.sha256(json.dumps(leido).encode()).hexdigest()

    def futuros(self, d):
        """Sugiere qué podría pasar después de una escena, a corto, medio y largo plazo."""
        self._en_marcha()
        ruta = self.ruta(d["archivo"])
        n = self._nucleo(self._todo(ruta)[0])
        h, orden, escena = n.h, n.orden(), d["escena"]
        g.conocido(escena, h.escenas, "escena")
        prosa = dict(extraer.partir(anotaciones.limpiar(self._manuscrito(ruta, h)[1] or "")))
        leidas = [(i, prosa[i]) for i in orden[:orden.index(escena) + 1] if prosa.get(i)]
        if not leidas or not h.personajes:
            raise g.ErrorGhost("hacen falta personajes en Fichas y texto hasta esa escena")
        momento, dice = n.momentos[orden.index(escena) + 1], {"causa": "pasa", "puede": "puede pasar", "impide": "no puede pasar"}
        mundo = [f"si {' y '.join(h.posibles[c] for c in cs)}, {dice[e]}: {h.posibles[s]}" for cs, e, s, _, _ in h.reglas]
        toca = [h.posibles[p["suceso"]] for p in momento["predicciones"] if p["seguro"]]
        mundo = ("REGLAS DE ESTE MUNDO: " + "; ".join(mundo) if mundo else "") + \
            ("\nSEGÚN LAS REGLAS, DEBE PASAR: " + "; ".join(toca) if toca else "")
        huella = self._huella(orden, prosa, escena)
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": 4, "archivo": d["archivo"],
                              "manuscrito": "la historia", "futuros": escena}

        def trabajar():
            try:
                plazos, fuera = extraer.buscar_futuros(h, leidas, extraer.MODELO, mundo,
                                                       lambda i, t: tarea.update(hecho=i - 1, total=t))
                with self.turno:
                    todo = self._futuros(d["archivo"])
                    todo[escena] = {"plazos": plazos, "huella": huella}
                    self._guardar_futuros(d["archivo"], todo)
                tarea.update(estado="listo", descartes=fuera, nuevos=sum(map(len, plazos.values())))
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea

    def _guardar_futuros(self, nombre, todo):
        self._cajon(nombre).parent.mkdir(parents=True, exist_ok=True)
        escribir(self._cajon(nombre), json.dumps(todo, ensure_ascii=False))

    # -- el flujo de las escenas y los caminos posibles (flujo.py)

    def flujo(self, nombre):
        """Las escenas y lo que las une, con las ideas que ya haya dado la IA. Los caminos se piden escena a escena."""
        texto, _, md = self._todo(self.ruta(nombre))
        n = self._nucleo(texto)
        prosa = dict(extraer.partir(anotaciones.limpiar(md))) if md and n.libro.manuscrito else {}
        ids = flujo.lectura(n)
        return {**flujo.flujo(n, self._resueltos(nombre, texto, n)), "orden": ids,
                "ia": flujo.de_ia(self._futuros(nombre, n.orden(), prosa), ids)}

    def caminos(self, nombre, escena):
        texto = self._todo(self.ruta(nombre))[0]
        if self.memoria_caminos[0] != (nombre, texto):
            self.memoria_caminos = ((nombre, texto), {})
        hechos = self.memoria_caminos[1]
        if escena not in hechos:
            n = self._nucleo(texto)
            g.conocido(escena, n.libro.escenas, "escena")
            hechos[escena] = flujo.caminos(n, texto, escena, self._grafo(nombre))
        return hechos[escena]

    def camino(self, d):
        """Sigue un camino: «probar» lo escribe en un borrador aparte; «apuntar» lo deja como pendiente en su escena."""
        nombre, escena = d["archivo"], d["escena"]
        ruta = self.ruta(nombre)
        c = next((c for c in self.caminos(nombre, escena) if c["id"] == d["id"]), None)
        if c is None:
            raise g.ErrorGhost("la historia ha cambiado y ese camino ya no está; vuelve a mirarlo")
        if d["accion"] == "apuntar":
            quita, pone = [], ["pendiente " + extraer.nombre(c["texto"].replace('"', "'"))]
        elif d["accion"] == "probar":
            quita, pone = c["lineas"], c["pone"]
        else:
            raise g.ErrorGhost("acción desconocida")
        ghost = ruta.read_text(encoding="utf-8")
        camino_md = self._md_de(ruta, ghost)
        md = camino_md.read_text(encoding="utf-8") if camino_md else None
        nuevo, nuevo_md = self._con_hechos(ghost, md, escena, quita, pone)
        g.leer(anotaciones.combinar(nuevo, nuevo_md or "")[0])  # si no se puede leer, no se guarda ni se abre el borrador
        titulo = None
        if d["accion"] == "probar":
            base = re.sub(r"[^\w ,.-]|_", "", c["texto"])
            base = textwrap.shorten(base, 56, placeholder="").strip(" .,-")
            hay = {b["titulo"] for b in self.versiones.estado(nombre)["borradores"]}
            titulo = next(t for t in [base, *(f"{base} {k}" for k in range(2, 999))] if t not in hay)
            self.versiones.crear_borrador(nombre, titulo)
        self._guardar(nombre, [(ruta, ghost, nuevo), (camino_md, md, nuevo_md)])
        return {"historia": self.historia(nombre), "borrador": titulo}

    def _con_hechos(self, ghost, md, escena, quita, pone):
        """(.ghost, texto) sin esas líneas del conjunto y con esos hechos en la escena, estén donde estén anotados."""
        lineas, _origen = ghost.splitlines(), anotaciones.combinar(ghost, md or "")[1]
        texto = (md or "").split("\n")
        for i in sorted(quita, reverse=True):  # de atrás adelante, para que las demás posiciones sigan valiendo
            if i in _origen:
                l, a, b = _origen[i]
                texto[l - 1] = texto[l - 1][:a] + texto[l - 1][b:]
            else:
                del lineas[i - 1]
        nuevo_md = None if md is None else "\n".join(texto)
        if pone and re.search(rf'(?m)^\s*escena\s+"?{re.escape(escena)}(?!\w)', ghost):
            _, b = self._tramo(lineas, escena)
            lineas[b:b] = ["  " + una_linea(p) for p in pone]
        elif pone:  # la escena solo está en el texto: se anota allí, al final de la escena
            fin = next(b for i, _, b in extraer.tramos(nuevo_md) if i == escena)
            corte = len(nuevo_md[:fin].rstrip())
            nuevo_md = nuevo_md[:corte] + "\n\n" + "\n".join(":: " + una_linea(p) for p in pone) + nuevo_md[corte:]
        return "\n".join(lineas).rstrip() + "\n", nuevo_md

    def descartar(self, d):
        """Quita una sugerencia y reparte su peso entre las demás de su plazo."""
        self.ruta(d["archivo"])
        todo = self._futuros(d["archivo"])
        plazos = todo.get(d["escena"], {}).get("plazos", {})
        quedan = [x for x in plazos.get(d["plazo"], []) if x["que"] != d["que"]]
        suma = sum(x["peso"] for x in quedan) or 1
        plazos[d["plazo"]] = [{**x, "peso": x["peso"] / suma} for x in quedan]
        self._guardar_futuros(d["archivo"], todo)
        return self.historia(d["archivo"])

    def ensayar(self, d):
        """Qué avisos nuevos daría el motor si esos hechos ocurrieran ahí. No guarda nada."""
        ruta = self.ruta(d["archivo"])
        # con las anotaciones del texto, salvo para una escena nueva: renumerar rompería sus «sigue»
        lineas = (self._todo(ruta)[0] if d.get("escena") else ruta.read_text(encoding="utf-8")).splitlines()

        def avisos(hechos):
            copia = list(lineas)
            if d.get("escena"):
                _, b = self._tramo(copia, d["escena"])
                copia[b:b] = ["  " + una_linea(l) for l in hechos]
            else:
                copia, _ = self._organizar(copia, None, {"accion": "escena", "titulo": "Idea", "texto": "",
                                                         "despues_de": d["despues_de"], "hechos": hechos})
            # sin fecha, se supone que las escenas pasan en el orden del libro: si no, un muerto podría reaparecer
            h, ids = g.leer("\n".join(copia)), []
            for e in list(h.escenas.values()):
                if ids and not e.cuando and not e.tras:
                    _, b = self._tramo(copia, e.id)
                    copia.insert(b, f"  tras {extraer.nombre(ids[-1])}")
                ids.append(e.id)
            n = self._nucleo("\n".join(copia) + "\n")
            return ([c.regla.motivo for c in n.conflictos], [t for t, _ in n.sin_explicar], [t for t, _ in n.abiertos])

        antes, despues = avisos([]), avisos(d["hechos"])
        choca, duda, abre = ([t for t in b if t not in a] for a, b in zip(antes, despues))
        hilos = lambda x: {t.split("»")[0] for t in x[2] if t.startswith("El hilo")}
        return {"choca": choca, "duda": duda, "abre": [t for t in abre if t.split("»")[0] not in hilos(antes)],
                "cierra": [t.split("«")[1] for t in sorted(hilos(antes) - hilos(despues))]}

    def _sumar_trama(self, texto, fichas, hechos):
        """Añade lo propuesto sin repetir lo anotado y con los nombres que ya usa el autor."""
        h, todas, nuevos, alias = g.leer(texto), texto.splitlines(), 0, {}
        cabeza = []
        for l in fichas:
            verbo, propio, *resto = [p[0] for p in g.trocear(l)]
            if verbo == "hilo":
                ya = next((n for n, t in h.hilos.items() if extraer.parecidas(t, resto[0])), None)
            else:
                ya = next((n for n in h.objetos if extraer._nucleo(n) == extraer._nucleo(propio)), None)
            if ya:
                alias[verbo, propio] = ya if verbo == "objeto" else None  # un hilo del autor no se toca
                continue
            libre, n = propio, 2
            while libre in (h.hilos if verbo == "hilo" else h.objetos):
                libre, n = f"{propio}{n}", n + 1
            alias[verbo, propio] = libre
            cabeza.append(f"{verbo} {extraer.nombre(libre)}" + (f' "{resto[0]}"' if resto else "") + f"  {MARCA}")
        muertos = {a[0] for v, a, _, _ in h.sucesos if v == "muere"}
        dichos = {(p, g.llano(c), g.llano(v)) for _, p, c, v, _ in h.datos}
        for ident, lineas in hechos.items():
            if ident not in h.escenas:
                continue
            aqui = [(v, a) for v, a, _, f in h.sucesos if f.escena == ident]
            for l in lineas:
                hecho, _, cita = l.partition(" | ")
                hecho, _, razon = hecho.partition(" porque ")
                verbo, *a = [p[0] for p in g.trocear(hecho)]
                if verbo == "dato":  # con decirlo una vez basta; si otra escena dice otra cosa, interesa verlo
                    clave = (a[0], g.llano(a[1]), g.llano(a[2]))
                    if clave not in dichos:
                        dichos.add(clave)
                        _, b = self._tramo(todas, ident)
                        todas.insert(b, f"  {l}  {MARCA}")
                        nuevos += 1
                    continue
                clase, i = ("hilo", 0) if verbo in ("abre", "cierra") else \
                    ("objeto", 0 if verbo in ("muestra", "destruye") else 1)
                if verbo not in ("muere", "sufre"):
                    a[i] = alias.get((clase, a[i]), a[i])
                    if a[i] is None:
                        continue
                if verbo == "muere" and a[0] in muertos or (verbo, a) in aqui or \
                        verbo == "sufre" and any(v == "sufre" and x[0] == a[0] for v, x in aqui) or \
                        verbo == "muestra" and any(a[0] in x for _, x in aqui):
                    continue
                escrito = [f'"{x}"' if verbo == "sufre" and j == 1 else "a" if verbo == "da" and j == 2 else extraer.nombre(x)
                           for j, x in enumerate(a)]
                _, b = self._tramo(todas, ident)
                todas.insert(b, f"  {verbo} {' '.join(escrito)}{f' porque {razon}' if razon else ''} | {cita}  {MARCA}")
                nuevos += 1
        _, b = self._tramo(todas, None)
        todas[b:b] = cabeza
        nuevo = "\n".join(todas) + "\n"
        g.leer(nuevo)
        return nuevo, nuevos + len(cabeza)

    def word(self, nombre):
        ruta = self.ruta(nombre)
        h = g.leer(ruta.read_text(encoding="utf-8"))
        prosa = anotaciones.limpiar(self._manuscrito(ruta, h)[1] or "")
        if not prosa:
            raise g.ErrorGhost("esta historia no tiene manuscrito")
        return exportar.a_word(prosa, h.titulo)

    def epub(self, nombre, autor=""):
        """El libro electrónico. Devuelve (bytes, cuántas imágenes no se pudieron meter)."""
        ruta = self.ruta(nombre)
        h = g.leer(ruta.read_text(encoding="utf-8"))
        texto = self._manuscrito(ruta, h)[1]
        if not texto or not anotaciones.limpiar(texto).strip():
            raise g.ErrorGhost("esta historia no tiene manuscrito")

        def imagen(src):  # las del Markdown viven en la carpeta «imagenes» de las historias
            src = re.sub(r"^(\./|/)", "", src)
            hay = self.leer_imagen(src[len("imagenes/"):]) if src.startswith("imagenes/") else None
            return hay[0] if hay else None

        try:
            datos, faltan = exportar.a_epub(texto, h.titulo, autor, imagen)
        except ValueError as e:
            raise g.ErrorGhost(str(e))
        return datos, len(faltan)

    @staticmethod
    def _no_anotadas(lineas, actuales, e):
        hecho = lambda l: " ".join(p[0] for p in g.trocear(l.split(" | ")[0])).removesuffix(MARCA).strip()
        ya, salida = {hecho(l) for l in actuales}, []
        for l in lineas:
            verbo = l.split()[0]
            if verbo == "presentes":
                faltan = [p[0] for p in g.trocear(l)[1:] if p[0] not in e.presentes]
                if faltan:
                    salida.append("presentes " + ", ".join(map(extraer.nombre, faltan)))
            elif hecho(l) not in ya and not (verbo == "en" and e.lugar) \
                    and not (verbo == "cuando" and (e.cuando or e.sin_anio)):
                salida.append(l)
        return salida

    def proponer(self, d):
        self._en_marcha()
        ruta = self.ruta(d["manuscrito"], ".md")
        base = self.ruta(d["base"]) if d.get("base") else None
        destino = ruta.with_suffix(".propuesta.ghost")
        if destino.exists():
            raise g.ErrorGhost(f"{destino.name} ya existe; ábrelo o renómbralo antes de repetir")
        tarea = self.tarea = {"estado": "leyendo", "hecho": 0, "total": 0, "manuscrito": d["manuscrito"]}

        def trabajar():
            try:
                final, fuera = extraer.proponer(ruta, base, extraer.MODELO, False,
                                                lambda i, t: tarea.update(hecho=i - 1, total=t))
                with destino.open("x", encoding="utf-8") as f:
                    f.write(final)
                tarea.update(estado="listo", descartes=fuera,
                             archivo=str(destino.relative_to(self.carpeta)))
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=trabajar, daemon=True).start()
        return tarea


def servidor(carpeta, puerto):
    taller = Taller(carpeta)

    class Atender(BaseHTTPRequestHandler):
        def responder(self, codigo, cuerpo, tipo="application/json", descarga=None, extra=None):
            datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", tipo if descarga or tipo.startswith("image/") else tipo + "; charset=utf-8")
            if descarga:
                self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(descarga)}")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(datos)

        def propio(self):
            """Rechaza peticiones que otra página web intente colar."""
            p = self.server.server_address[1]
            sitios = {f"127.0.0.1:{p}", f"localhost:{p}"}
            origen = self.headers.get("Origin")
            return self.headers.get("Host") in sitios and \
                (origen is None or origen.removeprefix("http://") in sitios)

        def atender(self, hacer, tipo="application/json", descarga=None):
            if not self.propio():
                return self.responder(403, {"error": "petición no permitida"})
            try:
                with taller.turno:
                    r = hacer()
                self.responder(200, r, tipo, descarga)
            except (g.ErrorGhost, grafo.ErrorGrafo, versiones.ErrorVersiones, OSError, KeyError, TypeError,
                    ValueError) as e:
                self.responder(400, {"error": str(e)})

        def do_GET(self):
            taller.visto = time.monotonic()
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if u.path == "/" and self.propio():
                return self.responder(200, (AQUI / "interfaz.html").read_bytes(), "text/html")
            if u.path in ("/icono.svg", "/icono-pequeno.svg") and self.propio():
                return self.responder(200, (AQUI / u.path[1:]).read_bytes(), "image/svg+xml")
            rutas = {"/api/archivos": taller.archivos,
                     "/api/historia": lambda: taller.historia(q["archivo"]),
                     "/api/estado": lambda: taller.estado(q["archivo"], q["escena"]),
                     "/api/editor": lambda: taller.editor(q["archivo"]),
                     "/api/senales": lambda: taller.senales(q["archivo"]),
                     "/api/respuesta": lambda: taller.pregunta or {},
                     "/api/versiones": lambda: taller.lista_versiones(q["archivo"]),
                     "/api/comparar": lambda: taller.comparar_versiones(q["archivo"], q["viejo"], q.get("nuevo")),
                     "/api/flujo": lambda: taller.flujo(q["archivo"]),
                     "/api/caminos": lambda: taller.caminos(q["archivo"], q["escena"]),
                     "/api/grafo": lambda: taller.grafo(q), "/api/grafo_buscar": lambda: taller.grafo_buscar(q)}
            if u.path.startswith("/imagenes/") and self.propio():
                hay = taller.leer_imagen(unquote(u.path[len("/imagenes/"):]))
                return self.responder(200, hay[0], hay[1]) if hay else self.responder(404, {"error": "no existe"})
            if u.path == "/api/word":
                return self.atender(lambda: taller.word(q["archivo"]), WORD, Path(q.get("archivo", "")).stem + ".docx")
            if u.path == "/api/grafo_exportar":
                formato = q.get("formato", "")
                nombre = f"{Path(q.get('archivo', '')).stem}-{q.get('vista') or 'historia'}.{grafo.EXTENSION.get(formato, 'txt')}"
                tipos = {"json": "application/json", "jsonld": "application/ld+json", "graphml": "application/xml"}
                return self.atender(lambda: taller.grafo_exportar(q), tipos.get(formato, "text/plain"), nombre)
            if u.path == "/api/epub":
                if not self.propio():
                    return self.responder(403, {"error": "petición no permitida"})
                try:
                    with taller.turno:
                        datos, faltan = taller.epub(q["archivo"], q.get("autor", ""))
                except (g.ErrorGhost, KeyError, OSError, ValueError) as e:
                    return self.responder(400, {"error": str(e)})
                return self.responder(200, datos, exportar.EPUB, Path(q["archivo"]).stem + ".epub",
                                      {"X-Imagenes-Fuera": str(faltan)})
            if u.path not in rutas:
                return self.responder(404, {"error": "no existe"})
            self.atender(rutas[u.path])

        def do_POST(self):
            rutas = {"/api/cambiar": taller.cambiar, "/api/proponer": taller.proponer,
                     "/api/releer": taller.releer, "/api/relacionar": taller.relacionar,
                     "/api/emociones": taller.emociones, "/api/trama": taller.trama,
                     "/api/futuros": taller.futuros, "/api/descartar": taller.descartar, "/api/ensayar": taller.ensayar, "/api/crear": taller.crear,
                     "/api/abrir_word": taller.abrir_word, "/api/comprobar": taller.comprobar,
                     "/api/estado_en": taller.estado_en, "/api/guardar": taller.guardar,
                     "/api/revisar": taller.revisar, "/api/descartar": taller.descartar,
                     "/api/imagen": taller.imagen, "/api/nueva_saga": taller.nueva_saga,
                     "/api/cambiar_saga": taller.cambiar_saga, "/api/visto": taller.dar_por_visto,
                     "/api/preguntar": taller.preguntar, "/api/parar_pregunta": taller.parar_pregunta,
                     "/api/version": taller.version, "/api/volver": taller.volver,
                     "/api/camino": taller.camino, "/api/borrador": taller.borrador, "/api/copia": taller.copia, "/api/copiar": taller.copiar,
                     "/api/recuperables": taller.recuperables, "/api/recuperar": taller.recuperar,
                     "/api/instalar_git": taller.instalar_git}
            if self.path not in rutas or self.headers.get("Content-Type") != "application/json":
                return self.responder(404, {"error": "no existe"})
            cuerpo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.atender(lambda: rutas[self.path](json.loads(cuerpo)))

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", puerto), Atender)
    s.taller = taller
    return s


def cerrar_sin_pagina(s, espera=300, paso=15):
    """Si nadie tiene la página abierta durante `espera` segundos y no hay una lectura en marcha, se cierra."""
    def vigilar():
        while True:
            time.sleep(paso)
            t = s.taller
            ocupado = t.tarea and t.tarea["estado"] == "leyendo" or t.pregunta and t.pregunta["estado"] == "pensando"
            if time.monotonic() - t.visto > espera and not ocupado:
                return s.shutdown()
    threading.Thread(target=vigilar, daemon=True).start()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="interfaz")
    ap.add_argument("carpeta", nargs="?", default=".")
    ap.add_argument("--puerto", type=int, default=8420)
    ap.add_argument("--cerrar-solo", action="store_true", help="cerrarse cuando nadie tenga la página abierta")
    a = ap.parse_args()
    s = servidor(a.carpeta, a.puerto)
    if a.cerrar_solo:
        cerrar_sin_pagina(s)
    print(f"Ghostwriter en http://localhost:{a.puerto}  (Ctrl+C para cerrar)", flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
