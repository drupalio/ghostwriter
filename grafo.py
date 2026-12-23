#!/usr/bin/env python3
"""El grafo de grafos de una historia: lo que ya sabe el núcleo de Ghostwriter, puesto como capas que comparten nodos.

Una escena está en la estructura (su capítulo), en el tiempo (qué va antes), en los lugares (dónde pasa), en los
personajes (quién está), en los objetos, en lo que sabe cada uno y en la trama. Esos nodos compartidos son los puentes
entre capas: por eso es un grafo de grafos. Además, el estado al empezar cada escena (quién lleva qué, quién ha muerto,
qué sabe cada uno y el lector).

No se guarda nada aparte: sale del .ghost y del manuscrito cada vez, con el mismo núcleo que comprueba la historia.

    python grafo.py valdemora.ghost                    # la historia y sus capas
    python grafo.py valdemora.ghost escena 5           # una escena: quién, dónde, cuándo, qué pasa y cómo empieza
    python grafo.py valdemora.ghost ficha personaje:Clara
    python grafo.py valdemora.ghost capa personajes --formato dot > personajes.dot
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

import ghostwriter as g

CAPAS = {"estructura": "Estructura", "tiempo": "Tiempo", "espacio": "Lugares", "personajes": "Personajes",
         "objetos": "Objetos", "saber": "Quién sabe qué", "trama": "Trama y causas"}
EXPLICA_CAPA = {
    "estructura": "Capítulos y escenas, en el orden del libro.",
    "tiempo": "Qué escena va antes de cuál cuando pasa la historia, no cuando se lee.",
    "espacio": "Lugares, qué está dentro de qué, cuánto se tarda entre ellos y dónde pasa cada escena.",
    "personajes": "Parentescos, vínculos, en qué escenas sale cada uno y qué nombres son de la misma persona.",
    "objetos": "De quién es cada cosa y por qué manos pasa.",
    "saber": "Quién sabe cada secreto y desde dónde, y quién cuenta otra cosa; también el lector.",
    "trama": "Hilos que se abren y se cierran, sucesos y las reglas que los encadenan.",
}
CASA = {"historia": "estructura", "libro": "estructura", "capitulo": "estructura", "escena": "estructura", "trasfondo": "tiempo",
        "personaje": "personajes", "lugar": "espacio", "objeto": "objetos", "secreto": "saber", "lector": "saber",
        "hilo": "trama", "suceso": "trama"}
TIPOS = {"historia": "historia", "libro": "libro", "capitulo": "capítulo", "escena": "escena", "trasfondo": "trasfondo",
         "personaje": "personaje", "lugar": "lugar", "objeto": "objeto", "secreto": "secreto", "lector": "lector",
         "hilo": "hilo", "suceso": "suceso", "capa": "capa"}
VISTAS = ("historia", "capa", "libro", "capitulo", "escena", "ficha", "relacion", "impacto")
# Lo que une dos libros de una saga: los nodos que salen en los dos.
COMPARTE = ("personaje", "lugar", "objeto", "secreto", "hilo", "suceso")
FORMATOS = ("mermaid", "dot", "graphml", "jsonld", "json", "texto")
OBJETOS = ("muestra", "coge", "da", "deja", "usa", "destruye")
SIN_LIMITE = (g.date.max.toordinal() + 1) * g.DIA
NOMBRE_PSIQUE = {"limite": "límite"}
# Lo que hace una escena a un nodo, dicho desde el nodo: «Clara sale», «el hilo se abre»
EN_ESCENA = {"está": "sale", "muere": "muere", "sufre": "sufre", "sana": "se cura de", "presenta": "se presenta",
             "abre": "se abre", "avanza": "avanza", "cierra": "se cierra", "ocurre": "pasa", "evita": "se evita",
             "muestra": "sale", "destruye": "se destruye", "soliloquio": "habla para sí", "aparte": "dice un aparte",
             "pasa en": "es donde pasa la escena"}
DICHO = {"soliloquio": "habla para sí de", "aparte": "dice en un aparte", "se entera": "se entera de"}
# Un vínculo va de -3 a 3; dicho con palabras se entiende sin saber la escala
AFECTO = {-3: "odio", -2: "rechazo", -1: "frialdad", 0: "indiferencia", 1: "simpatía", 2: "cariño", 3: "devoción"}
CONFIANZA = {-3: "ninguna", -2: "muy poca", -1: "poca", 0: "neutra", 1: "algo", 2: "bastante", 3: "ciega"}


class ErrorGrafo(Exception):
    pass


def _llano(s):
    s = unicodedata.normalize("NFD", str(s)).lower()
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _n(n, uno, varios=None):
    return f"{n} {uno if n == 1 else (varios or uno + ('es' if uno[-1] in 'rnld' else 's'))}"


con_y = g.con_y


def _dia(minuto):
    return date.fromordinal(minuto // g.DIA)


def leer_fecha(texto, fin=False):
    """«1990», «2004-03» o «2024-03-01»: el primer día del periodo (o el último, con fin)."""
    try:
        a, b = g.leer_fecha(str(texto).strip())
    except g.ErrorGhost as e:
        raise ErrorGrafo(str(e)) from None
    return b if fin else a


class Filtro:
    """Lo que se enseña: un periodo de la historia y las capas o tipos de nodo que se ocultan."""

    def __init__(self, desde=None, hasta=None, ocultar=(), profundidad=1):
        self.desde = leer_fecha(desde) if desde else None
        self.hasta = leer_fecha(hasta, fin=True) if hasta else None
        if self.desde and self.hasta and self.desde > self.hasta:
            raise ErrorGrafo("el periodo acaba antes de empezar")
        ocultar = [x for x in (ocultar.split(",") if isinstance(ocultar, str) else ocultar or []) if x]
        raros = [x for x in ocultar if x not in CAPAS and x not in TIPOS]
        if raros:
            raise ErrorGrafo(f"no sé ocultar «{raros[0]}»: puedes ocultar capas ({', '.join(CAPAS)}) o tipos "
                             f"({', '.join(t for t in TIPOS if t not in ('historia', 'capa'))})")
        self.ocultar = set(ocultar)
        try:
            self.profundidad = int(profundidad or 1)
        except ValueError:
            self.profundidad = 0
        if not 1 <= self.profundidad <= 3:
            raise ErrorGrafo("la profundidad es un número del 1 al 3")

    def periodo(self):
        return bool(self.desde or self.hasta)

    def como_dict(self):
        return {k: v for k, v in {"desde": self.desde and self.desde.isoformat(),
                                  "hasta": self.hasta and self.hasta.isoformat(),
                                  "ocultar": sorted(self.ocultar),
                                  "profundidad": self.profundidad if self.profundidad > 1 else None}.items() if v}


class Grafo:
    """Los nodos (personaje:Clara, escena:5, lugar:Taller…) y las aristas de cada capa, con la escena y la línea del
    .ghost que las dicen. Un nodo está en todas las capas donde tiene aristas: esos son los puentes."""

    def __init__(self, nucleo, prosa=None, archivo=None, saga=None, archivos=None):
        """`saga`: los libros unidos (saga.Unida) si es una saga; `archivos`: {número de libro: su .ghost}."""
        self.n, self.h, self.libro = nucleo, nucleo.h, nucleo.libro
        self.archivo = archivo
        self.saga = saga
        self.archivos = archivos or ({b.numero: b.ruta for b in saga.libros} if saga else {})
        self.titulo = self.libro.titulo if self.libro.titulo != "Sin título" else Path(archivo or "historia").stem
        self.prosa = prosa or {}
        self.nodos, self.aristas = {}, []
        self.lectura = list(self.libro.escenas)  # orden del libro
        self.cronologia = list(nucleo.orden())  # orden de la historia (con los trasfondos)
        self.puesto = {e: i for i, e in enumerate(self.cronologia)}
        self._construir()
        self._capas_de()
        for otro in (saga.saga.mismos if saga else ()):  # los otros nombres que lleva en algún libro
            for tipo in ("personaje", "lugar", "objeto"):
                x = self.nodos.get(f"{tipo}:{saga.saga.nombre(otro)}")
                if x:
                    x.setdefault("tambien", []).append(otro)

    # --- construir -----------------------------------------------------------------------------------------------

    def libro_de(self, escena):
        """El número de libro de una escena de la saga (None fuera de una saga)."""
        return self.saga.libro_de(escena) if self.saga else None

    def _libro_capitulo(self, titulo):
        m = re.match(r"L(\d+) · ", titulo or "")
        return int(m[1]) if m else None

    def en_libro(self, eid):
        """(archivo del libro, escena en ese libro) de una escena de la saga; fuera de una saga, (None, eid)."""
        if not self.saga:
            return None, eid
        import saga
        x = saga.de_escena(eid)
        return (self.archivos.get(x[0]), x[1]) if x else (None, eid)

    def dicha(self, ident, la=False):
        """Una escena, dicha para leerla: «escena 8», o «trasfondo «Muere Vidal»» si pasó y no se cuenta en el libro."""
        if ident not in self.h.trasfondos:
            return ("la " if la else "") + f"escena {ident}"
        n = self.libro_de(ident)
        return ("el " if la else "") + f"trasfondo «{self.h.trasfondos[ident].titulo}»" + \
            (f" de «{self.saga.titulos[n]}»" if n else "")

    def id_escena(self, ident):
        return ("trasfondo:" if ident in self.h.trasfondos else "escena:") + str(ident)

    def nodo(self, tipo, clave, nombre=None, **extra):
        ident = clave if tipo in ("historia", "lector") else f"{tipo}:{clave}"
        if ident not in self.nodos:
            self.nodos[ident] = {"id": ident, "tipo": tipo, "clave": clave, "nombre": nombre or clave,
                                 "capa": CASA[tipo], **extra}
        elif extra:
            self.nodos[ident].update(extra)
        return ident

    def arista(self, de, a, tipo, capa, hecho=None, escena=None, **extra):
        x = {"de": de, "a": a, "tipo": tipo, "capa": capa,
             "escena": escena if escena is not None else (hecho.escena if hecho else None)}
        if hecho is not None:
            x["linea"] = hecho.linea
            if hecho.cita:
                x["cita"] = hecho.cita
        x.update({k: v for k, v in extra.items() if v not in (None, [], "")})
        self.aristas.append(x)

    def _construir(self):
        h, n = self.h, self.n
        historia = self.nodo("historia", "historia", self.titulo)
        # estructura: (libros,) capítulos y escenas en el orden del libro
        libros = {}
        if self.saga:
            for b in self.saga.libros:
                libros[b.numero] = self.nodo("libro", str(b.numero), f"{b.numero}. {self.saga.titulos[b.numero]}",
                                             numero=b.numero, archivo=self.archivos.get(b.numero), mundo=b.mundo)
                self.arista(historia, libros[b.numero], "contiene", "estructura")
        caps = {t: self.nodo("capitulo", t) for t, _ in h.capitulos}
        for t, f in h.capitulos:
            self.arista(libros.get(self.libro_de(f.escena) or self._libro_capitulo(t), historia), caps[t], "contiene",
                        "estructura", f)
        previa = None
        for numero, e in enumerate(self.libro.escenas.values(), 1):
            x = self.nodo("escena", e.id, f"{e.id}. {e.titulo}", numero=numero, capitulo=e.capitulo,
                          libro=self.libro_de(e.id))
            casa = caps.get(e.capitulo) or libros.get(self.libro_de(e.id), historia)
            self.arista(casa, x, "contiene", "estructura", e.hecho, escena=e.id)
            if previa:
                self.arista(previa, x, "sigue", "estructura", escena=e.id)
            previa = x
        for e in h.trasfondos.values():
            self.nodo("trasfondo", e.id, e.titulo, escena=e.id)
        # tiempo: lo que se sabe que va antes, dicho («tras») o deducido de las fechas
        dichas = set()
        for e in h.escenas.values():
            for otra, minimo, maximo, f in e.tras:
                self.arista(self.id_escena(otra), self.id_escena(e.id), "antes de", "tiempo", f, escena=e.id,
                            minimo=g.formato_duracion(minimo) if minimo else None,
                            maximo=g.formato_duracion(maximo) if maximo is not None else None)
                dichas.add((otra, e.id))
            for otra, f in e.durante:
                self.arista(self.id_escena(e.id), self.id_escena(otra), "durante", "tiempo", f, escena=e.id)
                dichas |= {(otra, e.id), (e.id, otra)}
        v = n.ventanas
        for a, b in zip(self.cronologia, self.cronologia[1:]):
            if (a, b) not in dichas and v[a][1] < v[b][0]:
                self.arista(self.id_escena(a), self.id_escena(b), "luego", "tiempo", escena=b, deducida=True)
        # lugares
        for lugar, padre in h.lugares.items():
            x = self.nodo("lugar", lugar)
            if padre:
                self.arista(x, self.nodo("lugar", padre), "dentro de", "espacio")
        for a, b, minutos in h.viajes:
            self.arista(self.nodo("lugar", a), self.nodo("lugar", b), "viaje", "espacio",
                        dura=g.formato_duracion(minutos))
        for e in h.escenas.values():
            if e.lugar:
                self.arista(self.id_escena(e.id), self.nodo("lugar", e.lugar[0]), "pasa en", "espacio", e.lugar[1],
                            escena=e.id)
        # personajes
        for p, nace in h.personajes.items():
            extra = {}
            if nace:
                a, b, _ = nace
                extra["nace"] = a.isoformat() if a == b else f"entre {a.isoformat()} y {b.isoformat()}"
            self.nodo("personaje", p, **extra)
        for a, rel, b, f in h.relaciones:
            self.arista(self.nodo("personaje", a), self.nodo("personaje", b), rel, "personajes", f)
        for de, hacia, valores, porque, f in h.vinculos:
            self.arista(self.nodo("personaje", de), self.nodo("personaje", hacia), "vínculo", "personajes", f,
                        afecto=valores.get("afecto"), confianza=valores.get("confianza"), porque=porque)
        for e in h.escenas.values():
            for p in e.presentes:
                self.arista(self.id_escena(e.id), self.nodo("personaje", p), "está", "personajes",
                            e.quienes.get(p), escena=e.id)
            for verbo, p, s, f in e.a_solas:
                if s is None:
                    self.arista(self.id_escena(e.id), self.nodo("personaje", p), verbo, "personajes", f)
        # objetos: de quién es cada uno al empezar y por qué manos pasa
        for o, x in h.objetos.items():
            on = self.nodo("objeto", o)
            if x:
                clase, donde = x
                self.arista(on, self.nodo("personaje" if clase == "persona" else "lugar", donde),
                            "de" if clase == "persona" else "en", "objetos")
        # quién sabe qué
        lector = self.nodo("lector", "lector", "El lector")
        for s, texto in h.secretos.items():
            self.nodo("secreto", s, texto)
        for p, s, f in h.sabidos:
            self.arista(self.nodo("personaje", p), self.nodo("secreto", s), "sabe", "saber", f, desde="el principio")
        for e in h.escenas.values():
            for verbo, p, s, oyentes, f in e.saberes:
                self.arista(self.nodo("personaje", p), self.nodo("secreto", s), verbo, "saber", f,
                            oyentes=", ".join(oyentes) or None)
                for o in oyentes:
                    self.arista(self.nodo("personaje", o), self.nodo("secreto", s), "se entera", "saber", f, por=p)
        for v in n.versiones:  # lo que se cuenta y no es verdad: quién lo dice y quién se queda con ello
            f = g.Hecho(v["linea"], "", None, v["escena"])
            self.arista(self.nodo("personaje", v["quien"]), self.nodo("secreto", v["secreto"]),
                        "miente sobre" if v["miente"] else "cuenta otra versión de", "saber", f, dice=v["texto"],
                        oyentes=", ".join(v["a"]) or "el lector")
            for o in v["a"]:
                self.arista(self.nodo("personaje", o), self.nodo("secreto", v["secreto"]),
                            "oye mentir sobre" if o in v["ya"] else "cree otra versión de", "saber", f, dice=v["texto"],
                            por=v["quien"])
        for a, b, f in h.identidades:
            self.arista(self.nodo("personaje", a), self.nodo("personaje", b), "es la misma persona que", "personajes", f,
                        simetrica=True)
        for s, e in self._lector_se_entera().items():
            self.arista(lector, self.nodo("secreto", s), "se entera", "saber", escena=e)
        # trama
        for nombre, pregunta in h.hilos.items():
            self.nodo("hilo", nombre, pregunta, abierto=h.abiertos.get(("hilo", nombre)))
        for nombre, texto in h.posibles.items():
            self.nodo("suceso", nombre, texto)
        for causas, efecto, s, porque, f in h.reglas:
            for c in causas:
                self.arista(self.nodo("suceso", c), self.nodo("suceso", s), efecto, "trama", f, porque=porque,
                            junto=", ".join(x for x in causas if x != c) or None)
        for verbo, a, porque, f in h.sucesos:
            esc = self.id_escena(f.escena) if f.escena is not None else historia
            if verbo in ("abre", "avanza", "cierra"):
                self.arista(esc, self.nodo("hilo", a[0]), verbo, "trama", f)
            elif verbo == "presenta":
                self.arista(esc, self.nodo("personaje", a[0]), verbo, "trama", f)
            elif verbo in ("ocurre", "evita"):
                self.arista(esc, self.nodo("suceso", a[0]), verbo, "trama", f, quien=a[1] if len(a) > 1 else None)
            elif verbo == "lector":
                self.arista(lector, self.nodo("secreto", a[1]), a[0], "saber", f)
            elif verbo in ("muere", "sufre", "sana"):
                self.arista(esc, self.nodo("personaje", a[0]), verbo, "personajes", f,
                            que=a[1] if len(a) > 1 else None, porque=porque)
            elif verbo in ("muestra", "destruye"):
                self.arista(esc, self.nodo("objeto", a[0]), verbo, "objetos", f, porque=porque)
            elif verbo in ("coge", "usa"):
                self.arista(self.nodo("personaje", a[0]), self.nodo("objeto", a[1]), verbo, "objetos", f,
                            porque=porque)
            elif verbo == "da":
                self.arista(self.nodo("personaje", a[0]), self.nodo("objeto", a[1]), "da", "objetos", f,
                            para=a[3], porque=porque)
                self.arista(self.nodo("objeto", a[1]), self.nodo("personaje", a[3]), "pasa a", "objetos", f)
            elif verbo == "deja":
                self.arista(self.nodo("personaje", a[0]), self.nodo("objeto", a[1]), "deja", "objetos", f,
                            porque=porque)
                sitio = a[3] if len(a) > 3 else (self.h.escenas[f.escena].lugar or [None])[0] if f.escena else None
                if sitio:
                    self.arista(self.nodo("objeto", a[1]), self.nodo("lugar", sitio), "queda en", "objetos", f)

    def _lector_se_entera(self):
        """Secreto -> escena del libro en que el lector se entera: «lector sabe», o un personaje que lo descubre o lo
        cuenta delante (salvo «lector ignora»). Igual que el núcleo."""
        calla = {(f.escena, a[1]) for v, a, _, f in self.h.sucesos if v == "lector" and a[0] == "ignora"}
        puesto = {e: i for i, e in enumerate(self.lectura)}
        primera = {}
        for v, a, _, f in self.h.sucesos:
            if v == "lector" and a[0] == "sabe" and f.escena in puesto:
                primera.setdefault(a[1], []).append(puesto[f.escena])
        for e in self.libro.escenas.values():
            for verbo, _, s, _, _ in e.saberes:
                if verbo != "menciona" and (e.id, s) not in calla:
                    primera.setdefault(s, []).append(puesto[e.id])
        return {s: self.lectura[min(x)] for s, x in primera.items()}

    def _capas_de(self):
        for x in self.nodos.values():
            x["capas"] = {x["capa"]}
        for a in self.aristas:
            self.nodos[a["de"]]["capas"].add(a["capa"])
            self.nodos[a["a"]]["capas"].add(a["capa"])

    # --- tiempo ----------------------------------------------------------------------------------------------------

    def fechas(self, eid):
        """(primer día, último día) en que puede empezar la escena; None donde no se puede acotar."""
        a, b = self.n.ventanas[eid]
        return (_dia(a) if a > g.DIA else None, _dia(b) if b < SIN_LIMITE else None)

    def epoca(self, numero):
        """(primer año, último año) de un libro de la saga, o None si no tiene fechas."""
        fechas = [self.fechas(e) for e in self.lectura if self.libro_de(e) == numero]
        desde, hasta = [a.year for a, _ in fechas if a], [b.year for _, b in fechas if b]
        return (min(desde), max(hasta)) if desde and hasta else None

    def cuando(self, eid):
        e = self.h.escenas[eid]
        dicho = " ".join(x[-1].texto.partition(" ")[2] for x in (e.dia, e.cuando, e.sin_anio) if x)
        a, b = self.fechas(eid)
        if a and b:
            deducido = a.isoformat() if a == b else f"entre {a.isoformat()} y {b.isoformat()}"
        elif a:
            deducido = f"después de {a.isoformat()}"
        elif b:
            deducido = f"antes de {b.isoformat()}"
        else:
            deducido = None
        if dicho and deducido and dicho.split()[0] in deducido:
            return dicho
        return dicho or (f"{deducido} (deducido)" if deducido else None)

    def en_periodo(self, eid, f):
        """¿Puede pasar la escena dentro del periodo? Lo que no se puede acotar se queda."""
        if eid is None or not f.periodo():
            return True
        a, b = self.fechas(eid)
        return not (f.desde and b and b < f.desde or f.hasta and a and a > f.hasta)

    # --- estado ----------------------------------------------------------------------------------------------------

    def saber_antes(self, eid):
        """Personaje -> secretos que sabe al empezar la escena (en el orden de la historia)."""
        sabe = defaultdict(set)
        for p, s, _ in self.h.sabidos:
            sabe[p].add(s)
        hasta = self.puesto[eid]
        for e in self.h.escenas.values():
            if self.puesto[e.id] < hasta:
                for verbo, p, s, oyentes, _ in e.saberes:
                    for quien in oyentes + ([p] if verbo == "descubre" else []):
                        sabe[quien].add(s)
        for a in self.n.uno if self.n.pruebas else ():  # con otro nombre, sabe lo mismo
            for b in self.n.nombres(a)[1:]:
                sabe[a] |= sabe[b]
        return sabe

    def estado(self, eid):
        sit = self.n.situacion.get(eid, {})
        sabe = self.saber_antes(eid)
        personajes = {}
        for p in self.n.personas(self.h.escenas[eid].presentes):
            x = sit.get(p, {})
            vivo = not x.get("muerto")
            fila = {k: v for k, v in {"muerto": x.get("muerto"), "lleva": x.get("lleva"), "sufre": x.get("sufre"),
                                      "sabe": sorted(sabe.get(p, ())) if vivo else None,
                                      "cree": x.get("cree") if vivo else None}.items() if v}
            if fila:
                personajes[p] = fila
        lector = self.n.lector.get(eid) or {}
        return {"personajes": personajes, "lector": lector, "rasgos": self.n.rasgos(eid)}

    # --- vistas ----------------------------------------------------------------------------------------------------

    def ver(self, vista="historia", args=None, filtro=None):
        f = filtro or Filtro()
        if vista not in VISTAS:
            raise ErrorGrafo(f"no hay vista «{vista}»: hay {', '.join(VISTAS)}")
        return self.terminar(getattr(self, "_v_" + vista)(args, f), vista, args, f)

    def terminar(self, d, vista, args, f):
        """Lo común a todas las vistas: de qué historia es, con qué filtros, y el grafo ya filtrado."""
        d.update({"vista": vista, "args": args, "historia": self.titulo, "filtros": f.como_dict()})
        if self.saga and d.get("escena") and "abrir" not in d:
            archivo, local = self.en_libro(d["escena"])
            d["abrir"] = {"archivo": archivo, "escena": local}
        leer = None
        if self.saga:
            d["saga"] = True
            leer = self._para_leer(d)
        d["grafo"] = self._limitar(*d.pop("_grafo"), f)
        if leer:
            d["grafo"]["nodos"] = [dict(n, nombre=leer(n["nombre"])) for n in d["grafo"]["nodos"]]
        return d

    def _para_leer(self, d):
        """En una saga, los nombres internos (L2-3, «L2 · I. La llamada») se dicen como los lee el escritor: en una
        escena o capítulo de un libro, sus escenas por su número; las de otros libros, con el título de su libro.
        Solo cambia lo que se lee: los enlaces siguen apuntando a lo mismo."""
        import saga as sg
        propio = None
        foco = d.get("foco") or (f"capitulo:{d['args']}" if d.get("vista") == "capitulo" and d.get("args") else "")
        if d.get("escena"):
            propio = self.libro_de(d["escena"])
        elif foco.startswith("libro:"):
            propio = int(foco[6:])
        elif foco.startswith("capitulo:"):
            m = re.match(r"L(\d+) · ", foco[9:])
            propio = int(m[1]) if m else None
        titulos = self.saga.titulos

        def capitulo(m):
            n = int(m[1])
            return "" if n == propio else f"«{titulos.get(n, n)}» · "

        def leer(t):
            t = re.sub(r"\bL(\d+) · ", capitulo, t)
            return sg.legible(t, titulos, propio)

        def trozos(lineas):
            for l in lineas:
                for i, t in enumerate(l):
                    if isinstance(t, str):
                        l[i] = leer(t)
                    elif isinstance(t, dict) and "t" in t:
                        t["t"] = leer(t["t"])
        for b in d.get("bloques", []):
            trozos(b.get("lineas", []))
        for clave in ("titulo", "subtitulo"):
            if d.get(clave):
                d[clave] = leer(d[clave])
        for m in d.get("migas", []):
            m["t"] = leer(m["t"])
        for e in d.get("enlaces", []):
            e["t"] = leer(e["t"])
        if d.get("escena") and propio:
            d["subtitulo"] = f"Escena {sg.de_escena(d['escena'])[1]} del libro {propio}, «{titulos.get(propio)}»" + (
                f" · {d['subtitulo'].split(' de ', 1)[0].replace('Escena ', '')} de {len(self.libro.escenas)} en la saga"
                if d.get("subtitulo", "").startswith("Escena ") else "")
        return leer

    def _v_impacto(self, ident, f):
        import cambios
        return cambios.impacto(self, ident, f)

    def _limitar(self, nodos, aristas, f):
        """Quita lo oculto y lo que queda fuera del periodo; las aristas iguales entre dos nodos van juntas."""
        def visible(ident):
            x = self.nodos.get(ident)
            if x is None:
                return True  # las capas del grafo de capas
            if x["tipo"] in f.ocultar:
                return False
            if x["tipo"] in ("escena", "trasfondo") and not self.en_periodo(x["clave"], f):
                return False
            return True
        vistas = {}
        for a in aristas:
            if a["capa"] in f.ocultar or not self.en_periodo(a.get("escena"), f):
                continue
            if not (visible(a["de"]) and visible(a["a"])):
                continue
            k = (a["de"], a["a"], a["tipo"])
            if k in vistas:
                vistas[k]["veces"] = vistas[k].get("veces", 1) + 1
                vistas[k].setdefault("escenas", [vistas[k].get("escena")]).append(a.get("escena"))
            else:
                vistas[k] = dict(a)
        lista = list(vistas.values())
        usados = {a["de"] for a in lista} | {a["a"] for a in lista}
        ns = [n for n in nodos if visible(n["id"]) and (n.get("foco") or n["id"] in usados or not lista)]
        return {"nodos": ns, "aristas": [a for a in lista if a["de"] in {n["id"] for n in ns}
                                         and a["a"] in {n["id"] for n in ns}]}

    def breve(self, ident, **extra):
        x = self.nodos[ident]
        return {"id": ident, "tipo": x["tipo"], "nombre": x["nombre"], "capa": x["capa"], **extra}

    def ir(self, ident, texto=None):
        """Un trozo de texto que lleva a un nodo."""
        return {"t": texto or self.nodos[ident]["nombre"], "ir": ident}

    def _vecindad(self, centro, f, capas=None):
        ids, aristas = {centro}, []
        borde = {centro}
        for _ in range(f.profundidad):
            nuevo = set()
            for a in self.aristas:
                if capas and a["capa"] not in capas:
                    continue
                if a["de"] in borde or a["a"] in borde:
                    aristas.append(a)
                    nuevo |= {a["de"], a["a"]}
            borde = nuevo - ids
            ids |= nuevo
        unicas = list({id(a): a for a in aristas}.values())
        return [self.breve(i, foco=i == centro) for i in ids], unicas

    def _v_historia(self, _args, f):
        por_capa = defaultdict(lambda: {"nodos": set(), "aristas": 0})
        for a in self.aristas:
            if a["capa"] in f.ocultar or not self.en_periodo(a.get("escena"), f):
                continue
            c = por_capa[a["capa"]]
            c["aristas"] += 1
            c["nodos"] |= {a["de"], a["a"]}
        capas = [c for c in CAPAS if c in por_capa]
        nodos = [{"id": "capa:" + c, "tipo": "capa", "nombre": f"{CAPAS[c]} · {_n(len(por_capa[c]['nodos']), 'nodo')}",
                  "capa": c} for c in capas]
        puentes = []
        for i, a in enumerate(capas):
            for b in capas[i + 1:]:
                comunes = por_capa[a]["nodos"] & por_capa[b]["nodos"]
                if comunes:
                    tipos = sorted({self.nodos[x]["tipo"] for x in comunes}, key=list(TIPOS).index)
                    puentes.append({"de": "capa:" + a, "a": "capa:" + b, "tipo": f"comparten {len(comunes)}",
                                    "capa": a, "comunes": len(comunes), "tipos": [TIPOS[t] for t in tipos],
                                    "simetrica": True, "peso": len(comunes)})
        caps = defaultdict(list)
        for e in self.libro.escenas.values():
            if self.en_periodo(e.id, f):
                caps[e.capitulo].append(e.id)
        lineas = []
        for t in [c for c, _ in self.h.capitulos] + ([None] if None in caps else []):
            if t in caps:
                cab = [self.ir("capitulo:" + t)] if t else ["Sin capítulo"]
                lineas.append(cab + [": "] + sum(([self.ir(self.id_escena(e), e), " "] for e in caps[t]), []))
        bloques = [
            {"h": "Capas", "lineas": [[self.ir(self._capa_nodo(c), CAPAS[c]),
                                       f" — {_n(len(por_capa[c]['nodos']), 'nodo')}, "
                                       f"{_n(por_capa[c]['aristas'], 'arista')}. {EXPLICA_CAPA[c]}"]
                                      for c in capas]},
            {"h": "Puentes entre capas", "lineas": [[CAPAS[p['de'][5:]], " y ", CAPAS[p['a'][5:]],
                                                     f": {_n(p['comunes'], 'nodo')} en común ({', '.join(p['tipos'])})"]
                                                    for p in sorted(puentes, key=lambda p: -p["comunes"])[:12]]},
            {"h": "Capítulos", "lineas": lineas},
        ]
        if self.saga:
            caps_libro, nodos, puentes = self._libros(f)
            bloques[2] = caps_libro
        quedan = len(self.n.abiertos)
        resumen = (f"{_n(len(self.saga.libros), 'libro')}, " if self.saga else "") + (
                   f"{_n(len(self.lectura), 'escena')}, {_n(len(self.h.personajes), 'personaje')}, "
                   f"{_n(len(self.h.lugares), 'lugar')}, {_n(len(self.h.secretos), 'secreto')}, "
                   f"{_n(len(self.h.hilos), 'hilo')}" + (f"; {_n(quedan, 'cosa')} sin cerrar" if quedan else ""))
        bloques = [b for x in bloques for b in (x if isinstance(x, list) else [x])]
        return {"titulo": self.titulo, "subtitulo": resumen, "bloques": bloques, "_grafo": (nodos, puentes),
                "migas": []}

    def nodos_de_libro(self):
        """{número de libro: los personajes, lugares, objetos… que salen en sus escenas}."""
        if not hasattr(self, "_por_libro"):
            self._por_libro = defaultdict(set)
            for a in self.aristas:
                b = self.libro_de(a.get("escena"))
                if b:
                    self._por_libro[b] |= {i for i in (a["de"], a["a"]) if self.nodos[i]["tipo"] in COMPARTE}
        return self._por_libro

    def _libros(self, f):
        """La saga vista desde arriba: sus libros, y lo que comparten (el grafo de grafos entre libros)."""
        por = self.nodos_de_libro()
        nums = [b.numero for b in self.saga.libros]
        nodos = [dict(self.breve(f"libro:{n}"), nombre=self.nodos[f"libro:{n}"]["nombre"] +
                      f" · {_n(sum(self.libro_de(e) == n for e in self.lectura), 'escena')}") for n in nums]
        puentes, lineas = [], []
        for i, a in enumerate(nums):
            for b in nums[i + 1:]:
                comunes = por[a] & por[b]
                if not comunes:
                    continue
                puentes.append({"de": f"libro:{a}", "a": f"libro:{b}", "tipo": f"comparten {len(comunes)}",
                                "capa": "estructura", "simetrica": True, "peso": len(comunes)})
                fila = [self.ir(f"libro:{a}", f"Libro {a}"), " y ", self.ir(f"libro:{b}", f"libro {b}"), ": "]
                for t in COMPARTE:
                    suyos = sorted((x for x in comunes if self.nodos[x]["tipo"] == t), key=lambda x: _llano(x))
                    if suyos:
                        fila += [f"{TIPOS[t]}{'es' if t == 'lugar' else 's' if len(suyos) > 1 else ''} "] + \
                            sum(([self.ir(x), ", "] for x in suyos), [])[:-1] + ["; "]
                lineas.append(fila[:-1])
        libros = []
        for n in nums:
            x = self.nodos[f"libro:{n}"]
            es = [e for e in self.lectura if self.libro_de(e) == n and self.en_periodo(e, f)]
            libros.append([self.ir(f"libro:{n}"), f" · {_n(len(es), 'escena')}" +
                           (f" · mundo {x['mundo']}" if len(self.saga.saga.mundos()) > 1 else "")])
        bloque = {"h": "Libros", "lineas": libros}
        if lineas:
            bloque = [bloque, {"h": "Lo que une los libros", "lineas": lineas}]
        return bloque, nodos, puentes

    def _v_libro(self, numero, f):
        if not self.saga or f"libro:{numero}" not in self.nodos:
            raise ErrorGrafo(f"no hay libro «{numero}»")
        n = int(numero)
        x = self.nodos[f"libro:{n}"]
        es = [e for e in self.lectura if self.libro_de(e) == n]
        caps = defaultdict(list)
        for e in es:
            if self.en_periodo(e, f):
                caps[self.h.escenas[e].capitulo].append(e)
        lineas = []
        for t in [c for c, _ in self.h.capitulos if c in caps] + ([None] if None in caps else []):
            cab = [self.ir("capitulo:" + t, re.sub(r"^L\d+ · ", "", t))] if t else ["Sin capítulo"]
            lineas.append(cab + [": "] + sum(([self.ir(self.id_escena(e), saga_local(e)), " "] for e in caps[t]), []))
        bloques = [{"h": "Capítulos", "lineas": lineas}]
        epoca = self.epoca(n)
        if epoca:
            bloques.insert(0, {"h": "Cuándo pasa", "lineas": [[decir_epoca(epoca)]]})
        por = self.nodos_de_libro()
        antes = set().union(*[por[b.numero] for b in self.saga.libros if b.numero < n]) if n > 1 else set()
        despues = set().union(*[por[b.numero] for b in self.saga.libros if b.numero > n]) if n < len(self.saga.libros) else set()
        for titulo, grupo in (("Viene de libros anteriores", por[n] & antes), ("Sigue en libros posteriores", por[n] & despues),
                              ("Solo en este libro", por[n] - antes - despues)):
            if grupo:
                orden = sorted(grupo, key=lambda i: (list(TIPOS).index(self.nodos[i]["tipo"]), _llano(self.nodos[i]["nombre"])))
                bloques.append({"h": f"{titulo} · {len(grupo)}", "lineas": [sum(([self.ir(i), "  "] for i in orden), [])]})
        nodos = [self.breve(f"libro:{n}", foco=True)]
        aristas = [a for a in self.aristas if a["de"] == f"libro:{n}"]
        nodos += [self.breve(a["a"]) for a in aristas]
        for i in sorted(por[n] & (antes | despues)):
            otros = [b.numero for b in self.saga.libros if b.numero != n and i in por[b.numero]]
            nodos.append(self.breve(i))
            aristas += [{"de": f"libro:{n}", "a": i, "tipo": "sale en", "capa": "estructura", "simetrica": True}]
            for o in otros:
                aristas.append({"de": i, "a": f"libro:{o}", "tipo": "sale en", "capa": "estructura", "simetrica": True})
                nodos.append(self.breve(f"libro:{o}"))
        nums = [b.numero for b in self.saga.libros]
        k = nums.index(n)
        enlaces = ([{"t": "← libro " + str(nums[k - 1]), "ir": f"libro:{nums[k - 1]}"}] if k else []) + \
                  ([{"t": f"libro {nums[k + 1]} →", "ir": f"libro:{nums[k + 1]}"}] if k + 1 < len(nums) else [])
        return {"titulo": x["nombre"], "subtitulo": f"Libro {n} de {len(nums)} · {_n(len(es), 'escena')}" +
                (f" · mundo {x['mundo']}" if len(self.saga.saga.mundos()) > 1 else ""),
                "bloques": bloques, "_grafo": (list({d["id"]: d for d in nodos}.values()), aristas),
                "enlaces": enlaces, "migas": [self.ir("historia", self.titulo)], "foco": f"libro:{n}",
                "abrir": {"archivo": x.get("archivo"), "escena": saga_local(es[0]) if es else None}}

    def _capa_nodo(self, c):
        """Las capas no son nodos de la historia: se enlazan con un id propio que la interfaz sabe abrir."""
        self.nodos.setdefault("capa:" + c, {"id": "capa:" + c, "tipo": "capa", "clave": c, "nombre": CAPAS[c],
                                            "capa": c, "capas": {c}})
        return "capa:" + c

    def _v_capa(self, capa, f):
        if capa not in CAPAS:
            raise ErrorGrafo(f"no hay capa «{capa}»: hay {', '.join(CAPAS)}")
        aristas = [a for a in self.aristas if a["capa"] == capa]
        ids = {a["de"] for a in aristas} | {a["a"] for a in aristas}
        ids |= {i for i, x in self.nodos.items() if x["capa"] == capa and x["tipo"] != "capa"}
        nodos = [self.breve(i) for i in ids]
        por_tipo = defaultdict(list)
        for i in ids:
            x = self.nodos[i]
            if x["tipo"] in ("escena", "trasfondo") and not self.en_periodo(x["clave"], f) or x["tipo"] in f.ocultar:
                continue
            por_tipo[x["tipo"]].append(i)
        orden = lambda i: (self.nodos[i].get("numero") or 0, _llano(self.nodos[i]["nombre"]))  # noqa: E731
        bloques = [{"h": TIPOS[t].capitalize() + ("es" if t in ("lugar",) else "s" if t not in ("lector",) else ""),
                    "lineas": [sum(([self.ir(i), "  "] for i in sorted(por_tipo[t], key=orden)), [])]}
                   for t in TIPOS if por_tipo.get(t)]
        return {"titulo": CAPAS[capa], "subtitulo": EXPLICA_CAPA[capa], "bloques": bloques,
                "_grafo": (nodos, aristas), "migas": [self.ir("historia", self.titulo)]}

    def _v_capitulo(self, titulo, f):
        if titulo not in {t for t, _ in self.h.capitulos}:
            raise ErrorGrafo(f"no hay capítulo «{titulo}»")
        escenas = [e for e in self.libro.escenas.values() if e.capitulo == titulo]
        lineas, nodos, aristas = [], [self.breve("capitulo:" + titulo, foco=True)], []
        for e in escenas:
            if not self.en_periodo(e.id, f):
                continue
            x = self.id_escena(e.id)
            fila = [self.ir(x)]
            if e.lugar:
                fila += [" · ", self.ir("lugar:" + e.lugar[0])]
            cuando = self.cuando(e.id)
            if cuando:
                fila.append(f" · {cuando}")
            if e.presentes:
                fila += [" · "] + sum(([self.ir("personaje:" + p), ", "] for p in e.presentes), [])[:-1]
            lineas.append(fila)
            nodos.append(self.breve(x))
            for a in self.aristas:
                if a["de"] == x and a["capa"] in ("estructura", "espacio", "personajes"):
                    aristas.append(a)
                    nodos.append(self.breve(a["a"]))
                elif a["a"] == x and a["de"] == "capitulo:" + titulo:
                    aristas.append(a)
        caps = [t for t, _ in self.h.capitulos]
        i = caps.index(titulo)
        enlaces = ([{"t": "← " + caps[i - 1], "ir": "capitulo:" + caps[i - 1]}] if i else []) + \
                  ([{"t": caps[i + 1] + " →", "ir": "capitulo:" + caps[i + 1]}] if i + 1 < len(caps) else [])
        return {"titulo": titulo, "subtitulo": _n(len(escenas), "escena"), "bloques": [{"h": "Escenas",
                                                                                        "lineas": lineas}],
                "_grafo": (list({n["id"]: n for n in nodos}.values()), aristas), "enlaces": enlaces,
                "migas": [self.ir("historia", self.titulo)] + self._miga_libro(escenas[0].id if escenas else None)}

    def _miga_libro(self, eid):
        n = self.libro_de(eid)
        return [self.ir(f"libro:{n}")] if n else []

    @staticmethod
    def _siente(a):
        """Un vínculo en palabras: «simpatía, confianza muy poca»."""
        return ", ".join(([AFECTO[a["afecto"]]] if a.get("afecto") is not None else []) +
                         ([f"confianza {CONFIANZA[a['confianza']]}"] if a.get("confianza") is not None else []))

    def _linea_arista(self, a, desde=None):
        """La arista como trozos con enlaces: «Clara coge cuaderno · escena 2». Si la dice una escena y se mira desde
        otro nodo, la escena va al final: «Clara sufre "corte en la mano" · escena 19»."""
        esc = a.get("escena")
        de_escena = self.nodos[a["de"]]["tipo"] in ("escena", "trasfondo") and a["tipo"] in EN_ESCENA
        if de_escena and desde != a["de"]:
            trozos = [self.ir(a["a"]), " ", EN_ESCENA[a["tipo"]]]
            esc = self.nodos[a["de"]]["clave"]
        else:
            trozos = [self.ir(a["de"]), " ", DICHO.get(a["tipo"], a["tipo"]), " ", self.ir(a["a"])]
        detalle = []
        if a["tipo"] == "vínculo":  # «Clara hacia Inés: simpatía, confianza muy poca (porque le ocultó la venta)»
            trozos[2] = "hacia"
            siente = self._siente(a)
            trozos.append(f": {siente}" if siente else "")
        for k, txt in (("para", "a {}"), ("oyentes", "a {}"), ("dice", "«{}»"), ("dura", "{}"), ("minimo", "al menos {} después"),
                       ("maximo", "como mucho {} después"), ("quien", "{}"), ("que", "«{}»"), ("por", "se lo cuenta {}"),
                       ("junto", "junto con {}"), ("desde", "desde {}"), ("porque", "porque {}")):
            if a.get(k):
                detalle.append(txt.format(a[k]))
        if detalle:
            trozos.append(" (" + "; ".join(detalle) + ")")
        if esc is not None and self.id_escena(esc) not in (a["de"], a["a"], desde) or de_escena and desde != a["de"]:
            trozos += [" · ", self.ir(self.id_escena(esc), self.dicha(esc))]
        if a.get("linea") and a.get("escena") in self.libro.escenas:  # la línea exacta, en el editor
            trozos.append({"t": "ver en el texto", "editar": self.editar(a["escena"], a["linea"])})
        return trozos

    def editar(self, escena, linea):
        """Dónde abrir el editor para una línea: [escena, línea] en esta historia, o [escena, línea, archivo] en el
        libro de una saga."""
        if not self.saga:
            return [escena, linea]
        libro, en_libro = self.saga.mapa.get(linea, (None, None))
        archivo, local = self.en_libro(escena)
        return [local, en_libro, archivo] if en_libro else [local, None, archivo]

    def _linea_escena(self, a, x):
        """Lo que pasa en la escena x, en palabras: «Lucía se presenta», «Clara descubre copia»."""
        if a["de"] == x and a["tipo"] in EN_ESCENA:
            linea = [self.ir(a["a"]), " ", EN_ESCENA[a["tipo"]]]
            resto = self._linea_arista(a, x)
            extra = [t for t in resto[resto.index(a["tipo"]) + 1:] if t != " "] if a["tipo"] in resto else []
            return linea + [t for t in extra if not (isinstance(t, dict) and t.get("ir") == a["a"])]
        return self._linea_arista(a, x)

    def _v_escena(self, eid, f):
        eid = str(eid)
        if eid not in self.h.escenas:
            raise ErrorGrafo(f"no hay escena «{eid}»")
        e, x = self.h.escenas[eid], self.id_escena(eid)
        dentro = [a for a in self.aristas if a.get("escena") == eid or a["de"] == x or a["a"] == x]
        dentro = list({id(a): a for a in dentro}.values())
        nodos = {x: self.breve(x, foco=True)}
        aristas = []
        for a in dentro:
            if a["capa"] == "estructura" and a["tipo"] == "sigue":
                continue
            aristas.append(a)
            for i in (a["de"], a["a"]):
                nodos.setdefault(i, self.breve(i))
        # lo que pasa, sin repetir quién está ni dónde (van arriba)
        pasa = [a for a in dentro if a["tipo"] not in ("está", "pasa en", "contiene", "sigue", "luego")
                and a["capa"] not in ("estructura",)]
        bloques = []
        datos = [["Capítulo: ", self.ir("capitulo:" + e.capitulo)] if e.capitulo else ["Sin capítulo"]]
        if e.lugar:
            datos.append(["Dónde: ", self.ir("lugar:" + e.lugar[0])])
        cuando = self.cuando(eid)
        datos.append([f"Cuándo: {cuando or 'sin fecha'}" + (f" · dura {g.formato_duracion(e.dura)}" if e.dura else "")])
        if e.presentes:
            datos.append(["Quién está: "] + sum(([self.ir("personaje:" + p), ", "] for p in e.presentes), [])[:-1])
        if e.fuera:
            datos.append(["Es un trasfondo: pasó, pero no se cuenta en el libro."])
        bloques.append({"h": "La escena", "lineas": datos})
        if pasa:
            bloques.append({"h": "Qué pasa", "lineas": [self._linea_escena(a, x) for a in pasa]})
        est = self.estado(eid)
        lineas = []
        for p, s in est["personajes"].items():
            fila = [self.ir("personaje:" + p), ": "]
            if self.n.nombres(p)[1:]:
                fila[1:] = [" (también "] + sum(([self.ir("personaje:" + q), ", "] for q in self.n.nombres(p)[1:]), [])[:-1] + ["): "]
            partes = []
            if s.get("muerto"):
                partes.append(["ha muerto (", self.ir(self.id_escena(s["muerto"]), self.dicha(s["muerto"])), ")"])
            if s.get("lleva"):
                partes.append(["lleva "] + sum(([self.ir("objeto:" + o), ", "] for o in s["lleva"]), [])[:-1])
            if s.get("sufre"):
                partes.append(["sufre " + ", ".join(s["sufre"])])
            if s.get("sabe"):
                partes.append(["sabe "] + sum(([self.ir("secreto:" + k, k), ", "] for k in s["sabe"]), [])[:-1])
            for k, v in (s.get("cree") or {}).items():
                partes.append(["de ", self.ir("secreto:" + k, k), f" cree otra cosa: {g.decir_version(v, p)}"])
            for i, p_ in enumerate(partes):
                fila += p_ + (["; "] if i + 1 < len(partes) else [])
            lineas.append(fila)
        lec = est["lector"]
        if lec:
            lineas.append(["El lector sabe: "] + (sum(([self.ir("secreto:" + s, s), ", "] for s in lec.get("sabe", [])),
                                                      [])[:-1] or ["nada todavía"]))
            for k, v in (lec.get("cree") or {}).items():
                lineas.append(["Al lector le han contado otra cosa de ", self.ir("secreto:" + k, k), ": "
                               f"{g.decir_version(v)}"])
            for a, b in lec.get("mismos", ()):
                lineas.append(["El lector ya sabe que ", self.ir("personaje:" + a), " y ", self.ir("personaje:" + b),
                               " son la misma persona"])
            if lec.get("hilos"):
                lineas.append(["Hilos abiertos: "] + sum(([self.ir("hilo:" + h_, h_), ", "] for h_ in lec["hilos"]),
                                                         [])[:-1])
        if lineas:
            bloques.append({"h": "Al empezar la escena", "lineas": lineas})
        avisos = [c.regla.motivo for c in self.n.conflictos if eid in c.regla.escenas]
        avisos += [t for t, fh in self.n.sin_explicar if fh.escena == eid]
        avisos += [f"El plan pide que cuente: {t}" for esc, t, _ in self.n.por_escribir if esc == eid]
        if avisos:
            bloques.append({"h": "Avisos", "lineas": [[t] for t in avisos], "aviso": True})
        enlaces = []
        if eid in self.lectura:
            i = self.lectura.index(eid)
            if i:
                enlaces.append({"t": "← escena " + self.lectura[i - 1], "ir": self.id_escena(self.lectura[i - 1])})
            if i + 1 < len(self.lectura):
                enlaces.append({"t": "escena " + self.lectura[i + 1] + " →", "ir": self.id_escena(self.lectura[i + 1])})
        migas = [self.ir("historia", self.titulo)] + self._miga_libro(eid) + \
            ([self.ir("capitulo:" + e.capitulo)] if e.capitulo else [])
        return {"titulo": self.nodos[x]["nombre"], "subtitulo": f"Escena {self.nodos[x].get('numero', '')} de "
                f"{len(self.lectura)}" if not e.fuera else "Trasfondo", "bloques": bloques,
                "_grafo": (list(nodos.values()), aristas), "enlaces": enlaces, "migas": migas,
                "escena": eid, "prosa": bool(self.prosa.get(eid)), "avisos": len(avisos), "foco": x}

    def _v_ficha(self, ident, f):
        if ident not in self.nodos or self.nodos[ident]["tipo"] == "capa":
            raise ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
        x = self.nodos[ident]
        if x["tipo"] in ("escena", "trasfondo"):
            return self._v_escena(x["clave"], f)
        if x["tipo"] == "capitulo":
            return self._v_capitulo(x["clave"], f)
        if x["tipo"] == "historia":
            return self._v_historia(None, f)
        if x["tipo"] == "libro":
            return self._v_libro(x["clave"], f)
        nodos, aristas = self._vecindad(ident, f)
        propias = [a for a in self.aristas if ident in (a["de"], a["a"])]
        propias = [a for a in propias if self.en_periodo(a.get("escena"), f) and a["capa"] not in f.ocultar]
        clave = lambda a: (self.puesto.get(a.get("escena"), -1), a.get("linea", 0))  # noqa: E731
        bloques = []
        datos = self._otros_nombres(x)
        if x["tipo"] == "personaje":
            if x.get("nace"):
                datos.append([f"Nace: {x['nace']}"])
            for t, de, cual, valor, fh in self.h.datos:
                if de == x["clave"]:
                    datos.append([f"{cual}: {valor}" + (f" (desde {self.dicha(fh.escena, True)})" if fh.escena else "")])
            for a, b, fh in self.h.identidades:
                if x["clave"] in (a, b):
                    datos.append(["Es la misma persona que ", self.ir("personaje:" + (b if x["clave"] == a else a)),
                                  "; el lector lo descubre en ", self.ir(self.id_escena(fh.escena),
                                                                         self.dicha(fh.escena, True))])
            psique = [(t, txt, fh) for p, t, txt, fh in self.h.psique if p == x["clave"]]
            if psique:
                bloques.append({"h": "Por dentro", "lineas": [[f"{NOMBRE_PSIQUE.get(t, t)}: {txt}"] for t, txt, _ in psique]})
            giros = [(v, t, txt, por, fh) for v, p, t, txt, por, fh in self.h.giros if p == x["clave"]]
            if giros:
                bloques.append({"h": "Lo que cambia por dentro", "lineas": [
                    [f"{v} su {t} «{txt}»" + (f" porque {por}" if por else "") + " · ",
                     self.ir(self.id_escena(fh.escena), self.dicha(fh.escena))] for v, t, txt, por, fh in giros]})
            muere = next((a for a in propias if a["tipo"] == "muere"), None)
            if muere:
                cuando = self.cuando(muere["escena"])
                datos.append(["Muere en ", self.ir(self.id_escena(muere["escena"]), self.dicha(muere["escena"], True)),
                              f": {cuando}" if cuando else ""])
        elif x["tipo"] == "objeto":
            datos += self._donde_acaba(ident)
        elif x["tipo"] == "lugar":
            for t, de, cual, valor, fh in self.h.datos:
                if de == x["clave"]:
                    datos.append([f"{cual}: {valor}"])
        elif x["tipo"] in ("secreto", "hilo", "suceso"):
            datos.append([x["nombre"]])
            if x["tipo"] == "hilo" and not any(a["tipo"] == "cierra" for a in propias):
                datos.append([f"No se resuelve en esta {'saga' if self.saga else 'historia'}: queda abierto" +
                              (f". El escritor lo deja así a propósito: {x['abierto']}" if x.get("abierto") else "")])
        if datos:
            bloques.insert(0, {"h": "Ficha", "lineas": datos})
        sale = sorted({a["escena"] for a in propias if a.get("escena") is not None and a["escena"] in self.lectura},
                      key=self.lectura.index)
        if sale and self.saga:  # en una saga, por libros: así se ve su recorrido por la obra
            por_libro = defaultdict(list)
            for e in sale:
                por_libro[self.libro_de(e)].append(e)
            bloques.append({"h": f"Sale en {_n(len(por_libro), 'libro')}, {_n(len(sale), 'escena')}",
                            "lineas": [[self.ir(f"libro:{b}"), f": {_n(len(es), 'escena')} · "] +
                                       sum(([self.ir(self.id_escena(e), self.en_libro(e)[1]), " "] for e in es), [])
                                       for b, es in por_libro.items()]})
        elif sale:
            bloques.append({"h": f"Sale en {_n(len(sale), 'escena')}",
                            "lineas": [sum(([self.ir(self.id_escena(e), e), " "] for e in sale), [])]})
        for capa in CAPAS:
            suyas = sorted([a for a in propias if a["capa"] == capa and not (a["tipo"] == "está" and x["tipo"] ==
                                                                              "personaje")], key=clave)
            if suyas:
                bloques.append({"h": CAPAS[capa], "lineas": [self._linea_arista(a, ident) for a in suyas]})
        if x["tipo"] == "personaje" and self.lectura:
            fin = self.estado(self.lectura[-1])["personajes"]
            fin = next((fin[p] for p in self.n.nombres(x["clave"]) if p in fin), {})
            ultima = self.cronologia[-1]
            sabe_fin = sorted(self.saber_antes(ultima).get(x["clave"], set()) |
                              {s for v, p, s, o, _ in self.h.escenas[ultima].saberes
                               if v == "descubre" and self.n.es(p, x["clave"]) or any(self.n.es(q, x["clave"]) for q in o)})
            fila = []
            if fin.get("lleva"):
                fila.append(["Lleva: "] + sum(([self.ir("objeto:" + o), ", "] for o in fin["lleva"]), [])[:-1])
            if sabe_fin:
                fila.append(["Sabe: "] + sum(([self.ir("secreto:" + s, s), ", "] for s in sabe_fin), [])[:-1])
            for s, v in (fin.get("cree") or {}).items():
                if s not in sabe_fin:
                    fila.append(["De ", self.ir("secreto:" + s, s), f" sigue creyendo {g.decir_version(v, x['clave'])}"])
            if fila:
                bloques.append({"h": "Al empezar la última escena", "lineas": fila})
        return {"titulo": x["nombre"], "subtitulo": TIPOS[x["tipo"]].capitalize() +
                (f" · {x['clave']}" if x["nombre"] != x["clave"] else ""),
                "bloques": bloques, "_grafo": (nodos, aristas), "migas": [self.ir("historia", self.titulo)],
                "foco": ident}

    def _otros_nombres(self, x):
        """«En los libros 6 y 7 se llama Emilio»."""
        if not x.get("tambien"):
            return []
        suyos = self.saga.nombrados.get(x["clave"], {})
        lineas = []
        for otro in sorted(x["tambien"], key=lambda o: suyos.get(o) or [0]):
            ns = suyos.get(otro)
            lineas.append([(f"En {'el libro' if len(ns) == 1 else 'los libros'} {con_y(map(str, ns))} se llama {otro}"
                            if ns else f"También se llama {otro}")])
        return lineas

    def _donde_acaba(self, ident):
        """Quién tiene un objeto, o dónde está, cuando acaba la historia."""
        pasos = [a for a in self.aristas if ident in (a["de"], a["a"]) and a["tipo"] in
                 ("de", "en", "coge", "pasa a", "queda en", "deja", "destruye")]
        if not pasos:
            return []
        a = max(pasos, key=lambda a: (self.puesto.get(a.get("escena"), -1), a.get("linea", 0), a["tipo"] == "queda en"))
        if a["tipo"] in ("deja", "destruye"):
            return [["Al final: " + ("se destruye" if a["tipo"] == "destruye" else "no lo tiene nadie"), ", en ",
                     self.ir(self.id_escena(a["escena"]), self.dicha(a["escena"], True))]]
        quien = a["de"] if a["tipo"] == "coge" else a["a"]
        fila = ["Al final está en " if self.nodos[quien]["tipo"] == "lugar" else "Al final lo tiene ", self.ir(quien)]
        if a.get("escena") is not None:
            fila += [", desde ", self.ir(self.id_escena(a["escena"]), self.dicha(a["escena"], True))]
        return [fila]

    def _v_relacion(self, args, f):
        a, b = (args or "").split("|", 1) if "|" in (args or "") else (args, None)
        for i in (a, b):
            if i not in self.nodos:
                raise ErrorGrafo(f"no hay nada que se llame «{i}»")
        entre = [x for x in self.aristas if {x["de"], x["a"]} == {a, b} and self.en_periodo(x.get("escena"), f)]
        escenas_a = {x["escena"] for x in self.aristas if a in (x["de"], x["a"]) and x.get("escena") is not None}
        escenas_b = {x["escena"] for x in self.aristas if b in (x["de"], x["a"]) and x.get("escena") is not None}
        juntas = sorted((escenas_a & escenas_b) & set(self.lectura), key=self.lectura.index)
        juntas = [e for e in juntas if self.en_periodo(e, f)]
        nodos = [self.breve(a, foco=True), self.breve(b, foco=True)] + [self.breve(self.id_escena(e)) for e in juntas]
        aristas = list(entre) + [x for x in self.aristas if x.get("escena") in juntas and x["tipo"] == "está"
                                 and x["a"] in (a, b) and x["de"] == self.id_escena(x["escena"])]
        bloques = []
        sienten = [x for x in entre if x["tipo"] == "vínculo"]
        otras = [x for x in entre if x["tipo"] != "vínculo"]
        if otras:
            bloques.append({"h": "Lo que los une", "lineas": [self._linea_arista(x) for x in otras]})
        if sienten:  # paso a paso: «Clara hacia Inés. Al principio: devoción… → Desde la escena 13: simpatía…»
            lineas = []
            for de, hacia in dict.fromkeys((x["de"], x["a"]) for x in sienten):
                pasos = sorted((x for x in sienten if x["de"] == de), key=lambda x: self.lectura.index(x["escena"])
                               if x.get("escena") in self.lectura else -1)
                fila = [self.ir(de), " hacia ", self.ir(hacia), ". "]
                for n, x in enumerate(pasos):
                    donde = ["Desde ", self.ir(self.id_escena(x["escena"]), self.dicha(x["escena"], True))] \
                        if x.get("escena") is not None else ["Al principio"]
                    fila += ([" → "] if n else []) + donde + [": " + self._siente(x)] + \
                        ([f" (porque {x['porque']})"] if x.get("porque") else [])
                lineas.append(fila)
            bloques.append({"h": "Lo que sienten y cómo cambia", "lineas": lineas})
        if juntas:
            bloques.append({"h": f"Juntos en {_n(len(juntas), 'escena')}",
                            "lineas": [sum(([self.ir(self.id_escena(e), e), " "] for e in juntas), [])]})
        if not bloques:
            bloques.append({"h": "Nada todavía", "lineas": [["No hay nada que los una directamente."]]})
        return {"titulo": con_y([self.nodos[a]["nombre"], self.nodos[b]["nombre"]]), "subtitulo": "Lo que une a los dos",
                "bloques": bloques, "_grafo": (nodos, aristas), "migas": [self.ir("historia", self.titulo)]}

    # --- buscar ----------------------------------------------------------------------------------------------------

    def buscar(self, q, limite=20):
        q = _llano(q).strip()
        if not q:
            return []
        salida = []
        for x in self.nodos.values():
            if x["tipo"] == "capa":
                continue
            textos = [_llano(t) for t in (x["nombre"], x["clave"], *x.get("tambien", ()))]
            if any(q in t for t in textos):
                exacto = any(t == q or t.startswith(q) for t in textos)
                salida.append((0 if exacto else 1, list(TIPOS).index(x["tipo"]), _llano(x["nombre"]), x))
        salida.sort(key=lambda t: t[:3])
        return [{"id": x["id"], "tipo": TIPOS[x["tipo"]], "nombre": x["nombre"] +
                 (f" (también {con_y(x['tambien'])})" if x.get("tambien") else "")} for *_, x in salida[:limite]]


# --- exportar -----------------------------------------------------------------------------------------------------

_MERMAID = {"#": "#35;", '"': "#quot;", "<": "#lt;", ">": "#gt;", "&": "#amp;"}


def texto_mermaid(s):
    s = re.sub(r"\s+", " ", str(s if s is not None else ""))
    return "".join(_MERMAID.get(c, c) for c in s)


def _mid(i):
    return "n_" + "".join(c if c.isascii() and (c.isalnum() or c == "_") else f"_{ord(c):x}_" for c in i)


def a_mermaid(vista):
    gr, texto = vista["grafo"], texto_mermaid
    lineas = ["flowchart LR"]
    grupos = defaultdict(list)
    for n in gr["nodos"]:
        grupos[n.get("capa") or ""].append(n)
    for capa, propios in grupos.items():
        lineas.append(f'  subgraph g_{capa}["{texto(CAPAS.get(capa, capa))}"]')
        for n in propios:
            lineas.append(f'    {_mid(n["id"])}["{texto(n["nombre"])}"]')
        lineas.append("  end")
    for a in gr["aristas"]:
        lineas.append(f'  {_mid(a["de"])} -->|"{texto(a["tipo"])}"| {_mid(a["a"])}')
    return "\n".join(lineas) + "\n"


def a_dot(vista):
    gr = vista["grafo"]
    q = lambda s: '"' + str(s if s is not None else "").replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
    # newrank: sin él, Graphviz pierde aristas entre grupos («trouble in init_rank»)
    lineas = [f"digraph {q(vista.get('titulo', 'grafo'))} {{", "  rankdir=LR;", "  newrank=true;",
              "  node [shape=box, fontname=Helvetica];"]
    grupos = defaultdict(list)
    for n in gr["nodos"]:
        grupos[n.get("capa") or ""].append(n)
    for i, (capa, propios) in enumerate(grupos.items()):
        lineas += [f"  subgraph cluster_{i} {{", f"    label={q(CAPAS.get(capa, capa))};"]
        for n in propios:
            lineas.append(f"    {q(n['id'])} [label={q(n['nombre'])}];")
        lineas.append("  }")
    for a in gr["aristas"]:
        lineas.append(f"  {q(a['de'])} -> {q(a['a'])} [label={q(a['tipo'])}];")
    lineas.append("}")
    return "\n".join(lineas) + "\n"


def a_graphml(vista):
    gr = vista["grafo"]
    x = lambda s: xml_escape(str(s if s is not None else ""), {'"': "&quot;"})  # noqa: E731
    lineas = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
              '  <key id="tipo" for="node" attr.name="tipo" attr.type="string"/>',
              '  <key id="nombre" for="node" attr.name="nombre" attr.type="string"/>',
              '  <key id="ncapa" for="node" attr.name="capa" attr.type="string"/>',
              '  <key id="etipo" for="edge" attr.name="tipo" attr.type="string"/>',
              '  <key id="ecapa" for="edge" attr.name="capa" attr.type="string"/>',
              '  <key id="datos" for="edge" attr.name="datos" attr.type="string"/>',
              f'  <graph id="{x(vista.get("vista", "grafo"))}" edgedefault="directed">']
    for n in gr["nodos"]:
        lineas.append(f'    <node id="{x(n["id"])}"><data key="tipo">{x(n["tipo"])}</data>'
                      f'<data key="nombre">{x(n["nombre"])}</data><data key="ncapa">{x(n.get("capa"))}</data></node>')
    for i, a in enumerate(gr["aristas"]):
        extra = {k: v for k, v in a.items() if k not in ("de", "a", "tipo", "capa")}
        lineas.append(f'    <edge id="e{i}" source="{x(a["de"])}" target="{x(a["a"])}">'
                      f'<data key="etipo">{x(a["tipo"])}</data><data key="ecapa">{x(a.get("capa"))}</data>'
                      f'<data key="datos">{x(json.dumps(extra, ensure_ascii=False, sort_keys=True))}</data></edge>')
    lineas += ["  </graph>", "</graphml>"]
    return "\n".join(lineas) + "\n"


CONTEXTO_JSONLD = {"@vocab": "urn:ghostwriter:vocab#", "gw": "urn:ghostwriter:vocab#", "id": "@id", "type": "@type",
                   "nombre": "gw:nombre", "tipo": "gw:tipo", "capa": "gw:capa",
                   "sujeto": {"@id": "gw:sujeto", "@type": "@id"}, "objeto": {"@id": "gw:objeto", "@type": "@id"},
                   "predicado": "gw:predicado"}


def a_jsonld(vista):
    """La vista como JSON-LD: cada nodo con su URN y cada arista como una afirmación con sus datos (escena, línea,
    cita). El contexto va dentro: no hay que descargar nada."""
    gr = vista["grafo"]
    urn = lambda i: "urn:ghostwriter:" + quote(str(i), safe="")  # noqa: E731
    datos = [{"id": urn(n["id"]), "type": "Nodo", "gw:identificador": n["id"], "nombre": n["nombre"],
              "tipo": n["tipo"], "capa": n.get("capa")} for n in gr["nodos"]]
    for i, a in enumerate(gr["aristas"]):
        extra = {f"gw:{k}": v for k, v in a.items() if k not in ("de", "a", "tipo") and v is not None}
        datos.append({"id": f"urn:ghostwriter:afirmacion:{vista.get('vista', 'grafo')}:{i}", "type": "Afirmacion",
                      "sujeto": urn(a["de"]), "predicado": a["tipo"], "objeto": urn(a["a"]), **extra})
    return json.dumps({"@context": CONTEXTO_JSONLD, "@graph": datos}, ensure_ascii=False, indent=2) + "\n"


def a_texto(vista):
    plano = lambda trozos: "".join(t if isinstance(t, str) else t["t"] for t in trozos)  # noqa: E731
    lineas = [vista["titulo"], vista.get("subtitulo", "")]
    for b in vista.get("bloques", []):
        lineas += ["", b["h"]] + ["  " + plano(l) for l in b["lineas"]]
    return "\n".join(x for x in lineas if x is not None) + "\n"


EXPORTADORES = {"mermaid": a_mermaid, "dot": a_dot, "graphml": a_graphml, "jsonld": a_jsonld, "texto": a_texto,
                "json": lambda v: json.dumps(v, ensure_ascii=False, indent=2, default=sorted) + "\n"}
EXTENSION = {"mermaid": "mmd", "dot": "dot", "graphml": "graphml", "jsonld": "jsonld", "json": "json", "texto": "txt"}


def decir_epoca(anios):
    return f"En {anios[0]}" if anios[0] == anios[1] else f"Entre {anios[0]} y {anios[1]}"


def destino(ident):
    """Qué vista abre un identificador del grafo: «historia», «revisar», «capa:tiempo», «escena:8», «impacto:escena:8»,
    «historial:personaje:Clara», «personaje:Clara»…"""
    ident = str(ident or "historia").strip()
    if ident in ("historia", "revisar"):
        return ident, None
    tipo, _, clave = ident.partition(":")
    if not clave:
        raise ErrorGrafo(f"«{ident}» no es un identificador del grafo: se escriben tipo:nombre, como escena:8")
    if tipo in ("impacto", "historial", "capa", "capitulo", "relacion"):
        return tipo, clave
    if tipo in ("escena", "trasfondo"):
        return "escena", clave
    return "ficha", ident


def a_ia(vista):
    """La vista en texto para un modelo: como la lee el escritor y, detrás de cada enlace, a dónde lleva entre
    corchetes, para que pueda seguir consultando. Un secreto, un hilo o un suceso se escribe entero solo la primera
    vez; después, por su nombre corto."""
    dichos = {vista.get("foco")}

    def plano(trozos):
        salida = []
        for t in trozos:
            if isinstance(t, str):
                salida.append(t)
            elif t.get("ir"):
                texto = t["t"]
                if t["ir"].startswith(("secreto:", "hilo:", "suceso:")):
                    texto = t["ir"].partition(":")[2] if t["ir"] in dichos else texto
                    dichos.add(t["ir"])
                elif t["ir"].startswith("escena:") and re.fullmatch(r"\d+\w*", texto):
                    texto = f"escena {texto}"
                salida.append(f"{texto} [{t['ir']}]")
            elif t.get("editar") is None:
                salida.append(t.get("t", ""))
        return "".join(salida).rstrip(" ·")
    lineas = [vista["titulo"], vista.get("subtitulo") or ""]
    for b in vista.get("bloques", []):
        lineas += ["", b["h"]] + ["  " + plano(l) for l in b["lineas"]]
    if vista.get("enlaces"):
        lineas += ["", "Ir a: " + ", ".join(f"{e['t']} [{e['ir']}]" for e in vista["enlaces"])]
    return "\n".join(lineas).strip() + "\n"


def exportar(vista, formato):
    if formato not in EXPORTADORES:
        raise ErrorGrafo(f"no sé exportar a «{formato}»: {', '.join(EXPORTADORES)}")
    return EXPORTADORES[formato](vista)


# --- desde la terminal ----------------------------------------------------------------------------------------------

def saga_local(eid):
    """La escena L2-3 dicha en su libro: «3»."""
    m = re.fullmatch(r"L\d+-(.+)", str(eid))
    return m[1] if m else str(eid)


def de_archivo(ruta):
    """El grafo de una historia en disco: su .ghost con las anotaciones de su manuscrito."""
    import anotaciones
    import extraer
    ruta = Path(ruta)
    ghost = g.leer_archivo(ruta)
    h = g.leer(ghost)
    md = ""
    if h.manuscrito:
        camino = ruta.parent / h.manuscrito[0]
        md = camino.read_text(encoding="utf-8") if camino.is_file() else ""
    texto, _ = anotaciones.combinar(ghost, md)
    n = g.Nucleo(g.leer(texto))
    prosa = dict(extraer.partir(anotaciones.limpiar(md))) if md else {}
    return Grafo(n, prosa, ruta.name)


def main(argv=None):
    p = argparse.ArgumentParser(description="El grafo de grafos de una historia: vistas para navegarla y exportarla.")
    p.add_argument("archivo")
    p.add_argument("vista", nargs="?", default="historia", choices=VISTAS)
    p.add_argument("args", nargs="?", help="la capa, el capítulo, la escena, el nodo (personaje:Clara) o A|B")
    p.add_argument("--desde")
    p.add_argument("--hasta")
    p.add_argument("--ocultar", default="", help="capas o tipos separados por comas")
    p.add_argument("--profundidad", default=1)
    p.add_argument("--formato", default="texto", choices=list(EXPORTADORES))
    p.add_argument("--buscar")
    a = p.parse_args(argv)
    try:
        gr = de_archivo(a.archivo)
        if a.buscar is not None:
            for x in gr.buscar(a.buscar):
                print(f"{x['id']}\t{x['tipo']}\t{x['nombre']}")
            return 0
        v = gr.ver(a.vista, a.args, Filtro(a.desde, a.hasta, a.ocultar, a.profundidad))
        sys.stdout.write(exportar(v, a.formato))
        return 0
    except (ErrorGrafo, g.ErrorGhost, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
