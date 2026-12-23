"""Lo que se cuenta y no es verdad."""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis


def decir_version(version, quien_la_cree=None):
    """Lo que alguien cree, dicho en corto: ««la robaron» (se lo contó Tomás, escena 3)»."""
    de = "es lo que cuenta" if version["quien"] == quien_la_cree else f"se lo contó {version['quien']}"
    return f"«{version['texto']}» ({de}, escena {version['escena']})"


def seguir(nucleo):
    """Lo que cree cada uno: la última versión que oyó, mientras no sepa la verdad. Quien cuenta una versión y sabe
    la verdad miente; quien no la sabe lo cree así. Lo mismo con el lector, en el orden del libro."""
    historia = nucleo.historia
    nucleo.versiones = []  # una por línea: quién, qué, a quién, si miente y quién sabe ya la verdad
    nucleo.situacion = {escena: {personaje: {} for personaje in historia.personajes} for escena in historia.escenas}
    rumores = _Rumores(nucleo)
    for ident in nucleo.cronologia:
        escena = historia.escenas[ident]
        rumores.apuntar_creencias(ident)
        dichos = [(rumores.oir_la_verdad, dicho) for dicho in escena.saberes]
        dichos += [(rumores.oir_una_version, dicho) for dicho in escena.versiones]
        for oir, dicho in sorted(dichos, key=lambda x: x[1][-1].linea):  # en el orden en que se cuentan
            oir(escena, *dicho)


class _Rumores:
    """Quién sabe la verdad de cada secreto y qué cree quien no la sabe. Va por personas, no por nombres."""

    def __init__(self, nucleo):
        self.nucleo, self.persona = nucleo, nucleo.uno
        self.sabe = {(self.persona[p], secreto) for p, secreto, _ in nucleo.historia.sabidos}
        self.cree = {}  # (persona, secreto) -> versión
        self.contado = {}  # (quién, a quién, secreto) -> última versión que le contó

    def apuntar_creencias(self, ident):
        for personaje, situacion in self.nucleo.situacion[ident].items():
            suyo = {
                secreto: version
                for (quien, secreto), version in self.cree.items()
                if quien == self.persona[personaje] and (quien, secreto) not in self.sabe
            }
            if suyo:
                situacion["cree"] = suyo

    def oir_la_verdad(self, _escena, verbo, personaje, secreto, oyentes, _hecho):
        enterados = oyentes + ([personaje] if verbo == "descubre" else [])
        self.sabe |= {(self.persona[p], secreto) for p in enterados}

    def oir_una_version(self, escena, quien, secreto, texto, oyentes, hecho):
        yo = self.persona[quien]
        version = {
            "quien": quien,
            "secreto": secreto,
            "texto": texto,
            "a": oyentes,
            "escena": escena.id,
            "linea": hecho.linea,
            "miente": (yo, secreto) in self.sabe,
            "ya": [oyente for oyente in oyentes if (self.persona[oyente], secreto) in self.sabe],
        }
        self.nucleo.versiones.append(version)
        for oyente in oyentes:
            tu = self.persona[oyente]
            antes = self.contado.get((yo, tu, secreto))
            if antes and oyente not in version["ya"] and "conocimiento" not in escena.intencional:
                self._comprobar_que_cuenta_lo_mismo(antes, version, oyente, hecho)
            self.contado[yo, tu, secreto] = version
            self.cree[tu, secreto] = version
        if not version["miente"]:
            self.cree[yo, secreto] = version

    def _comprobar_que_cuenta_lo_mismo(self, antes, ahora, oyente, hecho):
        if sintaxis.llano(antes["texto"]) != sintaxis.llano(ahora["texto"]):
            self.nucleo.preguntar(
                f"{ahora['quien']} le cuenta a {oyente} «{ahora['texto']}» en la escena {ahora['escena']}, pero en la "
                f"{antes['escena']} le había contado «{antes['texto']}»",
                hecho,
            )
