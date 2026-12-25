"""El cuaderno de revisión: lo que queda por pulir en cada escena, guardado junto a la historia."""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import nullcontext
from pathlib import Path

from ghostwriter import disco
from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO, Cortada
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, dialogos
from ghostwriter.manuscrito import prosa as leida
from ghostwriter.revision import auditor, auditor_de_datos, auditor_de_fuentes, critico, estilo

# El modelo que audita y critica: local, y puede ser distinto del que escribe. Se cambia con GHOSTWRITER_REVISOR.
REVISOR = os.environ.get("GHOSTWRITER_REVISOR", MODELO)
MOTIVO_MINIMO = 12  # letras


class Cuaderno:
    """Guarda lo que dijo la IA de cada escena y lo que el escritor ha descartado. El estilo se mira cada vez."""

    def __init__(self, carpeta, nombre, historia, prosas):
        """prosas: {escena: su texto}."""
        self.ruta = Path(carpeta) / ".ghostwriter" / f"{nombre}.revision.json"
        self.prosas = prosas
        self.nombres = [*historia.personajes, *historia.lugares, *historia.objetos, *_del_tema(historia)]
        self.decir = historia.genero.decir
        # en unos pasos numerados se repiten las cosas porque de eso hablan
        self.de_corrido = leida.sin_listas if historia.genero.informa else str
        if historia.genero.se_representa:
            self.de_corrido = lambda prosa: dialogos.sin_nombres(anotaciones.limpiar(prosa))
        self.en_verso = historia.genero.versifica
        # las manías de la prosa no lo son en un poema, y en un contrato las cosas se llaman siempre igual
        self.con_estilo = not (self.en_verso or historia.genero.se_firma)

    def _leer(self):
        datos = json.loads(self.ruta.read_text(encoding="utf-8")) if self.ruta.is_file() else {}
        return {"descartadas": datos.get("descartadas", {}), "ia": datos.get("ia", {})}

    def _guardar(self, datos):
        self.ruta.parent.mkdir(exist_ok=True)
        disco.escribir(self.ruta, json.dumps(datos, ensure_ascii=False, indent=1))

    def abiertos(self, escena=None):
        """(hallazgos, escenas sin revisar). Los hallazgos: el estilo de cada escena escrita, lo que se repite en el
        libro y lo que dijeron auditor y crítico de la versión actual de cada escena; menos lo descartado con motivo.
        Sin revisar: las que la IA no ha leído, o han cambiado desde que las leyó."""
        datos = self._leer()
        libro = "\n\n".join(map(self.de_corrido, self.prosas.values()))
        hallazgos, sin_revisar = [], []
        for ident in self.prosas if escena is None else [escena] if escena in self.prosas else []:
            prosa, dicho = self.prosas[ident], datos["ia"].get(ident)
            de_la_escena = estilo.revisar(self.de_corrido(prosa), self.nombres, libro)[0] if self.con_estilo else []
            if dicho and dicho.get("huella") == _huella(prosa):
                de_la_escena = [*de_la_escena, *dicho["hallazgos"]]
            else:
                sin_revisar.append(ident)
            hallazgos += [_con_id(hallazgo, ident) for hallazgo in de_la_escena]
        if escena is None and self.con_estilo:
            for eco in estilo.ecos(self.prosas, self.nombres):
                hallazgos.append({"id": f"libro-{_huella(eco['motivo'])}", "escena": None, **eco})
        hallazgos = [hallazgo for hallazgo in hallazgos if hallazgo["id"] not in datos["descartadas"]]
        return [{**hallazgo, "motivo": self.decir(hallazgo["motivo"])} for hallazgo in hallazgos], sin_revisar

    def revisar(self, escena, nucleo, origen, modelo=None, turno=None):
        """Pasa el auditor y el crítico por una escena y guarda lo que digan. Devuelve quién no pudo terminar; si
        alguno no pudo, no se guarda nada. origen: {línea del texto: línea que ve el escritor}. `turno`: el de usar el
        núcleo, si lo hay que compartir; la IA tarda, y no se le guarda el sitio."""
        modelo, prosa, historia = modelo or REVISOR, self.prosas[escena], nucleo.historia
        ollama.comprobar_ia(modelo)
        if self.en_verso:
            return self._leer_con((("crítico", lambda: critico.criticar_poema(prosa, modelo)),), escena)
        genero = historia.genero.en(historia.escenas[escena])
        if genero.argumenta:
            return self._leer_con(_por_lo_que_dice(auditor_de_fuentes, prosa, historia, genero, modelo), escena)
        if genero.informa:
            return self._leer_con(_por_lo_que_dice(auditor_de_datos, prosa, historia, genero, modelo), escena)
        lineas = [
            (hecho.texto, origen.get(hecho.linea, hecho.linea)) for _, _, hecho in historia.escenas[escena].lineas
        ]
        with turno or nullcontext():
            sabian = {(quien, secreto) for quien, _, _, secretos in nucleo.estado(escena) for secreto in secretos}
        pasos = (
            ("auditor", lambda: auditor.auditar_anotaciones(prosa, lineas, modelo, historia)),
            ("auditor", lambda: auditor.auditar_omisiones(escena, prosa, historia, lineas, sabian, modelo)),
            ("crítico", lambda: critico.criticar(prosa, genero, modelo)),
        )
        return self._leer_con(pasos, escena)

    def _leer_con(self, pasos, escena):
        """pasos: [(quién, función que da sus hallazgos)]."""
        hallazgos, fallos = [], set()
        for quien, leer in pasos:
            try:
                hallazgos += leer()
            except Cortada:
                fallos.add(quien)
        if not fallos:
            datos = self._leer()
            datos["ia"][escena] = {"huella": _huella(self.prosas[escena]), "hallazgos": hallazgos}
            self._guardar(datos)
        return sorted(fallos)

    def traer(self, otro, escena):
        """Apunta lo que la IA dijo de una escena en otro cuaderno: el del borrador en el que se escribió."""
        dicho = otro._leer()["ia"].get(escena)
        if dicho:
            datos = self._leer()
            datos["ia"][escena] = dicho
            self._guardar(datos)

    def descartar(self, ident, motivo):
        """Deja un hallazgo como decidido, con su porqué. Devuelve cuántos quedan."""
        motivo = " ".join(str(motivo).split())
        if len(motivo) < MOTIVO_MINIMO:
            raise ErrorGhost("di por qué no se arregla, en una frase: el motivo queda escrito")
        abiertos, _ = self.abiertos()
        hallazgo = next((uno for uno in abiertos if uno["id"] == ident), None)
        if hallazgo is None:
            raise ErrorGhost(f"no hay ningún hallazgo abierto con el id {ident}")
        datos = self._leer()
        datos["descartadas"][ident] = {"motivo": motivo, "hallazgo": hallazgo["motivo"]}
        self._guardar(datos)
        return len(abiertos) - 1


