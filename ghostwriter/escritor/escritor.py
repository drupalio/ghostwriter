"""Escribe una novela entera con el modelo local, a través del arnés."""

from __future__ import annotations

from dataclasses import dataclass

from ghostwriter.arnes import texto
from ghostwriter.escritor import encargo, retoques
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.pedido import pedido
from ghostwriter.escritor.planificador import Planificador
from ghostwriter.escritor.textos import ESCRIBE
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones

MUY_CORTA = 40  # palabras: el modelo se ha quedado a medias


@dataclass
class Borrador:
    """Una escena a medio hacer: lo que se le pidió al modelo, lo que lleva escrito y las anotaciones de su plan."""

    escena: str
    mensajes: list
    prosa: str
    anotaciones: list


class Escritor:
    def __init__(self, arnes, proyecto, modelo, palabras=500, rondas=2, revisar=True, decir=print):
        self.arnes, self.proyecto, self.modelo, self.decir = arnes, proyecto, modelo, decir
        self.palabras, self.rondas, self.con_revision = palabras, rondas, revisar
        self.planificador = Planificador(arnes, proyecto, modelo, decir)
        self.corrector = Corrector(modelo, palabras)
        self.problemas = []  # lo que se queda sin arreglar, para el resumen

    def ghost(self):
        return self._leer("ghost")

    def prosas(self):
        return texto.partir(self._leer("md"))

    def _leer(self, extension):
        ruta = self.arnes.carpeta / f"{self.proyecto}.{extension}"
        return ruta.read_text(encoding="utf-8") if ruta.is_file() else ""

    def tiene_plan(self):
        try:
            return bool(lectura.leer(self.ghost()).escenas)
        except ErrorGhost:
            return False

    def escribir_todo(self):
        """Escribe las escenas que falten y revisa las que no lo estén: así sigue donde lo dejó."""
        escenas = lectura.leer(self.ghost()).escenas
        for n, (escena, datos) in enumerate(escenas.items(), 1):
            cual = f"Escena {escena} ({n}/{len(escenas)}): «{datos.titulo}»"
            if escena not in self.prosas():
                self.decir(cual)
                borrador = self.escribir_escena(escena)
                if self.con_revision:
                    self.revisar(borrador)
            elif self.con_revision and self.arnes.libro(self.proyecto).hallazgos(escena)[1]:
                self.decir(f"{cual}, ya escrita; la reviso.")
                self.revisar(self._borrador(escena, anotaciones.limpiar(self.prosas()[escena]).strip()))

    # Escribir

    def _borrador(self, escena, prosa=""):
        ghost = self.ghost()
        historia, estado = lectura.leer(ghost), self.arnes.estado(self.proyecto, escena)
        mensajes = [
            {"role": "system", "content": ESCRIBE},
            {"role": "user", "content": pedido(historia, ghost, escena, estado, self.palabras)},
        ]
        return Borrador(escena, mensajes, prosa, encargo.anotar(historia, ghost, escena))

    def escribir_escena(self, escena):
        borrador = self._borrador(escena)
        prosa = self.modelo.prosa(borrador.mensajes, self.palabras)
        if len(prosa.split()) < MUY_CORTA:
            prosa = self.modelo.prosa(borrador.mensajes, self.palabras, semilla=2)
        if not prosa.strip():
            raise ErrorGhost(f"el modelo no escribió nada para la escena {escena}")
        borrador.prosa = prosa
        respuesta, problemas = self.poner(borrador, prosa)
        self.decir(
            f"  Escrita: {respuesta['palabras']} palabras, {'compila' if respuesta['compila'] else 'NO compila'}, "
            f"{len(problemas)} cosa{'s' if len(problemas) != 1 else ''} por pulir."
        )
        respuesta = self._corregir(borrador, respuesta, problemas)
        if not respuesta["compila"]:
            motivos = "; ".join(aviso["motivo"] for aviso in respuesta.get("en_esta_escena", []))
            self.problemas.append(f"La escena {escena} no compila: {motivos}")
        return borrador

    def _corregir(self, borrador, respuesta, problemas):
        """Unas rondas de arreglos: cada uno se queda solo si mejora. Devuelve la respuesta del arnés a lo que queda."""
        for ronda in range(self.rondas):
            if not problemas:
                break
            nueva, como = self.corrector.arreglar(borrador.mensajes, borrador.prosa, problemas, semilla=3 + ronda)
            if not nueva.strip():
                continue
            otra, quedan = self.poner(borrador, nueva)
            if len(quedan) < len(problemas) and otra["compila"] >= respuesta["compila"]:
                self.decir(f"  {como}: {len(problemas)} → {len(quedan)} por pulir.")
                borrador.prosa, respuesta, problemas = nueva, otra, quedan
            else:
                self.decir(f"  {como}, no mejora ({len(quedan)}): me quedo con la anterior.")
                respuesta, problemas = self.poner(borrador, borrador.prosa)
        return respuesta

    def poner(self, borrador, prosa):
        """Escribe la escena con sus anotaciones y devuelve (respuesta del arnés, problemas que puede arreglar)."""
        escena = borrador.escena
        respuesta = self.arnes.escribir(self.proyecto, escena, prosa + "\n\n" + "\n".join(borrador.anotaciones))
        if not respuesta.get("guardado"):
            raise ErrorGhost(f"la escena {escena} no se pudo guardar: {respuesta.get('error')}")
        problemas = [
            Problema(f"Choca con el resto del libro: {aviso['motivo']}")
            for aviso in respuesta.get("en_esta_escena", [])
        ]
        problemas += [
            Problema(pista)
            for pista in respuesta.get("pistas", [])
            if "presentes" in pista and not pista.startswith("Sin anotar")
        ]
        problemas += [Problema(estorbo["motivo"], estorbo.get("cita")) for estorbo in respuesta.get("estilo", [])]
        otras = {ident: anotaciones.limpiar(otra) for ident, otra in self.prosas().items() if ident != escena}
        problemas += [
            Problema(
                f"Esta frase repite casi igual otra de la escena {donde}: di otra cosa, o devuélvela vacía.", frase
            )
            for frase, donde in retoques.copiadas(prosa, otras)
        ]
        return respuesta, problemas

    # Revisar: el auditor, el crítico y el estilo

    def revisar(self, borrador):
        """Pasa la escena, ya escrita, por la revisión, y arregla lo que diga mientras mejore."""
        abiertos = self._hallazgos(borrador.escena)
        if abiertos is None:
            return
        self.decir(
            f"  Revisada: {len(abiertos)} hallazgo{'s' if len(abiertos) != 1 else ''} del auditor, el crítico "
            "y el estilo."
        )
        for ronda in range(self.rondas):
            if not abiertos:
                break
            historia = lectura.leer(self.ghost())
            problemas = [Problema(**retoques.para_el_modelo(hallazgo, historia)) for hallazgo in abiertos]
            nueva, como = self.corrector.arreglar(borrador.mensajes, borrador.prosa, problemas, semilla=7 + ronda)
            if not nueva.strip():
                continue
            self.poner(borrador, nueva)
            quedan = self._hallazgos(borrador.escena)
            if quedan is not None and len(quedan) < len(abiertos):
                self.decir(f"  {como} tras la revisión: {len(abiertos)} → {len(quedan)} hallazgos.")
                borrador.prosa, abiertos = nueva, quedan
            else:
                self.decir(f"  {como} tras la revisión, no mejora: vuelvo a la anterior.")
                self.poner(borrador, borrador.prosa)
                self._hallazgos(borrador.escena)
        if abiertos:
            self.problemas.append(
                f"La escena {borrador.escena} queda con {len(abiertos)} hallazgo(s) abiertos: mira «Pulir la escena» "
                "en la app."
            )

    def _hallazgos(self, escena):
        """Lo que la revisión deja abierto, o None si la IA no la termina ni a la segunda."""
        for _ in range(2):
            respuesta = self.arnes.revisar(self.proyecto, escena)
            if not respuesta.get("error"):
                return respuesta["abiertos"]
        self.problemas.append(f"La revisión de la escena {escena} no terminó: {respuesta['error']}")
        return None

    # Contar cómo ha quedado

    def resumen(self):
        """Dice cómo ha quedado el libro. Devuelve 0 si compila y está completo; si no, 1."""
        informe = self.arnes.comprobar(self.proyecto)
        si_o_no = {clave: "sí" if informe[clave] else "no" for clave in ("compila", "completa", "terminado")}
        self.decir("")
        self.decir(
            f"«{informe['titulo']}»: {informe['escritas']} de {informe['escenas_en_plan']} escenas, "
            f"{informe['palabras']} palabras."
        )
        self.decir(
            f"Compila: {si_o_no['compila']} · completa: {si_o_no['completa']} · terminado: {si_o_no['terminado']}."
        )
        self._decir_revision(informe["revision"])
        for aviso in informe["avisos"][:10]:
            self.decir(f"Aviso: {aviso['motivo']}")
        for falta in informe["pendiente"][:10]:
            self.decir("Pendiente: " + (falta.get("falta") or falta.get("motivo") or ""))
        for problema in self.problemas:
            self.decir(problema)
        self.decir(f"Ábrelo en Ghostwriter: {self.proyecto}.ghost, en {self.arnes.carpeta}.")
        return 0 if informe["compila"] and informe["completa"] else 1

    def _decir_revision(self, revision):
        if not revision["abiertos"] and not revision["sin_revisar"]:
            return
        tipos = ", ".join(f"{tipo} {cuantos}" for tipo, cuantos in revision["por_tipo"].items())
        sin_revisar = f"; sin revisar con IA: escenas {', '.join(revision['sin_revisar'])}"
        self.decir(
            f"Por pulir: {revision['abiertos']} hallazgos ({tipos})"
            + (sin_revisar if revision["sin_revisar"] else "")
            + "."
        )
