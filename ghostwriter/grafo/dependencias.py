"""Qué escenas dependen de algo: las que hay que releer si cambia."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo.elementos import DICHO, EN_ESCENA, ErrorGrafo

# Lo que solo ordena el libro o se deduce de las fechas: no es un hecho que dependa de nada.
ORDEN = {"contiene", "sigue", "luego"}
# Lo que no forma parte de lo que dice una arista.
FUERA_DE_FIRMA = {"de", "a", "tipo", "capa", "escena", "linea", "cita", "veces", "escenas", "deducida"}
TIEMPO = {"antes de", "durante"}
# Estar en una escena o que pase en un lugar no cambia nada para las escenas de después; lo demás sí: morir, sufrir,
# presentarse, un objeto que cambia de manos, un secreto que se cuenta, un hilo que se abre o un suceso.
NO_CAMBIA = ORDEN | TIEMPO | {"está", "pasa en", "dentro de", "viaje"}
COSAS = ("objeto", "secreto", "hilo", "suceso", "tema")
LARGO = 70  # letras de un motivo


def firma(arista):
    """Lo que dice una arista, sin dónde está escrita."""
    detalle = tuple(sorted((k, str(v)) for k, v in arista.items() if k not in FUERA_DE_FIRMA))
    return arista["de"], arista["a"], arista["tipo"], str(arista.get("escena")), detalle


def es_escena(grafo, ident):
    return grafo.nodos.get(ident, {}).get("tipo") in ("escena", "trasfondo")


def orden_del_libro(grafo):
    """Para ordenar escenas como se leen; los trasfondos, al final y por fecha."""
    puesto = {escena: i for i, escena in enumerate(grafo.lectura)}
    return lambda escena: (puesto.get(escena, len(puesto) + grafo.puesto.get(escena, 0)), str(escena))


def dependientes(grafo, ident):
    """{escena: [motivos]} con las escenas que hay que releer si cambia algo de `ident`."""
    if ident not in grafo.nodos or grafo.nodos[ident]["tipo"] in ("capa", "historia", "capitulo"):
        raise ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
    busca = _Busqueda(grafo, ident)
    if es_escena(grafo, ident):
        tocados = busca.lo_que_cambia()
        busca.donde_vuelve_a_salir(tocados)
        busca.fechas_atadas()
        busca.por_las_reglas(tocados)
    else:
        busca.donde_sale()
    return dict(busca.motivos)


class _Busqueda:
    def __init__(self, grafo, ident):
        self.grafo, self.ident = grafo, ident
        self.escena = grafo.nodos[ident]["clave"]  # solo si el nodo es una escena
        self.motivos = defaultdict(list)

    def _anotar(self, escena, motivo):
        if motivo not in self.motivos[escena]:
            self.motivos[escena].append(motivo)

    def _tipo(self, ident):
        return self.grafo.nodos[ident]["tipo"]

    def donde_sale(self):
        for arista in self.grafo.aristas:
            if (
                self.ident in (arista["de"], arista["a"])
                and arista.get("escena") is not None
                and arista["tipo"] not in ORDEN | TIEMPO
            ):
                self._anotar(arista["escena"], frase(self.grafo, arista))

    def lo_que_cambia(self):
        """{nodo: "todo" | "sin estar"}: lo que la escena deja distinto (alguien muere, un objeto cambia de manos, se
        cuenta un secreto…) y desde qué clase de hechos importa después.

        Si el cambio es de una cosa, cuenta esa cosa, no quien la toca. Si es de un personaje, cuenta lo que hace
        después; si muere, también que vuelva a salir."""
        tocados = {}
        for arista in self.grafo.aristas:
            if arista.get("escena") != self.escena or arista["tipo"] in NO_CAMBIA:
                continue
            extremos = (arista["de"], arista["a"])
            cosas = [ident for ident in extremos if self._tipo(ident) in COSAS]
            for ident in cosas:
                tocados[ident] = "todo"
            for ident in () if cosas else extremos:
                if self._tipo(ident) == "personaje" and tocados.get(ident) != "todo":
                    tocados[ident] = "todo" if arista["tipo"] == "muere" else "sin estar"
        tocados.pop(self.ident, None)
        return tocados

    def donde_vuelve_a_salir(self, tocados):
        """Las escenas posteriores donde vuelve a salir lo que ha cambiado."""
        ahora = self.grafo.puesto.get(self.escena, -1)
        for arista in self.grafo.aristas:
            otra = arista.get("escena")
            if otra is None or self.grafo.puesto.get(otra, -1) <= ahora or arista["tipo"] in ORDEN | TIEMPO:
                continue
            importa = ("todo",) if arista["tipo"] == "está" else ("todo", "sin estar")
            if any(tocados.get(ident) in importa for ident in (arista["de"], arista["a"])):
                self._anotar(otra, frase(self.grafo, arista))

    def fechas_atadas(self):
        """Las escenas que van respecto a esta (tras, durante), en los dos sentidos."""
        for arista in self.grafo.aristas:
            if arista["tipo"] in TIEMPO and self.ident in (arista["de"], arista["a"]):
                otra = arista["a"] if arista["de"] == self.ident else arista["de"]
                self._anotar(self.grafo.nodos[otra]["clave"], f"su fecha va respecto a esta escena ({arista['tipo']})")

    def por_las_reglas(self, tocados):
        """Lo que pasa aquí puede causar o impedir lo que pasa en otra escena."""
        nodos, aristas = self.grafo.nodos, self.grafo.aristas
        sucesos = {ident for ident in tocados if self._tipo(ident) == "suceso"}
        for regla in aristas:
            if regla["tipo"] not in ("causa", "puede", "impide") or regla["de"] not in sucesos:
                continue
            motivo = f"la regla: {nodos[regla['de']]['nombre']} {regla['tipo']} {nodos[regla['a']]['nombre']}"
            for arista in aristas:
                if arista["a"] == regla["a"] and arista["tipo"] in ("ocurre", "evita"):
                    if arista.get("escena") not in (None, self.escena):
                        self._anotar(arista["escena"], motivo)


def frase(grafo, arista):
    """La arista en pocas palabras, sin la escena: «Julia sale», «Clara descubre copia», «cuaderno pasa a Tomás»."""
    de, a, tipo = _nombre(grafo, arista["de"]), _nombre(grafo, arista["a"]), arista["tipo"]
    if es_escena(grafo, arista["de"]) and tipo in EN_ESCENA:
        texto = f"{a} {EN_ESCENA[tipo]}"
    elif es_escena(grafo, arista["a"]):
        texto = f"{de} {tipo}"
    elif tipo == "vínculo":
        texto = f"cambia lo que {de} siente por {a}"
    else:
        texto = f"{de} {DICHO.get(tipo, tipo)} {a}"
    return texto if len(texto) <= LARGO else texto[: LARGO - 1] + "…"


def _nombre(grafo, ident):
    nodo = grafo.nodos[ident]
    if nodo["tipo"] == "lector":
        return "el lector"
    return f"«{nodo['nombre']}»" if nodo["tipo"] in ("secreto", "hilo", "suceso", "tema") else nodo["nombre"]