def _por_lo_que_dice(quien, prosa, historia, genero, modelo):
    """En un ensayo se mira contra las fuentes, y en una carta, contra los datos del autor."""
    return (
        ("auditor", lambda: list(quien.auditar(prosa, historia, modelo))),
        ("crítico", lambda: critico.criticar(prosa, genero, modelo)),
    )


def _del_tema(historia):
    """En un ensayo o un artículo, las palabras del tema se repiten porque de eso habla."""
    suyo = [historia.titulo, historia.tesis or "", *(idea.texto for idea in historia.ideas.values())]
    if historia.genero.informa:
        suyo += [escena.titulo for escena in historia.escenas.values()] + [dato for dato, _ in historia.aportado]
    return suyo


def _huella(texto):
    """Cambia si cambia el texto, sin contar espacios ni saltos."""
    return hashlib.sha1(" ".join(str(texto).split()).encode()).hexdigest()[:8]


def _con_id(hallazgo, escena):
    """El id no depende de la línea ni del final del motivo: lo descartado sigue descartado al reescribir otra cosa."""
    clave = f"{hallazgo['tipo']}|{escena}|{hallazgo['motivo'].split(':')[0]}|{hallazgo.get('cita', '')}"
    return {"id": f"{escena}-{_huella(clave)}", "escena": escena, **hallazgo}
