"""Qué usa cada libro de los demás: lo que da por hecho de sus personajes, objetos, secretos e hilos."""

from __future__ import annotations

from ghostwriter.grafo import tiempo
from ghostwriter.lenguaje.vocabulario import DE_HILO, DE_OBJETO
from ghostwriter.saga import antecedentes, referencias

# En qué argumento va el secreto
DE_SECRETO = dict.fromkeys(("descubre", "menciona", "revela", "version", "soliloquio", "aparte", "lector", "sabe"), 1)


def lecturas(unida, nucleo, grafo):
    """({libro: {clave: valor}}, {libro: {clave: [sus escenas donde lo usa]}}). La clave dice qué se lee («vida|Refugio»)
    y el valor, cómo está cada vez que el libro lo usa, sin repetir: [«vive», «muere en 1902»]."""
    valores, donde = {}, {}
    for libro in unida.libros:
        leido = _Libro(unida, nucleo, grafo, libro.numero)
        leido.escena_a_escena()
        leido.las_fichas()
        valores[libro.numero], donde[libro.numero] = leido.valores, leido.donde
    return valores, donde


class _Libro:
    def __init__(self, unida, nucleo, grafo, numero):
        self.unida, self.nucleo, self.grafo, self.numero = unida, nucleo, grafo, numero
        self.historia = nucleo.historia
        self.escenas = [self._escena(e) for e in nucleo.cronologia if unida.libro_de(e) == numero]
        self.usa = {escena.id: _nombrados(self.historia, escena) for escena in self.escenas}
        self.gente = {personaje for usa in self.usa.values() for personaje in usa["personaje"]}
        self.valores, self.donde = {}, {}

    def _escena(self, ident):
        return self.historia.escenas.get(ident) or self.historia.trasfondos[ident]

    def _leer(self, clave, valor, escena=None):
        valores, donde = self.valores.setdefault(clave, []), self.donde.setdefault(clave, [])
        if not valores or valores[-1] != valor:
            valores.append(valor)
        if escena is not None and escena not in donde:
            donde.append(escena)

    def escena_a_escena(self):
        """Cómo está cada cosa que el libro usa, al empezar la escena en la que la usa."""
        uno = lambda personaje: self.nucleo.uno.get(personaje, personaje)
        for escena in self.escenas:
            usa, situacion = self.usa[escena.id], self.nucleo.situacion.get(escena.id, {})
            lector = self.nucleo.lector.get(escena.id)
            en_libro = referencias.de_escena(escena.id)[1]
            for personaje in sorted(usa["personaje"]):
                x = situacion.get(personaje, {})
                muerte = x.get("muerto")
                vida = f"muere|{tiempo.cuando(self.grafo, muerte) or ''}" if muerte else "vive"
                self._leer(f"vida|{personaje}", vida, en_libro)
                self._leer(f"heridas|{personaje}", sorted(x.get("sufre", [])), en_libro)
            for objeto in sorted(usa["objeto"]):
                llevan = {uno(personaje) for personaje, x in situacion.items() if objeto in x.get("lleva", [])}
                self._leer(f"objeto|{objeto}", sorted(llevan), en_libro)
            saben = antecedentes.sabe_al_empezar(self.nucleo, escena.id) if usa["secreto"] else ()
            for secreto in sorted(usa["secreto"]):
                quienes = {uno(personaje) for personaje, x in saben if x == secreto and personaje in self.gente}
                if lector and secreto in lector["sabe"]:
                    quienes.add("")  # el lector
                self._leer(f"saber|{secreto}", sorted(quienes), en_libro)
                self._leer(f"secreto|{secreto}", self.historia.secretos[secreto], en_libro)
            for hilo in sorted(usa["hilo"]) if lector else ():
                self._leer(f"hilo|{hilo}", hilo in lector["hilos"], en_libro)
                self._leer(f"pregunta|{hilo}", self.historia.hilos[hilo], en_libro)

    def las_fichas(self):
        """Lo que no es de una escena concreta: nacimientos, parentescos, vínculos y datos de su gente."""
        historia = self.historia
        ultimo = lambda lista, es: antecedentes.ultimo(lista, es, self.unida, self.numero)
        for personaje in sorted(self.gente):
            nace = historia.personajes.get(personaje)
            if nace:
                self._leer(f"nace|{personaje}", [nace[0].isoformat(), nace[1].isoformat()])
        for a, relacion, b, _ in historia.relaciones:
            if a in self.gente and b in self.gente:
                self._leer(f"relacion|{a}|{b}", relacion)
        for par in sorted({(a, b) for e in self.escenas for a in e.presentes for b in e.presentes if a != b}):
            vinculo = ultimo(historia.vinculos, lambda x, par=par: x[:2] == par)
            if vinculo:
                self._leer("|".join(("vinculo", *par)), dict(sorted(vinculo[2].items())))
        for par in sorted({(quien, cual) for _, quien, cual, *_ in historia.datos if quien in self.gente}):
            dato = ultimo(historia.datos, lambda x, par=par: x[1:3] == par)
            if dato:
                self._leer("|".join(("dato", *par)), str(dato[3]))
        for clave, escenas in self.donde.items():  # se mira donde sale su personaje
            if not escenas:
                self.donde[clave] = self.donde.get("vida|" + clave.split("|")[1], [])[:1]


def _nombrados(historia, escena):
    """Los personajes, objetos, secretos e hilos que usa una escena."""
    usa = {"personaje": set(escena.presentes), "objeto": set(), "secreto": set(), "hilo": set()}
    tablas = (
        ("objeto", DE_OBJETO, historia.objetos),
        ("secreto", DE_SECRETO, historia.secretos),
        ("hilo", DE_HILO, historia.hilos),
    )
    for verbo, piezas, _ in escena.lineas:
        usa["personaje"] |= {pieza for pieza in piezas if pieza in historia.personajes}
        for tipo, verbos, hay in tablas:
            i = verbos.get(verbo)
            if i is not None and len(piezas) > i and piezas[i] in hay:
                usa[tipo].add(piezas[i])
    return usa
