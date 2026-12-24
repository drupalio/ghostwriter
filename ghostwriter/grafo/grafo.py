"""La historia como un grafo de grafos: capas que comparten nodos."""

from __future__ import annotations

import re
from pathlib import Path

from ghostwriter.grafo import construccion, frases, recorte
from ghostwriter.grafo.elementos import (
    CASA,
    TIPOS,
    VISTAS,
    ErrorGrafo,
)
from ghostwriter.grafo.filtro import Filtro
from ghostwriter.grafo.vistas.tabla import VER
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import CONFIRMADO
from ghostwriter.saga import referencias


class Grafo:
    """Los nodos (personaje:Clara, escena:5, lugar:Taller…) y las aristas de cada capa, con la escena y la línea del
    .ghost que las dicen. Un nodo está en todas las capas donde tiene aristas: esos son los puentes."""

    def __init__(self, nucleo, prosa=None, archivo=None, saga=None, archivos=None):
        """`saga`: los libros unidos (saga.Unida) si es una saga; `archivos`: {número de libro: su .ghost}."""
        self.nucleo, self.historia, self.libro = nucleo, nucleo.historia, nucleo.libro
        self.archivo = archivo
        self.saga = saga
        self.archivos = archivos or ({libro.numero: libro.ruta for libro in saga.libros} if saga else {})
        self.titulo = self.libro.titulo if self.libro.titulo != "Sin título" else Path(archivo or "historia").stem
        self.prosa = prosa or {}
        self.nodos, self.aristas = {}, []
        self.lectura = list(self.libro.escenas)  # orden del libro
        self.cronologia = list(nucleo.cronologia)  # orden de la historia (con los trasfondos)
        self.puesto = {e: i for i, e in enumerate(self.cronologia)}
        construccion.construir(self)
        construccion.poner_capas(self)
        for otro in saga.saga.mismos if saga else ():  # los otros nombres que lleva en algún libro
            for tipo in ("personaje", "lugar", "objeto"):
                nodo = self.nodos.get(f"{tipo}:{saga.saga.nombre(otro)}")
                if nodo:
                    nodo.setdefault("tambien", []).append(otro)

    # --- construir -----------------------------------------------------------------------------------------------

    def libro_de(self, escena):
        """El número de libro de una escena de la saga (None fuera de una saga)."""
        return self.saga.libro_de(escena) if self.saga else None

    def libro_del_capitulo(self, titulo):
        m = re.match(r"L(\d+) · ", titulo or "")
        return int(m[1]) if m else None

    def en_libro(self, eid):
        """(archivo del libro, escena en ese libro) de una escena de la saga; fuera de una saga, (None, eid)."""
        if not self.saga:
            return None, eid
        en_libro = referencias.de_escena(eid)
        if not en_libro:
            return None, eid
        numero, escena = en_libro
        return self.archivos.get(numero), escena

    def dicha(self, ident, la=False):
        """Una escena, dicha para leerla: «escena 8», o «trasfondo «Muere Vidal»» si pasó y no se cuenta en el libro."""
        if ident not in self.historia.trasfondos:
            return ("la " if la else "") + f"escena {ident}"
        n = self.libro_de(ident)
        return (
            ("el " if la else "")
            + f"trasfondo «{self.historia.trasfondos[ident].titulo}»"
            + (f" de «{self.saga.titulos[n]}»" if n else "")
        )

    def id_escena(self, ident):
        return ("trasfondo:" if ident in self.historia.trasfondos else "escena:") + str(ident)

    def nodo(self, tipo, clave, nombre=None, **extra):
        ident = clave if tipo in ("historia", "lector") else f"{tipo}:{clave}"
        if ident not in self.nodos:
            self.nodos[ident] = {
                "id": ident,
                "tipo": tipo,
                "clave": clave,
                "nombre": nombre or clave,
                "capa": CASA[tipo],
                **extra,
            }
        elif extra:
            self.nodos[ident].update(extra)
        return ident

    def arista(self, de, a, tipo, capa, hecho=None, escena=None, **extra):
        arista = {
            "de": de,
            "a": a,
            "tipo": tipo,
            "capa": capa,
            "escena": escena if escena is not None else (hecho.escena if hecho else None),
        }
        if hecho is not None:
            arista["linea"] = hecho.linea
            if hecho.cita:
                arista["cita"] = hecho.cita
            if hecho.certeza != CONFIRMADO:
                arista["certeza"] = hecho.certeza
        arista.update({campo: valor for campo, valor in extra.items() if valor not in (None, [], "")})
        self.aristas.append(arista)

    # --- vistas ----------------------------------------------------------------------------------------------------

    def ver(self, vista="historia", args=None, filtro=None):
        filtro = filtro or Filtro()
        if vista not in VISTAS:
            raise ErrorGrafo(f"no hay vista «{vista}»: hay {', '.join(VISTAS)}")
        return self.terminar(VER[vista](self, args, filtro), vista, args, filtro)

    def terminar(self, datos, vista, args, filtro):
        """Lo común a todas las vistas: de qué historia es, con qué filtros, y el grafo ya filtrado."""
        datos.update({"vista": vista, "args": args, "historia": self.titulo, "filtros": filtro.como_dict()})
        if self.saga and datos.get("escena") and "abrir" not in datos:
            archivo, local = self.en_libro(datos["escena"])
            datos["abrir"] = {"archivo": archivo, "escena": local}
        leer = None
        if self.saga:
            datos["saga"] = True
            leer = frases.para_leer(self, datos)
        datos["grafo"] = recorte.limitar(self, *datos.pop("_grafo"), filtro)
        if leer:
            datos["grafo"]["nodos"] = [dict(nodo, nombre=leer(nodo["nombre"])) for nodo in datos["grafo"]["nodos"]]
        return datos

    # --- buscar ----------------------------------------------------------------------------------------------------

    def buscar(self, busca, limite=20):
        busca = sintaxis.llano(busca).strip()
        if not busca:
            return []
        hallados = []
        for nodo in self.nodos.values():
            if nodo["tipo"] == "capa":
                continue
            textos = [sintaxis.llano(texto) for texto in (nodo["nombre"], nodo["clave"], *nodo.get("tambien", ()))]
            if any(busca in texto for texto in textos):
                exacto = any(texto == busca or texto.startswith(busca) for texto in textos)
                hallados.append(
                    (0 if exacto else 1, list(TIPOS).index(nodo["tipo"]), sintaxis.llano(nodo["nombre"]), nodo)
                )
        hallados.sort(key=lambda hallado: hallado[:3])
        return [
            {
                "id": nodo["id"],
                "tipo": TIPOS[nodo["tipo"]],
                "nombre": nodo["nombre"]
                + (f" (también {sintaxis.con_y(nodo['tambien'])})" if nodo.get("tambien") else ""),
            }
            for *_, nodo in hallados[:limite]
        ]
