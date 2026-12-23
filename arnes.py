#!/usr/bin/env python3
"""El arnés: lo que usa un modelo para escribir una novela con Ghostwriter.

El núcleo hace de Lean. El modelo declara el mundo y el plan del libro, escribe cada escena con sus anotaciones, y el
núcleo le contesta: qué choca, qué queda sin explicar y qué le falta por contar. Lo mismo que ve una persona en la app.

    python arnes.py CARPETA guia
    python arnes.py CARPETA nuevo PROYECTO "Título"
    python arnes.py CARPETA declarar PROYECTO < teoria.ghost
    python arnes.py CARPETA escribir PROYECTO ESCENA [--ensayo] < escena.md
    python arnes.py CARPETA comprobar PROYECTO
    python arnes.py CARPETA leer PROYECTO [ESCENA] [--anotado]
    python arnes.py CARPETA estado PROYECTO ESCENA [--cuando="2024-11-22 20:00"]
    python arnes.py CARPETA teoria PROYECTO
    python arnes.py CARPETA revisar PROYECTO [ESCENA] [--sin-ia]
    python arnes.py CARPETA descartar PROYECTO ID MOTIVO…
    python arnes.py CARPETA deshacer PROYECTO
    python arnes.py CARPETA grafo PROYECTO [escena:8 | personaje:Clara | capa:tiempo…] [--desde=2004] [--hasta=2010]
    python arnes.py CARPETA buscar PROYECTO NOMBRE
    python arnes.py CARPETA impacto PROYECTO escena:8
    python arnes.py CARPETA cambios PROYECTO [VERSION]
    python arnes.py CARPETA saga SAGA
    python arnes.py CARPETA mcp                   # servidor MCP por la entrada y salida estándar

Todo contesta en JSON. Un proyecto son dos archivos de la carpeta: PROYECTO.ghost (la teoría y el plan) y PROYECTO.md
(el texto con sus anotaciones). Se abren también en la app, y su «Deshacer» deshace lo que haga el modelo.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import anotaciones
import estilo
import extraer
import grafo
import ghostwriter as g
import interfaz
import revision
import saga

AQUI = Path(__file__).resolve().parent
NOMBRE = re.compile(r"[\w-]+")
# Lo que la prosa de una escena no puede llevar: lo pone el arnés al montar el libro.
ESTRUCTURA = re.compile(r"(?m)^(?:#|\*\*\d+\.\*\*|[ \t]*(?:\*[ \t]*){3,}$|[ \t]*-{3,}[ \t]*$)")
BLOQUEAN = ("contradiccion", "sin_explicar", "sin_resolver", "cita")


class Arnes:
    def __init__(self, carpeta):
        self.carpeta = Path(carpeta).resolve()
        self.taller = interfaz.Taller(self.carpeta)

    # -- archivos

    def _rutas(self, proyecto):
        if not isinstance(proyecto, str) or not NOMBRE.fullmatch(proyecto):
            raise g.ErrorGhost("el proyecto se nombra con letras, números, «-» o «_»")
        return self.carpeta / f"{proyecto}.ghost", self.carpeta / f"{proyecto}.md"

    def _abrir(self, proyecto):
        rg, rm = self._rutas(proyecto)
        if not rg.is_file():
            raise g.ErrorGhost(f"no existe el proyecto {proyecto}: créalo con «nuevo»")
        return rg, rm, rg.read_text(encoding="utf-8"), rm.read_text(encoding="utf-8") if rm.is_file() else ""

    @staticmethod
    def _prosas(md):
        """{escena: prosa con anotaciones}, tal como está en el texto."""
        return {i: md[a:b] for i, a, b in extraer.tramos(md) if i} if extraer.numerado(md) else {}

    @staticmethod
    def _montar(h, prosas):
        """El texto entero, en el orden del plan: un ## por capítulo y **N.** delante de cada escena escrita."""
        partes, previo = [f"# {h.titulo}"], None
        for e in h.escenas.values():
            if e.id not in prosas:
                continue
            if e.capitulo and e.capitulo != previo:
                partes.append(f"## {e.capitulo}")
                previo = e.capitulo
            partes.append(f"**{e.id}.** {Arnes._ordenar(prosas[e.id])}")
        return "\n\n".join(partes) + "\n"

    @staticmethod
    def _ordenar(prosa):
        """Las líneas «::» del principio pasan al final: valen para toda la escena, y pegadas al número de la escena
        dejarían de ser anotaciones."""
        lineas = prosa.strip().split("\n")
        n = 0
        while n < len(lineas) and (lineas[n].lstrip().startswith("::") or not lineas[n].strip()):
            n += 1
        cabeza = [l.strip() for l in lineas[:n] if l.strip()]
        cuerpo = "\n".join(lineas[n:]).strip()
        return "\n".join(([cuerpo] if cuerpo else [""]) + cabeza)

    def _guardar(self, proyecto, cambios):
        self.taller._guardar(f"{proyecto}.ghost", cambios)

    # -- el núcleo

    def _otros_libros(self, proyecto):
        """Las señales entre los libros de sus sagas: a qué libros afecta lo que cambia este, y qué le afecta de ellos."""
        s = self.taller.senales(f"{proyecto}.ghost")
        libro = lambda x: f"libro {x['numero']}, «{x['titulo']}»"
        salida = {}
        if s["provocadas"]:
            salida["afecta_a"] = [{"que": x["tipo"], "a": [libro(y) for y in x["para"]], "motivo": x["texto"],
                                   "acaba_de_pasar": x["id"] in s["nuevas"]} for x in s["provocadas"]]
        if s["recibidas"]:
            salida["le_afecta"] = [{"que": x["tipo"], "de": [libro(y) for y in x["de"]],
                                    "motivos": [{"motivo": c["texto"], "escenas": c["escenas"]} for c in x["cosas"]]}
                                   for x in s["recibidas"]]
        return {"otros_libros": salida} if salida else {}

    def _probar(self, ghost, md):
        """(núcleo, origen de cada anotación) o un error que dice dónde está: en la teoría o en el texto de una escena."""
        texto, origen = anotaciones.combinar(ghost, md)
        try:
            return self.taller._nucleo(texto), origen
        except g.ErrorGhost as e:
            raise g.ErrorGhost(json.dumps(self._donde(str(e), ghost, md, origen), ensure_ascii=False)) from None

    @staticmethod
    def _donde(mensaje, ghost, md, origen):
        m = re.match(r"línea (\d+): (.*)", mensaje, re.S)
        if not m:
            return {"error": mensaje}
        n, motivo = int(m[1]), m[2]
        if n in origen:  # una anotación del texto
            linea, desde, hasta = origen[n]
            inicio = sum(len(l) + 1 for l in md.split("\n")[:linea - 1])
            escena, primera = None, 1
            for i, a, _ in extraer.tramos(md):
                if md.rfind("\n", 0, a) + 1 <= inicio:
                    escena, primera = i, md.count("\n", 0, a) + 1
            fila = md.split("\n")[linea - 1]
            return {"error": motivo, "donde": "texto", "escena": escena, "linea_en_escena": linea - primera + 1,
                    "anotacion": fila[desde:hasta]}
        lineas = ghost.split("\n")
        if n <= len(lineas):
            return {"error": motivo, "donde": "teoria", "linea": n, "texto": lineas[n - 1].strip()}
        return {"error": motivo, "donde": "texto"}

    @staticmethod
    def _hecho(f, origen):
        d = {"escena": f.escena, "hecho": f.texto, "donde": "texto" if f.linea in origen else "teoria"}
        if f.cita:
            d["cita"] = f.cita
        if f.linea not in origen:
            d["linea"] = f.linea
        return d

    def _resueltos(self, proyecto, n, ghost, md):
        """Si el libro es de una saga, lo que a solas no se explica y los demás libros sí."""
        return self.taller._resueltos(f"{proyecto}.ghost", anotaciones.combinar(ghost, md)[0], n)

    def _avisos(self, n, origen, resueltos=()):
        hechos = lambda fs: [self._hecho(f, origen) for f in fs]
        salida = [{"clase": "contradiccion", "tipo": c.regla.tipo, "motivo": c.regla.motivo,
                   "pista": c.regla.pista or "corrige uno de los hechos", "hechos": hechos(c.hechos)}
                  for c in n.conflictos]
        salida += [{"clase": "sin_explicar", "motivo": t, "hechos": hechos([f])} for t, f in n.sin_explicar
                   if t not in resueltos]
        salida += [{"clase": "sin_resolver", "motivo": "Z3 no pudo decidir: " + r.motivo, "hechos": hechos(r.hechos)}
                   for r in n.sin_resolver]
        if n.h.manuscrito:
            salida += [{"clase": "cita", "motivo": "esta cita no está en el texto", "hechos": hechos([f])}
                       for f in g.citas_perdidas(n.h, self.carpeta) if f.linea not in origen]
        return salida

    @staticmethod
    def _pendiente(n, resueltos=()):
        return ([{"clase": "plan", "escena": e, "falta": t} for e, t, _ in n.por_escribir] +
                [{"clase": "abierto", "motivo": t, "escena": f.escena} for t, f in n.abiertos if t not in resueltos] +
                [{"clase": "pendiente", "motivo": t} for t, _ in n.h.pendientes])

    @staticmethod
    def _pistas(n, ident, prosa, origen):
        """Avisos baratos, sin IA, de lo que el núcleo no puede ver: lo que no se anota no se comprueba."""
        e, h, salida = n.h.escenas[ident], n.h, []
        falta = [x for x, v in (("cuando", e.cuando or e.sin_anio or e.dia or e.tras), ("en", e.lugar),
                                ("presentes", e.presentes)) if not v]
        if falta:
            salida.append(f"Sin anotar: {', '.join(falta)}. Lo que no se anota, el núcleo no lo comprueba.")
        limpio = anotaciones.limpiar(prosa)
        veces = lambda p, t: len(re.findall(rf"(?<!\w){re.escape(p)}(?!\w)", t))
        nombrados = [p for p in h.personajes if veces(p, limpio)]
        if e.presentes:
            # Solo cuenta la narración: en los diálogos se habla de quien no está. Y una sola mención suele ser eso.
            narra = Arnes._narracion(limpio)
            muertos = {p for p, edad, _, _ in n.estado(ident) if edad.startswith("murió")}
            fuera = [p for p in nombrados if p not in e.presentes and p not in muertos and veces(p, narra) >= 2]
            if fuera:
                salida.append(f"La narración nombra varias veces a {', '.join(fuera)}, que no está entre los presentes: "
                              "si está en la escena, añádelo; si solo se habla de él, está bien.")
            mudos = [p for p in dict.fromkeys(e.presentes) if p not in nombrados]
            if mudos:
                salida.append(f"{', '.join(mudos)} está entre los presentes, pero el texto no lo nombra.")
        elif nombrados:
            salida.append(f"El texto nombra a {', '.join(nombrados)}; anota quién está con «presentes».")
        teoria = [f.texto for _, _, f in e.lineas if f.linea not in origen]
        if teoria:
            salida.append("Afirmado en la teoría y no en el texto: " + "; ".join(teoria) +
                          ". Pásalo al texto, pegado a la frase que lo cuenta, o déjalo como «debe».")
        return salida

    @staticmethod
    def _narracion(texto):
        """El texto sin lo que dicen los personajes: ni las réplicas tras la raya ni lo que va entre comillas. Quedan
        los incisos del narrador («—dijo Marcos—»)."""
        partes = []
        for linea in texto.split("\n"):
            if linea.lstrip().startswith("—"):
                linea = " ".join(linea.lstrip()[1:].split("—")[1::2])
            partes.append(re.sub(r"«[^»]*»|“[^”]*”", " ", linea))
        return "\n".join(partes)

    @staticmethod
    def _renumerar(teoria, prosas, viejo):
        """Las escenas se numeran 1, 2, 3… en el orden del plan, y el texto sigue a su escena. Así se mete una escena
        en medio (con cualquier nombre: «4b») o se mueve un bloque sin renumerar nada a mano.
        Devuelve (teoría, prosas, {viejo: nuevo}) o un error si parece renumerada a mano."""
        h = g.leer(teoria)
        mapa = {i: str(n) for n, i in enumerate(h.escenas, 1)}
        titulos = {i: e.titulo for i, e in h.escenas.items()}
        for i in prosas:  # «4» ya escrita con otro título, y su título ahora en otra escena: lo han renumerado a mano
            antes = viejo.get(i)
            otra = next((j for j, t in titulos.items() if t == antes and j != i), None)
            if antes and i in titulos and titulos[i] != antes and otra:
                raise g.ErrorGhost(f"la escena {i} («{antes}») ya tiene texto, y en el plan nuevo ese título es la "
                                   f"{otra}. No renumeres a mano: deja a cada escena su número y llama como quieras a "
                                   "la nueva («4b»); el arnés renumera y mueve el texto.")
        cambios = {a: b for a, b in mapa.items() if a != b}
        if not cambios:
            return teoria, prosas, {}
        def num(m):
            return m[1] + mapa.get(m[2], m[2])
        lineas = []
        for l in teoria.split("\n"):
            l = re.sub(r'^(\s*escena\s+)([^\s"]+)', num, l)
            l = re.sub(r'^(\s*(?:debe\s+)?(?:tras|sigue)\s+)([^\s"]+)', num, l)
            lineas.append(l)
        en_texto = re.compile(r'(\[\[\s*tras\s+|^[ \t]*::\s*tras\s+)([^\s\]"]+)', re.M)
        prosas = {mapa.get(i, i): en_texto.sub(num, t) for i, t in prosas.items()}
        return "\n".join(lineas), prosas, cambios

    def _hallazgos(self, proyecto, n, prosas, escena=None):
        return revision.abiertos(self.carpeta, proyecto, n.h, prosas, escena)

    # -- las herramientas

    def guia(self):
        guia = (AQUI / "ARNES.md").read_text(encoding="utf-8")
        readme = (AQUI / "README.md").read_text(encoding="utf-8")
        m = re.search(r"(?ms)^## Lenguaje `\.ghost`.*?(?=^## Licencia)", readme)
        return {"guia": guia + ("\n" + m[0] if m else "")}

    def nuevo(self, proyecto, titulo):
        rg, rm = self._rutas(proyecto)
        if rg.exists() or rm.exists():
            raise g.ErrorGhost(f"ya existe el proyecto {proyecto}")
        titulo = " ".join(str(titulo).replace('"', "'").split()) or proyecto
        interfaz.escribir(rg, f'historia "{titulo}"\nmanuscrito "{rm.name}"\n')
        interfaz.escribir(rm, f"# {titulo}\n")
        return {"proyecto": proyecto, "teoria": rg.name, "texto": rm.name,
                "siguiente": "Declara la teoría y el plan con «declarar». Lee antes la «guia»."}

    def teoria(self, proyecto):
        return {"teoria": self._abrir(proyecto)[2]}

    def declarar(self, proyecto, teoria):
        """Sustituye la teoría y el plan. Si no se puede leer, o deja sin plan una escena ya escrita, no guarda nada."""
        rg, rm, ghost, md = self._abrir(proyecto)
        nueva = str(teoria).rstrip() + "\n"
        if not re.search(r"(?m)^\s*historia\s", nueva):
            viejo = re.search(r"(?m)^\s*historia\s.*$", ghost)
            nueva = (viejo[0].strip() + "\n" if viejo else "") + nueva
        if not re.search(rf'(?m)^\s*manuscrito\s+"{re.escape(rm.name)}"', nueva):
            nueva = re.sub(r'(?m)^\s*manuscrito\s.*\n?', "", nueva)
            nueva = re.sub(r"(?m)^(\s*historia\s.*)$", rf'\1\nmanuscrito "{rm.name}"', nueva, count=1)
        try:
            h = g.leer(nueva)
        except g.ErrorGhost as e:
            return {"aceptada": False, **self._donde(str(e), nueva, "", {})}
        prosas = self._prosas(md)
        sin_plan = [i for i in prosas if i not in h.escenas]
        if sin_plan:
            return {"aceptada": False, "error": f"estas escenas ya tienen texto y el plan nuevo no las declara: "
                                                f"{', '.join(sin_plan)}. Mantenlas, o quita antes su texto con "
                                                "«escribir» y la prosa vacía."}
        try:
            viejo = {i: e.titulo for i, e in g.leer(ghost).escenas.items()}
        except g.ErrorGhost:
            viejo = {}
        try:
            nueva, prosas, renumeradas = self._renumerar(nueva, prosas, viejo)
        except g.ErrorGhost as e:
            return {"aceptada": False, "error": str(e)}
        h = g.leer(nueva)
        nuevo_md = self._montar(h, prosas)
        try:
            self._probar(nueva, nuevo_md)
        except g.ErrorGhost as e:
            return {"aceptada": False, **json.loads(str(e))}
        self._guardar(proyecto, [(rg, ghost, nueva), (rm, md, nuevo_md)])
        return {"aceptada": True, **({"renumeradas": renumeradas} if renumeradas else {}), **self.comprobar(proyecto)}

    def escribir(self, proyecto, escena, prosa, ensayo=False):
        """Pone el texto de una escena. Si sus anotaciones no se pueden leer, no guarda nada. Si chocan con el resto,
        guarda y lo dice: hay que corregirlo. Con «ensayo», solo comprueba."""
        rg, rm, ghost, md = self._abrir(proyecto)
        escena = str(escena)
        h = g.leer(ghost)
        if escena in h.trasfondos:
            raise g.ErrorGhost(f"«{escena}» es un trasfondo: pasó fuera de las páginas y no lleva texto")
        if escena not in h.escenas:
            raise g.ErrorGhost(f"la escena {escena} no está en el plan: declárala antes con «declarar»")
        prosa = str(prosa).strip()
        mala = ESTRUCTURA.search(prosa)
        if mala:
            fila = prosa[mala.start():].split("\n")[0]
            raise g.ErrorGhost(f"la prosa de una escena no lleva títulos, números de escena ni separadores "
                               f"(los pone el arnés): «{fila[:60]}»")
        prosas = self._prosas(md)
        if prosa:
            prosas[escena] = prosa
        else:
            prosas.pop(escena, None)
        nuevo_md = self._montar(h, prosas)
        try:
            n, origen = self._probar(ghost, nuevo_md)
        except g.ErrorGhost as e:
            return {"guardado": False, **json.loads(str(e))}
        if not ensayo:
            self._guardar(proyecto, [(rm, md, nuevo_md)])
        avisos = self._avisos(n, origen, self._resueltos(proyecto, n, ghost, nuevo_md))
        aqui = [a for a in avisos if any(x["escena"] == escena for x in a["hechos"])]
        e = n.h.escenas[escena]
        plan = [{"hecho": " ".join(d), "cumplido": g.cumplido(d, e.lineas)} for d, _ in e.debe]
        quedan = [x.id for x in n.libro.escenas.values() if x.id not in prosas]
        return {
            "guardado": not ensayo, "escena": escena, "palabras": len(anotaciones.limpiar(prosa).split()),
            "compila": not any(a["clase"] in BLOQUEAN for a in avisos),
            "en_esta_escena": aqui,
            "en_otras_escenas": len(avisos) - len(aqui),
            "plan": plan,
            "pistas": self._pistas(n, escena, prosa, origen) if prosa else [],
            "estilo": self._hallazgos(proyecto, n, prosas, escena)[0] if prosa else [],
            "revisar": "Cuando la escena esté terminada, pásale «revisar»: el auditor y el crítico." if prosa else None,
            "siguiente": quedan[0] if quedan else None, **self._otros_libros(proyecto)}

    def estado(self, proyecto, escena, cuando=None):
        """Cómo está todo al empezar una escena y qué tiene que contar: lo que Lean llama el estado de la prueba.

        Una escena que aún no dice cuándo pasa no tiene edades ni saberes: se calcula como si fuera justo después de la
        última escrita, o en el momento «cuando» que se pida (para un salto atrás, o años después)."""
        rg, _, ghost, md = self._abrir(proyecto)
        escena = str(escena)
        n, origen = self._probar(ghost, md)
        g.conocido(escena, n.libro.escenas, "escena")
        e = n.h.escenas[escena]
        prosas = self._prosas(md)
        ids = list(n.libro.escenas)
        antes = [i for i in ids[:ids.index(escena)] if i in prosas]
        fechada = e.cuando or e.sin_anio or e.tras
        linea = supuesto = None
        if cuando not in (None, ""):
            if fechada:
                raise g.ErrorGhost(f"la escena {escena} ya dice cuándo pasa; «cuando» es para una que aún no lo dice")
            cuando = " ".join(str(cuando).split())
            linea, supuesto = f"cuando {cuando}", f"Calculado como si la escena pasara el {cuando}."
        elif not fechada and antes:
            linea = f"tras {antes[-1]} como mucho 1d"
            supuesto = (f"La escena aún no dice cuándo pasa: calculado como si fuera justo después de la escena "
                        f"{antes[-1]}. Si pasa en otro momento (un salto atrás, años después), pide el estado con "
                        "«cuando».")
        if linea:
            ghost, hecho = re.subn(rf'(?m)^([ \t]*escena {re.escape(escena)}(?![\w.]).*)$',
                                   lambda m: m[1] + "\n  " + linea, ghost, count=1)
            supuesto = supuesto if hecho else None
        salida = self.taller.estado_en({"archivo": rg.name, "ghost": ghost, "md": md, "escena": escena})
        if supuesto:
            salida["supuesto"] = supuesto
        salida["plan"] = [{"hecho": " ".join(d), "cumplido": g.cumplido(d, e.lineas)} for d, _ in e.debe]
        salida["escrita"] = escena in prosas
        if antes:
            final = anotaciones.limpiar(prosas[antes[-1]]).strip()
            salida["anterior"] = {"escena": antes[-1], "titulo": n.h.escenas[antes[-1]].titulo,
                                  "final": ("…" if len(final) > 900 else "") + final[-900:]}
        return salida

    def comprobar(self, proyecto):
        _, _, ghost, md = self._abrir(proyecto)
        n, origen = self._probar(ghost, md)
        prosas = self._prosas(md)
        resueltos = self._resueltos(proyecto, n, ghost, md)
        avisos, pendiente = self._avisos(n, origen, resueltos), self._pendiente(n, resueltos)
        escenas = []
        for e in n.libro.escenas.values():
            p = anotaciones.limpiar(prosas.get(e.id, ""))
            escenas.append({"escena": e.id, "titulo": e.titulo, "capitulo": e.capitulo, "escrita": e.id in prosas,
                            "palabras": len(p.split()),
                            "falta": [t for i, t, _ in n.por_escribir if i == e.id]})
        compila = not any(a["clase"] in BLOQUEAN for a in avisos)
        abiertos, sin_revisar = self._hallazgos(proyecto, n, prosas)
        todas = all(x["escrita"] for x in escenas)
        return {"titulo": n.h.titulo, "compila": compila, "completa": compila and not pendiente,
                "terminado": compila and not pendiente and todas and not abiertos and not sin_revisar,
                "revision": {"abiertos": len(abiertos), "por_tipo": dict(Counter(x["tipo"] for x in abiertos)),
                             "sin_revisar": sin_revisar,
                             "ecos": [x for x in abiertos if x["escena"] is None]},
                "palabras": sum(x["palabras"] for x in escenas),
                "escritas": sum(x["escrita"] for x in escenas), "escenas_en_plan": len(escenas),
                "avisos": avisos, "pendiente": pendiente,
                "intencionales": [f"{c.regla.motivo}. Motivo (escena {e}): {m}" for c, e, m in n.intencionales],
                "escenas": escenas, **self._otros_libros(proyecto)}

    def leer(self, proyecto, escena=None, anotado=False):
        _, _, _, md = self._abrir(proyecto)
        if escena is None:
            return {"texto": md if anotado else anotaciones.limpiar(md)}
        prosas = self._prosas(md)
        escena = str(escena)
        if escena not in prosas:
            raise g.ErrorGhost(f"la escena {escena} todavía no tiene texto")
        return {"escena": escena, "texto": prosas[escena] if anotado else anotaciones.limpiar(prosas[escena]).strip()}

    def revisar(self, proyecto, escena=None, ia=True):
        """Lo que queda por pulir: estilo, auditor (¿cuenta el texto lo anotado? ¿anotó lo que cuenta?) y crítico.
        Con «escena» e «ia», pasa el auditor y el crítico por esa escena; sin «escena», da lo abierto del libro."""
        _, _, ghost, md = self._abrir(proyecto)
        n, origen = self._probar(ghost, md)
        prosas = self._prosas(md)
        if escena is not None:
            escena = str(escena)
            g.conocido(escena, n.libro.escenas, "escena")
            if escena not in prosas:
                raise g.ErrorGhost(f"la escena {escena} todavía no tiene texto")
        fallos = []
        if escena is not None and ia:
            fallos = revision.revisar_escena(self.carpeta, proyecto, n, origen, escena, prosas[escena])
        abiertos, sin_revisar = self._hallazgos(proyecto, n, prosas, escena)
        salida = {"abiertos": abiertos, "sin_revisar": sin_revisar,
                  "como": "Cada hallazgo se cierra reescribiendo la escena (desaparece al volver a revisarla) o con "
                          "«descartar» y un motivo, si es una decisión tuya."}
        if escena is not None and ia and fallos:
            salida["error"] = f"El {', '.join(fallos)} no dio una respuesta completa: vuelve a pedir «revisar»."
        return salida

    def descartar(self, proyecto, id, motivo):
        """Deja un hallazgo como decidido: no se arregla, y por qué. Queda escrito."""
        _, _, ghost, md = self._abrir(proyecto)
        n, _ = self._probar(ghost, md)
        quedan = revision.descartar(self.carpeta, proyecto, n.h, self._prosas(md), id, motivo)
        return {"descartado": id, "quedan": quedan}

    # -- el grafo: consultar la historia (o una saga) sin cambiar nada

    def _archivo_grafo(self, proyecto):
        """El archivo de un proyecto (NOMBRE) o de una saga (NOMBRE.saga)."""
        if isinstance(proyecto, str) and proyecto.endswith(saga.EXTENSION):
            if not NOMBRE.fullmatch(proyecto[:-len(saga.EXTENSION)]) or not (self.carpeta / proyecto).is_file():
                raise g.ErrorGhost(f"no existe la saga {proyecto}")
            return proyecto
        return self._abrir(proyecto)[0].name

    def _vista(self, proyecto, ver, **q):
        archivo = self._archivo_grafo(proyecto)
        try:
            vista, args = grafo.destino(ver)
            d = self.taller.grafo({"archivo": archivo, "vista": vista, "args": args, **q})
        except grafo.ErrorGrafo as e:
            raise g.ErrorGhost(str(e)) from None
        return {"ver": ver or "historia", "texto": grafo.a_ia(d)}

    def grafo(self, proyecto, ver="historia", desde=None, hasta=None):
        """Una vista del grafo como texto; cada enlace dice entre corchetes a dónde lleva."""
        return self._vista(proyecto, ver, desde=desde, hasta=hasta)

    def buscar(self, proyecto, que):
        archivo = self._archivo_grafo(proyecto)
        return {"resultados": self.taller.grafo_buscar({"archivo": archivo, "q": str(que)})}

    def impacto(self, proyecto, que):
        """Qué escenas habría que releer si cambia algo, y por qué."""
        return self._vista(proyecto, f"impacto:{que}")

    def cambios(self, proyecto, version=None):
        """Qué cambió desde la última versión guardada (o desde «version») y qué hay que releer."""
        if str(proyecto).endswith(saga.EXTENSION):
            raise g.ErrorGhost("en una saga, pide «cambios» de cada libro")
        return self._vista(proyecto, "revisar", version=version)

    def saga(self, nombre):
        """Los libros de una saga y lo que no encaja entre ellos."""
        h = self.taller.historia(self._archivo_grafo(nombre if str(nombre).endswith(saga.EXTENSION)
                                                     else f"{nombre}{saga.EXTENSION}"))
        return {"titulo": h["titulo"], "libros": h["saga"]["libros"], "mundos": h["saga"]["mundos"],
                "encajan": not h["avisos"],
                "avisos": [{"motivo": a["motivo"], "escena": a["escena"],
                            "donde": [f"{x['archivo']}, línea {x['linea']}" for x in a["hechos"]]} for a in h["avisos"]],
                "quiza_dos_personas": [f"{x['motivo']}. Si son dos, añade al .saga: distinto \"{x['nombre']}\" en {x['numero']}"
                                       for x in h["saga"]["dudas"]]}

    def deshacer(self, proyecto):
        self._abrir(proyecto)
        if not self.taller._previos(f"{proyecto}.ghost"):
            raise g.ErrorGhost("no hay nada que deshacer")
        self.taller._deshacer(f"{proyecto}.ghost")
        return {"deshecho": True, **self.comprobar(proyecto)}


