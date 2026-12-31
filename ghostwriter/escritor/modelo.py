"""El modelo local como escritor."""

from __future__ import annotations

import json
import re

from ghostwriter.escritor import retoques
from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.ia.ollama import MODELO, Cortada
from ghostwriter.revision import auditor_de_datos, misterios, segunda_opinion
from ghostwriter.revision.auditor import LO_CUENTA
from ghostwriter.revision.cuaderno import REVISOR
from ghostwriter.revision.ortografia import DE_OTRO_ALFABETO

EN_BUCLE = 0.8  # si al quitar lo repetido queda menos que esto, el texto daba vueltas
CABE, LO_HACE, REPITE, ERA_ADULTO, NO_LO_VIO = 0.2, 0.5, 0.6, 0.75, 0.8  # medidos con `pruebas/medir_planes.py`
SEGURO = 0.5  # las que contestan 0 o 1, sin nada en medio
LE_PASA = 0.75  # de seis imposibles los ve todos; de siete que caben, se equivoca en uno
RARA = 0.6  # con `pruebas/medir_palabras_raras.py`
SE_CONTRADICE = 0.6  # en 588 escenas de planes, la única que lo hacía da 0,99, y ninguna de las demás llega a 0,5
PLAN_CORTO, PLAN_SIN_PARTES, PLAN_DE_UNA_PARTE = 6000, 3000, 300  # tokens, como mucho
OTRA = 1000  # lo que se suma a una semilla para probar con otra que no use nadie más
# «…en el muelle de carga.}} <i>(O una opción más corta:)* **Un camión…», en el plan de un libro; «con un炭 lápiz», en el de otro
SE_LE_ESCAPA = re.compile(rf"[{{}}]|\*\*|</?\w+>|\((?:Nota|O una opción)\b|{DE_OTRO_ALFABETO.pattern}")
FRASES = obj(frases=lista(obj(n={"type": "integer"}, nueva=TXT)))  # las que se reescriben, con su número


