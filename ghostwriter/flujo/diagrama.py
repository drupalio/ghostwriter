"""La historia como diagrama: qué escena hace posible a cuál, y qué preguntas deja abiertas.

Las cajas son `nodos` y lo que las une, `flechas`. Una escena se llama «e:7» en el diagrama; una pregunta, «p:hilo»."""

from __future__ import annotations

from ghostwriter.flujo import enlaces, redaccion
from ghostwriter.lenguaje import sintaxis

LARGO_ROTULO = 22


def flujo(nucleo, resueltos=()):
    """{nodos, flechas} de lo escrito. `resueltos`: motivos de avisos que ya explica otro libro de la saga."""
    return _Diagrama(nucleo, resueltos).dibujar()


class _Diagrama:
    def __init__(self, nucleo, resueltos):
        self.nucleo, self.historia, self.resueltos = nucleo, nucleo.historia, resueltos
        self.ids = enlaces.lectura(nucleo)
        self.puesto = {ident: i for i, ident in enumerate(self.ids)}
        self.enlaces = enlaces.entre_escenas(nucleo)
        self.giros = _giros(nucleo)
        self.flechas = {}  # (de, a) -> flecha: dos razones entre las mismas dos cajas son una sola
        self.con_origen = set()  # las escenas que vienen de otra
        self.con_salida = set()  # las que llevan a algo

    def dibujar(self):
        trasfondos, contadas_antes = self._por_motivos()
        preguntas, abiertas = self._preguntas()
        sueltas = [ident for ident in self.ids[:-1] if ident not in self.con_salida]
        self._seguir_el_libro()
        escenas = [self._escena(ident, ident in sueltas, contadas_antes.get(ident, [])) for ident in self.ids]
        fin = []
        if self.ids:
            fin.append({"id": "fin", "tipo": "fin", "texto": "Fin"})
            self._flecha(f"e:{self.ids[-1]}", "fin", "sigue", "", "Acaba el libro")
        sin_responder = [self._sin_responder(hilo, ultima) for hilo, ultima in abiertas.items()]
        nodos = [*preguntas, *map(self._trasfondo, trasfondos), *escenas, *fin, *sin_responder]
        return {"nodos": nodos, "flechas": list(self.flechas.values())}

    def _flecha(self, de, hacia, tipo, texto, largo):
        if de.startswith("e:"):
            self.con_salida.add(de[2:])
        ya = self.flechas.get((de, hacia))
        if ya:
            ya["texto"] = texto or ya["texto"]
            ya["largo"] += "; " + largo
        else:
            self.flechas[de, hacia] = {"de": de, "a": hacia, "tipo": tipo, "texto": texto, "largo": largo}

    # Las flechas

    def _por_motivos(self):
        """Devuelve los trasfondos que hacen falta y {escena: lo que se cuenta después aunque la provoca}, que no se
        dibuja: se dice."""
        trasfondos, contadas_antes = set(), {}
        for (de, hacia), motivos in self.enlaces.motivos.items():
            if hacia not in self.puesto:
                continue
            if de not in self.puesto:
                trasfondos.add(de)
            elif self.puesto[de] > self.puesto[hacia]:
                contadas_antes.setdefault(hacia, []).append({"escena": de, "texto": motivos[0].largo})
                continue
            self.con_origen.add(hacia)
            self._flecha(f"e:{de}", f"e:{hacia}", "porque", _rotulo(motivos), "; ".join(m.largo for m in motivos))
        return sorted(trasfondos, key=self.nucleo.cronologia.index), contadas_antes

    def _preguntas(self):
        """Los nodos de las preguntas y {hilo sin responder: la última caja donde sale}."""
        nodos, abiertas = [], {}
        for hilo, pasos in self.enlaces.hilos.items():
            en_libro = [(verbo, escena) for verbo, escena in pasos if escena in self.puesto]
            en_libro.sort(key=lambda paso: self.puesto[paso[1]])
            abre = next((escena for verbo, escena in en_libro if verbo == "abre"), None)
            if abre is None:
                continue
            responde = any(verbo == "cierra" and self.puesto[e] >= self.puesto[abre] for verbo, e in en_libro)
            nodos.append(self._pregunta(hilo, abre, responde))
            ultima = self._recorrido(hilo, abre, en_libro)
            if not responde:
                abiertas[hilo] = ultima
        return nodos, abiertas

    def _recorrido(self, hilo, abre, en_libro):
        """De la escena que la plantea a la pregunta, y de ahí, escena a escena. Devuelve la última caja."""
        caja, pregunta = f"p:{hilo}", self.historia.hilos[hilo]
        self._flecha(f"e:{abre}", caja, "pregunta", "", "Aquí se plantea")
        primeros = {}  # escena -> lo primero que pasa en ella con la pregunta
        for verbo, escena in en_libro:
            primeros.setdefault(escena, verbo)
        primeros.pop(abre)  # si se abre y se cierra en la misma escena, no hace falta flecha
        for escena, verbo in primeros.items():
            if verbo == "cierra":
                self._flecha(caja, f"e:{escena}", "pregunta", "se responde", f"Se responde: {pregunta}")
            else:
                self._flecha(caja, f"e:{escena}", "pregunta", "avanza", f"Avanza: {pregunta}")
            self.con_origen.add(escena)
            caja = f"e:{escena}"
        return caja

    def _seguir_el_libro(self):
        """Une con el resto las escenas que nada trae o que no llevan a nada."""
        for i, ident in enumerate(self.ids[1:], 1):
            if ident not in self.con_origen:
                self._flecha(f"e:{self._con_quien_sigue(i)}", f"e:{ident}", "sigue", "", "Sigue en el libro")
        for ident, siguiente in zip(self.ids, self.ids[1:]):
            if ident not in self.con_salida:
                self._flecha(f"e:{ident}", f"e:{siguiente}", "sigue", "", "Sigue en el libro")

    def _con_quien_sigue(self, i):
        """La última escena donde sale alguien de esta o, si no hay ninguna, la de antes."""
        presentes = lambda ident: set(self.nucleo.personas(self.historia.escenas[ident].presentes))
        aqui = presentes(self.ids[i])
        return next((ident for ident in reversed(self.ids[:i]) if aqui & presentes(ident)), self.ids[i - 1])

    # Las cajas

    def _escena(self, ident, suelta, contadas_antes):
        escena, giros = self.historia.escenas[ident], self.giros.get(ident, [])
        return {
            "id": f"e:{ident}",
            "tipo": "giro" if giros else "escena",
            "escena": ident,
            "texto": escena.titulo,
            "capitulo": escena.capitulo,
            "giros": giros,
            "suelta": suelta,
            "luego": contadas_antes,
        }

    def _trasfondo(self, ident):
        escena = self.historia.escenas.get(ident) or self.historia.trasfondos[ident]
        return {
            "id": f"e:{ident}",
            "tipo": "trasfondo",
            "escena": ident,
            "texto": escena.titulo,
            "giros": self.giros.get(ident, []),
        }

    def _pregunta(self, hilo, abre, responde):
        return {
            "id": f"p:{hilo}",
            "tipo": "pregunta",
            "texto": self.historia.hilos[hilo],
            "hilo": hilo,
            "escena": abre,
            "abierta": not responde,
            "aposta": self.historia.abiertos.get(("hilo", hilo)),
        }

    def _sin_responder(self, hilo, ultima):
        pregunta, aposta = self.historia.hilos[hilo], bool(self.historia.abiertos.get(("hilo", hilo)))
        en_otro_libro = any(pregunta in motivo for motivo in self.resueltos)
        if en_otro_libro:
            texto = "En otro libro"
        else:
            texto = "Queda para después" if aposta else "Sin responder"
        self._flecha(ultima, f"x:{hilo}", "pregunta", "no", f"No se responde: {pregunta}")
        return {
            "id": f"x:{hilo}",
            "tipo": "abierto",
            "hilo": hilo,
            "aposta": aposta or en_otro_libro,
            "texto": texto,
        }


def _rotulo(motivos):
    cortos = list(dict.fromkeys(motivo.corto for motivo in motivos))
    return redaccion.corta(cortos[0], LARGO_ROTULO) + (f" y {len(cortos) - 1} más" if len(cortos) > 1 else "")


def _giros(nucleo):
    """{escena: [lo que cambia la historia, dicho]}"""
    secretos = nucleo.historia.secretos
    dice = {
        "muere": lambda hacia: f"Muere {hacia[0]}",
        "destruye": lambda hacia: f"Se destruye «{hacia[0]}»",
        "descubre": lambda hacia: f"{hacia[0]} descubre que «{secretos.get(hacia[1], hacia[1])}»",
        "revela": lambda hacia: (
            f"{hacia[0]} le cuenta a {sintaxis.con_y(hacia[2:])} que «{secretos.get(hacia[1], hacia[1])}»"
        ),
    }
    giros = {}
    for paso in enlaces.pasos(nucleo):
        if paso.verbo in dice:
            giros.setdefault(paso.escena, []).append(dice[paso.verbo](paso.args))
    return giros
