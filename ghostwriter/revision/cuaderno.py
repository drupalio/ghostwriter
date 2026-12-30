"""El cuaderno de revisión: lo que queda por pulir en cada escena, guardado junto a la historia."""

from __future__ import annotations

import functools
import hashlib
import itertools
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
from ghostwriter.revision import (
    auditor,
    auditor_de_datos,
    auditor_de_fuentes,
    auditor_de_la_tesis,
    critico,
    estilo,
    imagenes,
    ortografia,
)
from ghostwriter.textos import objetos

# El modelo que audita y critica: local, y puede ser distinto del que escribe. Se cambia con GHOSTWRITER_REVISOR.
REVISOR = os.environ.get("GHOSTWRITER_REVISOR", MODELO)
MOTIVO_MINIMO = 12  # letras


class Cuaderno:
    """Guarda lo que dijo la IA de cada escena y lo que el escritor ha descartado. El estilo se mira cada vez."""

    def __init__(self, carpeta, nombre, historia, prosas):
        """prosas: {escena: su texto}."""
        self.ruta = Path(carpeta) / ".ghostwriter" / f"{nombre}.revision.json"
        self.prosas, self.historia = prosas, historia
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
            if self.historia.genero.cuenta:
                hallazgos += [_de_todo_el_libro(imagen) for imagen in imagenes.muy_vistas(self.prosas, self.historia)]
        hallazgos = [hallazgo for hallazgo in hallazgos if hallazgo["id"] not in datos["descartadas"]]
        return [{**hallazgo, "motivo": self.decir(hallazgo["motivo"])} for hallazgo in hallazgos], sin_revisar

    def revisar(self, escena, nucleo, origen, modelo=None, turno=None, repaso=False):
        """Pasa el auditor y el crítico por una escena y guarda lo que digan. Devuelve quién no pudo terminar; si
        alguno no pudo, no se guarda nada. origen: {línea del texto: línea que ve el escritor}. `turno`: el de usar el
        núcleo, si lo hay que compartir; la IA tarda, y no se le guarda el sitio. `repaso`: es casi el mismo texto que la última
        vez; si es el de la penúltima, vale lo que se dijo entonces."""
        modelo, prosa, historia = modelo or REVISOR, self.prosas[escena], nucleo.historia
        dicho = self._leer()["ia"].get(escena) if repaso else None
        if dicho and (dicho.get("antes") or {}).get("huella") == _huella(prosa):
            self._apuntar(escena, dicho["antes"])
            return []
        ollama.comprobar_ia(modelo)
        si_se_parece = dicho if dicho and critico.es_casi_el_mismo(dicho.get("texto", ""), prosa) else None
        if self.en_verso:
            pasos = [("crítico", lambda: critico.criticar_poema(prosa, modelo))]
        elif (genero := historia.genero.en(historia.escenas[escena])).argumenta or genero.informa:
            pasos = self._lo_que_dice(escena, historia, modelo, si_se_parece)
        else:
            pasos = self._lo_que_pasa(escena, nucleo, origen, modelo, turno, si_se_parece)
        if not self.en_verso:
            pasos = self._con_las_erratas(pasos, escena, modelo, si_se_parece)
        return self._leer_con(pasos, escena)

    def _con_las_erratas(self, pasos, escena, modelo, dicho):
        """Buscarlas, lo primero, con el que revisa; decidir, lo último, con el que sabe: así no se cambia de modelo de más. Si no hay
        ninguno que sepa, no se miran."""
        prosa, dudosas, sabe = self.prosas[escena], [], ollama.el_que_sabe()
        if not sabe:
            return pasos
        otras = (ortografia.palabras(texto) for otra, texto in self.prosas.items() if otra != escena)
        conocidas = ortografia.ya_miradas(dicho).union(*otras)

        def buscar():
            dudosas.extend(ortografia.dudosas(prosa, conocidas, modelo))
            return []

        return [("auditor", buscar), *pasos, ("auditor", lambda: ortografia.auditar(prosa, dudosas, sabe))]

    def _lo_que_dice(self, escena, historia, modelo, dicho):
        """Un ensayo se mira contra las fuentes, y una carta o un artículo, contra los datos del autor. Unos preguntan solo al modelo
        que revisa, y otros acaban preguntando al que escribe. Estos van al final: cambiar de modelo tarda, y así se queda
        cargado el que hace falta para seguir. `dicho`: lo de la última vez, si el texto es casi el mismo."""
        prosa, genero = self.prosas[escena], historia.genero.en(historia.escenas[escena])
        pasos = [("crítico", _critico(dicho, prosa, genero, modelo))]
        if genero.argumenta:
            pasos.insert(0, ("auditor", lambda: auditor_de_fuentes.auditar(prosa, historia, modelo)))
        else:
            mirar = functools.partial(auditor_de_datos.repasar, dicho) if dicho else auditor_de_datos.auditar
            anteriores = itertools.takewhile(lambda otra: otra != escena, historia.escenas)
            antes = "\n\n".join(self.prosas[otra] for otra in anteriores if otra in self.prosas)
            pasos.append(("auditor", lambda: mirar(prosa, historia, modelo, antes)))
        if genero.defiende and historia.tesis and escena == list(historia.escenas)[-1]:
            pasos.append(("auditor", lambda: auditor_de_la_tesis.auditar(prosa, historia.tesis, modelo)))
        return pasos

    def _lo_que_pasa(self, escena, nucleo, origen, modelo, turno, dicho):
        """Una escena se mira contra lo que tiene anotado."""
        prosa, historia = self.prosas[escena], nucleo.historia
        buscar_omisiones = functools.partial(auditor.repasar_omisiones, dicho) if dicho else auditor.auditar_omisiones
        lineas = [
            (hecho.texto, origen.get(hecho.linea, hecho.linea)) for _, _, hecho in historia.escenas[escena].lineas
        ]
        with turno or nullcontext():
            sabian = {(quien, secreto) for quien, _, _, secretos in nucleo.estado(escena) for secreto in secretos}
            sabidos = nucleo.lector[escena]["sabe"]
            no_estan, ausentes = _lo_que_no_esta(nucleo, escena), _quien_no_esta(nucleo, escena)

        def de_mas():
            suyos = buscar_omisiones(escena, prosa, historia, lineas, sabian, modelo)
            return suyos + auditor.auditar_adelantos(prosa, historia, lineas, sabidos, suyos, modelo)

        cuando = historia.escenas[escena].cuando
        hora = cuando[2].texto.split()[-1] if cuando else ""
        return [
            ("auditor", lambda: auditor.auditar_la_hora(prosa, hora) + auditor.auditar_ausentes(prosa, ausentes)),
            ("auditor", lambda: auditor.auditar_anotaciones(prosa, lineas, modelo, historia)),
            ("auditor", de_mas),
            ("crítico", _critico(dicho, prosa, historia.genero.en(historia.escenas[escena]), modelo)),
            # al final, porque pregunta al que escribe
            ("auditor", lambda: auditor.auditar_detalles(prosa, historia, ollama.el_que_sabe())),
            ("auditor", lambda: auditor.auditar_objetos(prosa, no_estan, ollama.el_que_sabe())),
        ]

    def _leer_con(self, pasos, escena):
        """pasos: [(quién, función que da sus hallazgos)]."""
        hallazgos, fallos = [], set()
        for quien, leer in pasos:
            try:
                hallazgos += leer()
            except Cortada:
                fallos.add(quien)
        if not fallos:
            antes = self._leer()["ia"].get(escena) or {}
            antes.pop("antes", None)  # basta con recordar la última
            prosa = self.prosas[escena]
            self._apuntar(escena, {"huella": _huella(prosa), "texto": prosa, "hallazgos": hallazgos, "antes": antes})
        return sorted(fallos)

    def _apuntar(self, escena, lectura):
        datos = self._leer()
        datos["ia"][escena] = lectura
        self._guardar(datos)

    def traer(self, otro, escena):
        """Apunta lo que la IA dijo de una escena en otro cuaderno: el del borrador en el que se escribió."""
        dicho = otro._leer()["ia"].get(escena)
        if dicho:
            self._apuntar(escena, dicho)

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


