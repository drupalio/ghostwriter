"""Que lo que pasa en cada paso de un capítulo pueda pasar en su lugar.

«En la plaza, Julia entra en la caseta del velador»: no hay escena que cumpla las dos cosas, y se pedía tres veces. Si el lugar que
nombra está libre, es ese; si no, se vuelve a contar para que pase donde toca.
"""

from __future__ import annotations

import re

from ghostwriter.escritor.novela.nombres import fichas_de, plano
from ghostwriter.ia.esquemas import TXT, obj

CUENTALO_ALLI = """Corriges el plan de un libro. Una escena tiene que pasar en un lugar, y lo que se cuenta de ella pasaría en otro. Vuelve a contar lo
mismo, en una o dos frases y en presente, de forma que pase entero en ese lugar: que vaya allí quien haga falta, o que lleve allí lo que haga
falta. Devuelve solo eso, en JSON."""


class Sitios:
    """Los lugares del plan, y si algo puede pasar en ellos."""

    def __init__(self, plan, modelo, libro=""):
        """`libro`: lo que se le cuenta del libro al modelo."""
        self.modelo, self.libro = modelo, libro
        self.dentro_de = {ficha["nombre"]: ficha.get("dentro_de") for ficha in fichas_de(plan, "lugares")}
        self.nombres = [*self.dentro_de]
        self.quienes = "\n".join(f"- {uno['nombre']}: {uno.get('quien_es')}" for uno in fichas_de(plan, "personajes"))

    def cabe(self, que, donde):
        """Si pasa allí, o en un sitio de los que hay dentro: lo que pasa en la caseta de la mina pasa en la mina."""
        if self._es_el_de_otro_sitio(que, donde):
            return False
        dentro = [
            uno for uno, de in self.dentro_de.items() if de and plano(de) == plano(donde) and _lo_nombra(uno, que)
        ]
        return any(self.modelo.pasa_en(que, uno, self.quienes, ", ".join(self.nombres)) for uno in [*dentro, donde])

    def _es_el_de_otro_sitio(self, que, donde):
        """La oficina del libro es la del cine, y Amparo entraba «en la oficina de la cooperativa»."""
        dentro_de = self.dentro_de.get(donde)
        nombre = re.escape(plano(donde.replace("_", " ")))
        dichos = re.findall(rf"\b(?:el|la) {nombre} del? (?:(?:el|la|los|las|su|sus) )?\w+", plano(que))
        return bool(dentro_de) and any(not self.modelo.esta_en(dicho, dentro_de, self.libro) for dicho in {*dichos})

    def lo_dice_su_paso(self, que, paso):
        """Si los otros lugares que nombra salían ya en su paso, que se dio por bueno: con «Bruno, frente a su casa», en el pueblo, se
        pedía otra escena."""
        otros = {uno for uno in self.nombres if uno != paso["donde"] and _lo_nombra(uno, que)}
        return bool(otros) and all(_lo_nombra(uno, paso["que"]) for uno in otros)

    def colocar(self, pasos, ocupados):
        """Los pasos, cada uno donde pueda pasar. `ocupados`: los lugares a los que este capítulo no puede volver."""
        for paso in pasos:
            if self.cabe(paso["que"], paso["donde"]):
                continue
            libres = {*self.nombres} - {*ocupados, *(otro["donde"] for otro in pasos)}
            if nombrado := next((uno for uno in libres if _lo_nombra(uno, paso["que"])), None):
                if self.cabe(paso["que"], nombrado):
                    paso["donde"] = nombrado
                    continue
            paso["que"] = self._contado_alli(paso) or paso["que"]
        return pasos

    def _contado_alli(self, paso):
        pide = f"LOS LUGARES DEL LIBRO: {', '.join(self.nombres)}\n\nLA ESCENA: {paso['que']}\n\nTIENE QUE PASAR EN: {paso['donde']}"
        mensajes = [{"role": "system", "content": CUENTALO_ALLI}, {"role": "user", "content": pide}]
        que = self.modelo.datos(mensajes, obj(que=TXT), 200).get("que") or ""
        return que if paso["quien"] in que and self.cabe(que, paso["donde"]) else ""


def _lo_nombra(lugar, que):
    return bool(re.search(rf"\b{re.escape(plano(lugar.replace('_', ' ')))}\b", plano(que)))