# ------------------------------------------------------------------ MCP

P = {"type": "string", "description": "Nombre del proyecto: letras, números, - o _."}
E = {"type": "string", "description": "Número de la escena, como en el plan."}
GP = {"type": "string", "description": "Nombre del proyecto (letras, números, - o _), o de una saga: NOMBRE.saga."}
HERRAMIENTAS = [
    ("guia", "Lee esto primero: cómo se trabaja con el arnés y el lenguaje de Ghostwriter entero.", {}, []),
    ("nuevo", "Crea un proyecto vacío: la teoría (PROYECTO.ghost) y el texto (PROYECTO.md).",
     {"proyecto": P, "titulo": {"type": "string"}}, ["proyecto", "titulo"]),
    ("declarar", "Sustituye la teoría y el plan: fichas (personajes, lugares, secretos, hilos, objetos, reglas…), "
                 "capítulos y escenas con sus «debe» (lo que cada escena tiene que contar). Las escenas se numeran solas "
                 "en el orden del plan: para meter una en medio, dale cualquier nombre («4b»); para moverla, mueve su "
                 "bloque. El texto va con su escena, y «renumeradas» dice qué número tiene ahora cada una. Si no se "
                 "puede leer, no guarda nada y dice dónde está el error. Devuelve el estado del libro.",
     {"proyecto": P, "teoria": {"type": "string", "description": "El .ghost entero."}}, ["proyecto", "teoria"]),
    ("estado", "Cómo está todo al empezar una escena (quién está dónde, qué sabe cada uno, qué lleva, qué sabe el "
               "lector, qué hilos siguen abiertos, qué predicen las reglas), qué tiene que contar según el plan y cómo "
               "acaba la escena anterior. Llámalo antes de escribir cada escena.",
     {"proyecto": P, "escena": E,
      "cuando": {"type": "string", "description": "Solo para una escena que aún no dice cuándo pasa: el momento en "
                 "que pasará (2024-11-22 20:00), para ver edades y saberes de entonces. Sin él, se supone justo "
                 "después de la última escena escrita."}}, ["proyecto", "escena"]),
    ("escribir", "Pone el texto de una escena, con sus anotaciones [[hecho]] pegadas a la frase que lo prueba y líneas "
                 ":: hecho. Contesta si el libro compila, los avisos de esta escena, qué del plan cumple, pistas de "
                 "lo que falta anotar y lo que estorba en la prosa («estilo»: repeticiones, frases hechas, ritmo…). "
                 "Prosa vacía quita el texto. «ensayo» solo comprueba, sin guardar.",
     {"proyecto": P, "escena": E, "prosa": {"type": "string"}, "ensayo": {"type": "boolean"}},
     ["proyecto", "escena", "prosa"]),
    ("comprobar", "El estado del libro entero: si compila (sin contradicciones ni huecos), si está completo (además, "
                  "sin nada pendiente), los avisos, lo pendiente, las palabras de cada escena y la revisión. "
                  "«terminado» exige además todas las escenas escritas, revisadas y sin hallazgos abiertos.",
     {"proyecto": P}, ["proyecto"]),
    ("revisar", "Con «escena»: pasa por ella el auditor (¿cuenta el texto lo que dicen sus anotaciones? ¿cuenta algo que "
                "nadie anotó?) y el crítico (lo que un editor marcaría), con un modelo local distinto del que escribe. "
                "Tarda alrededor de un minuto. Sin «escena»: lo abierto del libro entero, sin IA. Cada hallazgo lleva "
                "un id y una cita literal; se cierra reescribiendo o con «descartar».",
     {"proyecto": P, "escena": E, "ia": {"type": "boolean", "description": "false: solo estilo, sin IA."}},
     ["proyecto"]),
    ("descartar", "Cierra un hallazgo que no se va a arreglar, con el motivo (queda escrito). Úsalo cuando el hallazgo "
                  "se equivoca o es una decisión de estilo, no para quitarse trabajo.",
     {"proyecto": P, "id": {"type": "string"}, "motivo": {"type": "string"}}, ["proyecto", "id", "motivo"]),
    ("leer", "El texto de una escena, o del libro entero si no se da escena. Sin anotaciones, salvo «anotado».",
     {"proyecto": P, "escena": E, "anotado": {"type": "boolean"}}, ["proyecto"]),
    ("teoria", "La teoría y el plan actuales (el .ghost), para cambiarlos con «declarar».", {"proyecto": P}, ["proyecto"]),
    ("deshacer", "Deshace el último «declarar» o «escribir».", {"proyecto": P}, ["proyecto"]),
    ("grafo", "Mira la historia como un grafo de grafos, sin cambiar nada: la historia entera (sus capas: estructura, "
              "tiempo, lugares, personajes, objetos, quién sabe qué, trama), una capa («capa:tiempo»), una escena "
              "(«escena:8»), un capítulo, o la ficha de cualquier cosa («personaje:Clara», «objeto:llave», "
              "«secreto:venta», «hilo:…», «lugar:…»): en qué escenas sale, con quién y qué cambia. Cada enlace lleva "
              "entre corchetes el identificador que se puede pedir después. En una saga (proyecto NOMBRE.saga), "
              "también «libro:2», y las escenas llevan su libro: «escena:L2-3».",
     {"proyecto": GP, "ver": {"type": "string", "description": "Qué mirar: historia (por defecto), capa:…, escena:…, "
                              "capitulo:…, o tipo:nombre."},
      "desde": {"type": "string", "description": "Solo lo que puede pasar desde esta fecha (AAAA, AAAA-MM…)."},
      "hasta": {"type": "string", "description": "Solo lo que puede pasar hasta esta fecha."}}, ["proyecto"]),
    ("buscar", "Encuentra el identificador de un personaje, lugar, objeto, secreto, hilo o escena por su nombre.",
     {"proyecto": GP, "que": {"type": "string"}}, ["proyecto", "que"]),
    ("impacto", "Si cambia esto, qué hay que releer: las escenas que dependen de una escena o de una ficha (quién "
                "vuelve a salir tras una muerte, quién lleva después un objeto, qué sabe alguien a partir de ahí, qué "
                "ordena una regla…), con el motivo de cada una. En una saga, también en los otros libros.",
     {"proyecto": GP, "que": {"type": "string", "description": "escena:8, personaje:Julia, objeto:llave…"}},
     ["proyecto", "que"]),
    ("cambios", "Qué cambió desde la última versión guardada (o desde «version»): hechos nuevos o quitados, qué "
                "escenas releer por ello y qué contradicciones aparecen o se arreglan.",
     {"proyecto": P, "version": {"type": "string", "description": "Opcional: la versión con la que comparar."}},
     ["proyecto"]),
    ("saga", "Una saga (varias historias como libros de una obra): sus libros y lo que no encaja entre ellos (alguien "
             "que muere en un libro y sale en otro, un objeto que cambia de manos sin explicación, lo que un libro da "
             "por sabido al empezar y no es así).",
     {"saga": {"type": "string", "description": "El nombre de la saga, con o sin .saga."}}, ["saga"]),
]
INSTRUCCIONES = ("Ghostwriter comprueba la continuidad de una novela como Lean comprueba una demostración. Empieza por "
                 "«guia». Declara el mundo y el plan con «declarar»; para cada escena, «estado», luego «escribir», y "
                 "corrige hasta que compile; después «revisar» la escena y arregla o descarta lo que diga. El libro "
                 "está terminado cuando «comprobar» dice «terminado».")