class Modelo:
    """Cada método pide una cosa y devuelve lo que sirve de la respuesta."""

    def __init__(self, nombre=MODELO, antes=lambda: None):
        """`antes`: se llama antes de cada petición. Para parar, que falle."""
        self.nombre, self.antes = nombre, antes
        self.temperatura = 0.8  # la de la prosa; la cambia cada oficio

    def _charlar(self, mensajes, tope, **mas):
        self.antes()
        return ollama.charlar(mensajes, self.nombre, tope, **mas)

    def plan(self, mensajes, esquema, semilla=1, partes=0):
        """`partes`: las que tendrá; el de una novela de veinte escenas es largo."""
        tope = max(PLAN_CORTO, PLAN_SIN_PARTES + partes * PLAN_DE_UNA_PARTE)
        for intento in range(2):
            respuesta = self._charlar(mensajes, tope, temperatura=0.6, formato=esquema, semilla=semilla + intento)
            if respuesta.get("done_reason", "stop") == "stop":
                try:
                    return json.loads(respuesta["message"]["content"])
                except (ValueError, KeyError, TypeError):
                    pass
        raise Cortada("el modelo no devolvió un plan completo")

    def datos(self, mensajes, esquema, tope=600, temperatura=0.0, semilla=1):
        """Un objeto con esa forma; vacío si el modelo no lo termina. Si se le escapa lo que está pensando, otra vez."""
        for intento in range(2):
            respuesta = self._charlar(
                mensajes, tope, temperatura=temperatura, formato=esquema, semilla=semilla + intento * OTRA
            )
            dicho = str((respuesta.get("message") or {}).get("content") or "")
            try:
                datos = json.loads(dicho)
            except ValueError:
                return {}
            if not SE_LE_ESCAPA.search(" ".join(_textos(datos))):
                return datos if isinstance(datos, dict) else {}
        return {}

    def texto(self, mensajes, tope, temperatura=0.9, semilla=1):
        """Lo que contesta, tal cual."""
        respuesta = self._charlar(mensajes, tope, temperatura=temperatura, semilla=semilla)
        return (respuesta.get("message") or {}).get("content") or ""

    def cual(self, pregunta, contexto, opciones, instrucciones):
        """Cuál de las opciones prefiere: su puesto en la lista. Contesta el que escribe, que ya está cargado."""
        self.antes()
        pesos = ollama.pesar(ollama.sondear(pregunta, contexto, opciones, self.nombre, instrucciones), 1)
        return pesos.index(max(pesos))

    def bien_dicho(self, verso):
        self.antes()
        return segunda_opinion.esta_bien_dicho(verso, self.nombre)

    def lo_apoya(self, frase, pruebas):
        """Probabilidad de que unas citas demuestren lo que se dice con ellas."""
        self.antes()
        return segunda_opinion.lo_apoya(frase, pruebas, self.nombre)

    def hace_dano(self, afirmacion, pruebas, objecion):
        self.antes()
        return segunda_opinion.hace_dano(afirmacion, pruebas, objecion, ollama.el_que_sabe() or self.nombre)

    def cita_bien(self, objecion, pruebas):
        self.antes()
        return segunda_opinion.cita_bien(objecion, pruebas, ollama.el_que_sabe() or self.nombre)

    def lleva_la_contraria(self, razon, tesis):
        self.antes()
        return segunda_opinion.lleva_la_contraria(razon, tesis, ollama.el_que_sabe() or self.nombre)

    def ya_contesta(self, texto, objecion):
        self.antes()
        return segunda_opinion.ya_contesta(texto, objecion, ollama.el_que_sabe() or self.nombre)

    def lo_cuenta(self, texto, que):
        """Lo mira el que revisa, que es el que se va a cargar después."""
        self.antes()
        return segunda_opinion.lo_cuenta(texto, que, REVISOR) >= LO_CUENTA

    def suena_raro(self, frase):
        """Si en una frase de una novela hay una palabra que ahí no se dice. Un modelo pequeño no lo nota."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.suena_raro(frase, sabe) >= RARA

    def cabe_en(self, dicho, idea):
        """Si algo de un plan no lleva la contraria a lo que ha contado el autor. Si no hay ninguna que sepa, se da por bueno."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.cabe_en(dicho, idea, sabe) >= CABE

    def se_contradice(self, escena):
        """Si en una escena de un plan alguien hace una cosa y la contraria."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.se_contradice(escena, sabe) >= SE_CONTRADICE

    def misterios(self, texto):
        """Las preguntas que deja un texto sobre quién hizo algo. Si no hay a quién preguntar, ninguna."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return [uno.pregunta for uno in misterios.buscar(texto, sabe)] if sabe else []

    def lo_dice_el_plan(self, pregunta, plan):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.lo_dice_el_plan(pregunta, plan, sabe) >= SEGURO

    def hace_lo_pedido(self, escena, paso):
        """Si lo que se ha planeado para una escena no dice lo contrario del paso del capítulo del que sale."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.hace_lo_pedido(escena, paso, sabe) >= LO_HACE

    def es_lo_mismo(self, antes, ahora):
        """Si en un paso del plan se vuelve a hacer lo que ya se hizo en otro."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.se_repite(antes, ahora, sabe) >= REPITE

    def pasa_en(self, escena, lugar, quienes, lugares):
        """Si lo que se ha planeado para una escena puede pasar en su lugar."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.cabe_en_el_lugar(escena, lugar, quienes, lugares, sabe) >= CABE

    def esta_en(self, sitio, lugar, libro):
        """Si «la oficina de la cooperativa» está en el cine."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.esta_en(sitio, lugar, libro, sabe) >= SEGURO

    def habla_de(self, dicho, quien, parrafo):
        """Si con «mi tío» se refiere a ese personaje."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.habla_de(dicho, quien, parrafo, sabe) >= SEGURO

    def cada_uno_con_lo_suyo(self, escena, donde):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.cada_uno_con_lo_suyo(escena, donde, sabe) >= CABE

    def delata(self, dicho, secreto):
        """Si algo de un plan cuenta un secreto. Lo mira el mismo que `cabe_en`, para no cargar otro a mitad del plan."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.lo_cuenta(dicho, secreto, sabe) >= LO_CUENTA

    def sabe_lo_que_no_vio(self, quien, escena, sin_estar):
        """Si alguien cuenta en una escena con lo que pasó en otras en las que no estaba."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.sabe_lo_que_no_vio(quien, escena, sin_estar, sabe) >= NO_LO_VIO

    def ya_habia_muerto(self, quien, es, idea):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.ya_habia_muerto(quien, es, idea, sabe) >= SEGURO

    def ya_lo_sabia(self, quien, que, idea):
        """Si alguien sabe algo desde antes de que empiece el libro. Si no hay a quién preguntar, lo que diga el plan."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.ya_lo_sabia(quien, que, idea, sabe) >= SEGURO

    def acaba_como_se_decidio(self, escena, decidido):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.acaba_como_se_decidio(escena, decidido, sabe) >= SEGURO

    def esta_bien_escrita(self, palabra, frase):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.esta_bien_escrita(palabra, frase, sabe) >= SEGURO

    def deja_dicho(self, escena, dicho):
        """Si una escena de un plan cuenta lo que tenía que contar. Si no hay a quién preguntar, se da por contado."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is None or segunda_opinion.lo_cuenta(escena, dicho, sabe) >= LO_CUENTA

    def ya_era_adulto(self, quien, ano, idea):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.ya_era_adulto(quien, ano, idea, sabe) >= ERA_ADULTO

    def le_pasa(self, quien, que, ano):
        """Si algo de antes de que alguien naciera ya cuenta con él: «El piano de Lucía fue robado», once años antes."""
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.le_pasa(quien, que, ano, sabe) >= LE_PASA

    def era_un_muchacho(self, quien, ano, idea):
        self.antes()
        sabe = ollama.el_que_sabe()
        return sabe is not None and segunda_opinion.era_un_muchacho(quien, ano, idea, sabe) >= ERA_ADULTO

    def que_falla(self, frase, de_que_va, entero):
        self.antes()
        return auditor_de_datos.que_falla(frase, de_que_va, entero)

    def lo_ha_dicho(self, frase, datos):
        """Si todo lo que dice una frase sale de los datos del autor, sin adornos."""
        self.antes()
        return auditor_de_datos.sale_de(frase, datos, self.nombre, estricto=True)

    def frases(self, mensajes, semilla=1):
        return self.datos(mensajes, FRASES, 2500, 0.5, semilla).get("frases") or []

    def prosa(self, mensajes, palabras, semilla=1):
        """Si se queda dando vueltas a lo mismo, otra vez con otra semilla y sin dejar que se repita; y si vuelve a pasar,
        sin lo repetido y sin la frase que dejó a medias."""
        tope, limpio = max(1200, int(palabras * 3)), ""
        for intento in range(2):
            mas = {"sin_bucles": True} if intento else {}
            respuesta = self._charlar(
                mensajes, tope, temperatura=self.temperatura, semilla=semilla + intento * OTRA, **mas
            )
            texto = retoques.limpiar_prosa((respuesta.get("message") or {}).get("content") or "")
            acaba = respuesta.get("done_reason", "stop") == "stop"
            limpio = retoques.sin_ecos(texto if acaba else retoques.sin_cabo(texto)) or limpio
            if acaba and len(limpio.split()) >= EN_BUCLE * len(texto.split()):
                break
        return limpio


def _textos(datos):
    """Todo lo que va escrito dentro de una respuesta."""
    if isinstance(datos, dict):
        datos = list(datos.values())
    if isinstance(datos, list):
        return [texto for dentro in datos for texto in _textos(dentro)]
    return [datos] if isinstance(datos, str) else []