def _lo_que_no_esta(nucleo, escena):
    """{objeto: por qué no puede salir en la escena}. A alguien con dos nombres se le reconoce por los dos."""
    suya = nucleo.historia.escenas[escena]
    sitio = objetos.donde_estan(nucleo, escena)
    return objetos.que_no_estan(nucleo.historia, sitio, _presentes(nucleo, escena), suya.lugar and suya.lugar[0])


def _quien_no_esta(nucleo, escena):
    """Si no está anotado quién está, no se sabe."""
    presentes = _presentes(nucleo, escena)
    return [quien for quien in nucleo.historia.personajes if quien not in presentes] if presentes else []


def _presentes(nucleo, escena):
    return [nombre for quien in nucleo.historia.escenas[escena].presentes for nombre in nucleo.nombres(quien)]


def _critico(dicho, prosa, genero, modelo):
    criticar = functools.partial(critico.repasar, dicho) if dicho else critico.criticar
    return lambda: criticar(prosa, genero, modelo)


def _del_tema(historia):
    """En un ensayo o un artículo, las palabras del tema se repiten porque de eso habla."""
    suyo = [historia.titulo, historia.tesis or "", *(idea.texto for idea in historia.ideas.values())]
    if historia.genero.informa:
        suyo += [escena.titulo for escena in historia.escenas.values()] + [dato for dato, _ in historia.aportado]
    return suyo


def _huella(texto):
    """Cambia si cambia el texto, sin contar espacios ni saltos."""
    return hashlib.sha1(" ".join(str(texto).split()).encode()).hexdigest()[:8]


def _de_todo_el_libro(imagen):
    dicha = imagenes.decir(imagen)
    motivo = f"{dicha} salen juntas en {len(imagen.escenas)} escenas: que en alguna pase otra cosa"
    return {
        "id": f"libro-{_huella(dicha)}",
        "escena": None,
        "tipo": "imagen repetida",
        "motivo": motivo,
        "escenas": list(imagen.escenas),
    }


def _con_id(hallazgo, escena):
    """El id no depende de la línea ni del final del motivo: lo descartado sigue descartado al reescribir otra cosa."""
    clave = f"{hallazgo['tipo']}|{escena}|{hallazgo['motivo'].split(':')[0]}|{hallazgo.get('cita', '')}"
    return {"id": f"{escena}-{_huella(clave)}", "escena": escena, **hallazgo}