def llamar(arnes, nombre, args):
    args = dict(args or {})
    if nombre not in {h[0] for h in HERRAMIENTAS}:
        raise g.ErrorGhost(f"no existe la herramienta {nombre}")
    if nombre == "saga":
        args["nombre"] = args.pop("saga", None)
    return getattr(arnes, nombre)(**args)


def servidor_mcp(arnes, entrada=sys.stdin, salida=sys.stdout):
    """MCP por la entrada y salida estándar: un mensaje JSON-RPC por línea."""
    def enviar(m):
        salida.write(json.dumps(m, ensure_ascii=False) + "\n")
        salida.flush()

    for linea in entrada:
        if not linea.strip():
            continue
        try:
            m = json.loads(linea)
        except ValueError:
            enviar({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON ilegible"}})
            continue
        if "id" not in m:
            continue  # una notificación: no se contesta
        metodo, p, ident = m.get("method"), m.get("params") or {}, m["id"]
        if metodo == "initialize":
            res = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                   "serverInfo": {"name": "ghostwriter", "version": "1.0.1"}, "instructions": INSTRUCCIONES}
        elif metodo == "ping":
            res = {}
        elif metodo == "tools/list":
            res = {"tools": [{"name": n, "description": d,
                              "inputSchema": {"type": "object", "properties": props, "required": req}}
                             for n, d, props, req in HERRAMIENTAS]}
        elif metodo == "tools/call":
            try:
                r = llamar(arnes, p.get("name"), p.get("arguments"))
                res = {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False, indent=1)}],
                       "isError": False}
            except (g.ErrorGhost, TypeError, OSError) as e:
                res = {"content": [{"type": "text", "text": str(e)}], "isError": True}
        else:
            enviar({"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"método desconocido: {metodo}"}})
            continue
        enviar({"jsonrpc": "2.0", "id": ident, "result": res})


# --------------------------------------------------------------- terminal

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    arnes, orden, resto = Arnes(argv[0]), argv[1], argv[2:]
    if orden == "mcp":
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        servidor_mcp(arnes)
        return 0
    banderas = {x for x in resto if x.startswith("--")}
    pos = [x for x in resto if not x.startswith("--")]
    try:
        if orden in ("declarar", "escribir"):
            texto = sys.stdin.read()
            r = arnes.declarar(pos[0], texto) if orden == "declarar" else \
                arnes.escribir(pos[0], pos[1], texto, "--ensayo" in banderas)
        elif orden == "estado":
            cuando = next((x.split("=", 1)[1] for x in banderas if x.startswith("--cuando=")), None)
            r = arnes.estado(pos[0], pos[1], cuando)
        elif orden == "leer":
            r = arnes.leer(pos[0], pos[1] if len(pos) > 1 else None, "--anotado" in banderas)
        elif orden == "revisar":
            r = arnes.revisar(pos[0], pos[1] if len(pos) > 1 else None, "--sin-ia" not in banderas)
        elif orden == "descartar":
            r = arnes.descartar(pos[0], pos[1], " ".join(pos[2:]))
        else:
            nombres = next((list(h[2]) for h in HERRAMIENTAS if h[0] == orden), [])  # en el orden en que se declaran
            args = dict(zip(nombres, pos))
            args.update((k, v) for k, _, v in (x[2:].partition("=") for x in banderas) if k in ("desde", "hasta") and v)
            r = llamar(arnes, orden, args)
    except (g.ErrorGhost, IndexError, TypeError, OSError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 2
    if orden == "guia":
        print(r["guia"])
    else:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
