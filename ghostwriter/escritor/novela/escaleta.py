"""Las escenas de un libro largo, una a una y en orden, sobre sus capítulos.

Lo que no puede salir mal no se le pide al modelo: se le quita de lo que puede elegir. En cada escena, el sitio es el de su paso;
las situaciones recientes no están en la lista; cada una pide su gente; y quien revela un secreto lo sabe.

Cada una se pide en dos veces: primero, qué pasa y quién está, que es lo que puede no valer; y cuando vale, lo demás. Pedida entera, las
que había que repetir costaban el doble, y eran dos de cada tres.
"""

from __future__ import annotations

import datetime
import json
import re
from collections import Counter

from ghostwriter.escritor.novela.a_su_tiempo import lo_que_se_tiene_que_saber
from ghostwriter.escritor.novela.capitulos import (
    al_reves,
    contar_el_final,
    contar_lo_que_se_calla,
    contar_lo_que_toca,
    lo_decidido,
)
from ghostwriter.escritor.novela.cosas import AL_ACABAR, CAMBIA, Cosas
from ghostwriter.escritor.novela.en_su_sitio import Sitios
from ghostwriter.escritor.novela.nombres import clave_de, fichas_de, plano
from ghostwriter.escritor.novela.repetidos import ya_hechos
from ghostwriter.escritor.novela.situaciones import SITUACIONES, las_que_valen
from ghostwriter.escritor.novela.textos import QUIEN
from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de
from ghostwriter.ia.ollama import Cortada
from ghostwriter.manuscrito import prosa
from ghostwriter.textos import parentesco

OTRA_VEZ = 2  # veces que se le pide de otra manera
INTENTOS = 3  # si no la acaba
CORTA = 4  # letras: las que no dicen de qué va
HACE_POCO = 8  # escenas en las que no vuelven a verse los mismos en el mismo sitio
OLVIDADO = 4  # escenas sin salir, y se le recuerda que existe
UNA_ESCENA = 800  # tokens
AL_MENOS = datetime.timedelta(hours=1)  # entre una escena y la siguiente
SALTO = datetime.timedelta(hours=3)  # lo que se le pone a la que no lo cumple
CADA_UNA = f"""Eres {QUIEN} que planea {{clase}} escena a escena. Ya está decidido, a grandes rasgos, lo que pasa en cada una. Te las van
pidiendo de una en una, en orden. Devuelve solo lo que se te pide, en JSON.
- «situacion»: de las que puedes elegir, la que mejor le vaya. Que se note en lo que pasa.
- «ademas»: quién más está, aparte de quien hace lo que pasa. No sale nadie más, y todos hacen algo.
- «que_pasa»: dos o tres frases, en presente: quién hace qué, con qué, y qué cambia con eso. Hechos, no gestos: señalar con el dedo, apretar
  algo, temblar, mirar, recordar o comprender no cambian nada, y no se ponen. Cada uno, por su nombre: ni «el viejo» ni «el capataz».
- Lo que se sabe o se responde en ella es lo principal, y va entero en «que_pasa»: quién lo dice o dónde lo pone, y qué es. «Le confiesa que
  borró el aviso», no «le confiesa la verdad».
- Todo pasa en un lugar: que se note, y que sirva para algo. Lo que está en otra parte, o lo lleva alguien que no está, no sale.
- La historia avanza. No repitas un hallazgo, una conversación ni una confesión de las de antes, y no te adelantes: tampoco añadas entregas,
  confesiones ni hallazgos que no estén en lo que se te da, que chocarían con los de después.
- Nadie cuenta como visto lo que pasó antes de que naciera.
{{reglas}}
Las situaciones:
"""
CADA_UNA += "\n".join(f"- {cual}: {situacion.dice}." for cual, situacion in SITUACIONES.items())
LO_DEMAS = """Esa es la escena. Ahora, lo que falta de ella, en JSON:
- «fecha», AAAA-MM-DD, y «hora», HH:MM: después de la escena anterior, y no siempre de día.
- «mientras»: algo que ocurre allí a la vez, y que pasaría aunque no hubiera historia: {mientras}. Propio de ese mes, de esa hora y de ese
  sitio. No es una postura: nada de apoyarse, sostener o mirar."""
SU_TITULO = "- «titulo»: dos o tres palabras propias de esta escena, que no valgan para otra. No es el del capítulo, ni ninguno de estos: {ya}."
OTRO_TITULO = "Ese ya es el de otra escena. Pon otro, de algo que solo pase en esta."
MIENTRAS = (  # sin repartirlo, era siempre el polvo en la luz o el viento en las hojas secas
    "un trabajo de ese sitio, con su herramienta",
    "el tiempo que hace, y lo que obliga a hacer",
    "gente que pasa por allí y va a lo suyo",
    "algo de comer o de beber",
    "un ruido que no para, y de dónde viene",
    "un animal",
    "algo que gotea, se atasca o se estropea",
    "un niño o un viejo ocupado en sus cosas",
    "un encargo, una entrega o una cuenta por pagar",
)
SE_LO_DA = re.compile(  # Irene entregaba la maleta a Rosario, que no estaba en la escena
    r"\b(?:entrega|da|devuelve|muestra|enseña|explica|cuenta|confiesa|pregunta|tiende|pide|exige|ofrece|quita|susurra|dice|"
    r"intercepta|encuentra|confronta|enfrenta|arrebata|sorprende|detiene|visita|acompaña|sigue|abraza|empuja)\b"
    r"(?:(?!\b(?:que|si|quién|cómo|dónde)\b)[^.;:])*? a (\w+)"
)
OTRO_MIENTRAS = """En una escena de un libro, en {lugar}, el {fecha} a las {hora}, pasa esto: {que_pasa}
Di en una frase corta, en presente, algo que ocurre allí a la vez y que pasaría aunque no hubiera historia: {clase}. No sale nadie de la
escena. En otras ya ha ocurrido esto, y no vale nada que se le parezca: {ya}."""
LO_PONE_EL_PROGRAMA = (  # y lo que se le pide aparte, en su orden
    *("lugar", "presentes", "que_pasa", "objetos", "plantea", "responde", "revelaciones", "descubrimientos", "muertes"),
    *("fecha", "hora", "mientras", "titulo"),
)


class Escaleta:
    def __init__(self, plan, toca, esquema, sistema, libro, modelo, semilla):
        """`toca`: lo que se sabe en cada escena. `esquema`: el del plan de su oficio. `libro`: lo que hay que saber de él."""
        self.plan, self.toca, self.sistema, self.libro, self.modelo = plan, toca, sistema, libro, modelo
        self.semilla = semilla
        self.campos = esquema["properties"]["capitulos"]["items"]["properties"]["escenas"]["items"]["properties"]
        self.escenas, self.situaciones, self.sitios = [], [], Sitios(plan, modelo, libro)
        self.gente = [ficha["nombre"] for ficha in fichas_de(plan, "personajes")]
        self.saben = {
            ficha["clave"]: {quien for quien in self.gente if _esta(quien, ficha.get("lo_saben_al_empezar"))}
            for ficha in fichas_de(plan, "secretos")
        }
        self.cosas = Cosas(plan)

    def las_de(self, capitulo):
        desde = len(self.escenas)
        for orden in range(len(capitulo["pasos"])):
            self.escenas.append(self._siguiente(capitulo, orden))
        return self.escenas[desde:]

    def _siguiente(self, capitulo, orden):
        toca, paso = self.toca[len(self.escenas)], capitulo["pasos"][orden]
        pide = [{"role": "system", "content": self.sistema}]
        pide.append({"role": "user", "content": f"{self.libro}\n\n{self._pide(capitulo, orden, toca)}"})
        dicha, escena = self._que_pasa(pide, paso)
        for objeto in self._las_que_faltan(escena):
            if self.cosas.quien_la_trajo(objeto, escena, self.escenas):
                self.cosas.traer(objeto, escena, self.escenas)
        pide.append({"role": "assistant", "content": json.dumps(dicha, ensure_ascii=False)})
        self.situaciones.append(dicha["situacion"])
        return self._cerrada({**escena, **self._lo_demas(pide, escena, toca, capitulo["titulo"])}, toca)

    # Qué pasa y quién está

    def _que_pasa(self, pide, paso):
        """(lo que ha contestado el modelo, la escena). Si ninguna acaba de valer, la que menos falla."""
        *antes, encargo = pide
        forma, pero, mejor, dichos = self._forma(paso), "", None, set()
        for _ in range(1 + OTRA_VEZ):
            suyo = {**encargo, "content": f"{encargo['content']}\n{pero}".rstrip()}
            dicha = self._pedir([*antes, suyo], forma)
            escena = {
                "lugar": paso["donde"],
                "que_pasa": dicha["que_pasa"],
                "presentes": self._los_que_estan(dicha, paso),
            }
            cumple, pero = self._que_falla(escena, paso)
            if mejor is None or cumple > mejor[0]:
                mejor = cumple, dicha, escena
            if not pero or pero in dichos:  # si no ha hecho caso, a la tercera tampoco lo hace
                break
            dichos.add(pero)
        return mejor[1:]

    def _los_que_estan(self, dicha, paso):
        """El que hace lo que pasa, los que dice el modelo y los que hacen algo aunque no lo diga."""
        hacen = [uno for uno in _los_que_actuan(dicha["que_pasa"], self.gente) if not self._no_puede_estar(uno, paso)]
        return list(dict.fromkeys([paso["quien"], *dicha.get("ademas", []), *hacen]))

    def _no_puede_estar(self, uno, paso):
        return paso["sin_el"] and uno == self.gente[0]

    def _que_falla(self, escena, paso):
        """(cuántas comprobaciones pasa, lo que hay que decirle para que la haga de otra manera). Las que preguntan al modelo, al final."""
        miran = (
            self._no_es_de_quien_era,
            self._ya_han_estado,
            self._sale_quien_no_esta,
            self._no_se_sabe,
            self._ya_ha_pasado,
            self._no_estaba,
            self._acaba_al_reves,
            self._no_es_su_paso,
            self._se_contradice,
            self._es_en_otro_sitio,
            self._le_falta_algo,
        )
        for cumple, mira in enumerate(miran):
            if pero := mira(escena, paso):
                return cumple, pero
        return len(miran), ""

    def _no_es_de_quien_era(self, escena, paso):
        """Ezequiel se sentaba en la iglesia, y contaba la de después: Julia y Bruno, en la oficina."""
        salen = [uno for uno in self.gente if re.search(rf"\b{re.escape(uno)}\b", escena["que_pasa"])]
        if not salen or paso["quien"] in salen:
            return ""
        return f"Esa no es la escena que se pedía. Es de {paso['quien']}, que ni sale: {paso['que']}"

    def _ya_han_estado(self, escena, _paso):
        if _donde_y_quien(escena) not in map(_donde_y_quien, self.escenas[-HACE_POCO:]):
            return ""
        quienes = ", ".join(escena["presentes"])
        return f"En este lugar ya hay una escena con los mismos, {quienes}: que haya alguien más, o alguien menos."

    def _sale_quien_no_esta(self, escena, paso):
        el = self.gente[0]
        if self._no_puede_estar(el, paso) and el in _los_que_actuan(escena["que_pasa"], self.gente):
            return f"{el} no está en esta escena, ni se entera: lo hace {paso['quien']}."
        return ""

    def _no_se_sabe(self, escena, _paso):
        """Lo que tenía que saberse en ella. Se respondía quién faltaba en la mina, y Mateo solo se negaba a soltar la libreta."""
        for dicho in lo_que_se_tiene_que_saber(self.plan, self.toca[len(self.escenas)]):
            if not self.modelo.deja_dicho(escena["que_pasa"], dicho):
                return f"Faltaba lo principal. En esta escena se tiene que saber esto, y cómo se sabe: {dicho}"
        return ""

    def _ya_ha_pasado(self, escena, _paso):
        hechas = [otra["que_pasa"] for otra in self.escenas]
        repetidas = ya_hechos([{"que": escena["que_pasa"]}], hechas, self.modelo)
        return f"Esto ya ha pasado, y ahora pasa otra cosa: {repetidas[0]}" if repetidas else ""

    def _no_estaba(self, escena, _paso):
        """El protagonista, que cuenta con lo que pasó sin él: Julia escribía sobre las facturas que Bruno había quemado a solas. A los demás
        no se les pregunta, que ya vivieron parte de la historia; ni donde se sabe algo, que es para eso."""
        el, toca = self.gente[0], self.toca[len(self.escenas)]
        sin_el = [otra["que_pasa"] for otra in self.escenas[-HACE_POCO:] if el not in otra["presentes"]]
        if toca["secretos"] or toca["responde"] or not sin_el or el not in escena["que_pasa"]:
            return ""
        if not self.modelo.sabe_lo_que_no_vio(el, escena["que_pasa"], sin_el):
            return ""
        cual = max(sin_el, key=lambda otra: len(_palabras(otra) & _palabras(escena["que_pasa"])))
        return f"{el} no estaba cuando pasó esto, y no cuenta con ello como si lo supiera: {cual}"

    def _acaba_al_reves(self, escena, _paso):
        es_la_ultima = len(self.escenas) + 1 == len(self.toca)
        if es_la_ultima and al_reves(self.plan, escena["que_pasa"], self.modelo):
            return f"Así acaba al revés de lo que se había decidido, que es esto: {lo_decidido(self.plan)}"
        return ""

    def _no_es_su_paso(self, escena, paso):
        if self.modelo.hace_lo_pedido(escena["que_pasa"], paso["que"]):
            return ""
        return f"En algo decía lo contrario de lo que pasa en ella, que es esto: {paso['que']}"

    def _se_contradice(self, escena, _paso):
        """«Mateo rechaza el billete, guarda el dinero en su bolsillo…»"""
        if not self.modelo.se_contradice(escena["que_pasa"]):
            return ""
        return f"Aquí alguien hacía una cosa y también la contraria: decide cuál de las dos, y que solo pase esa. {escena['que_pasa']}"

    def _es_en_otro_sitio(self, escena, paso):
        que = escena["que_pasa"]
        if self.sitios.cabe(que, paso["donde"]) or self.sitios.lo_dice_su_paso(que, paso):
            return ""
        return f"Así pasaría en otro sitio, y pasa en {paso['donde']}: que vaya allí quien haga falta, y que se vea que es allí."

    def _le_falta_algo(self, escena, _paso):
        """Un objeto que está en otra parte y nadie de la escena ha podido traer."""
        faltan = self._las_que_faltan(escena)
        return next((faltan[uno] for uno in faltan if not self.cosas.quien_la_trajo(uno, escena, self.escenas)), "")

    def _las_que_faltan(self, escena):
        """{objeto: qué decirle al modelo}, de los que se usan en ella sin poder."""
        return {
            objeto: pero
            for objeto, donde, pero in self.cosas.sospechosas(escena)
            if self.cosas.la_coge_sin_estar(objeto, escena)
            or not self.modelo.cada_uno_con_lo_suyo(escena["que_pasa"], donde)
        }

    def _pedir(self, mensajes, forma):
        opciones = forma.get("anyOf", [forma])
        hace_falta = set.intersection(*(set(una["properties"]) for una in opciones))
        for _ in range(INTENTOS):
            self.semilla += 1
            dicha = self.modelo.datos(mensajes, forma, UNA_ESCENA, 0.6, self.semilla)
            if set(dicha) >= hace_falta:
                return dicha
        raise Cortada("el modelo no devolvió una escena completa")

    def _forma(self, paso):
        """Lo que puede contestar: una de las situaciones que valen, con la gente que pide."""
        gente = self.gente[1:] if paso["sin_el"] else self.gente
        solo = {"lugar": paso["donde"], "presentes": [paso["quien"]]}
        menos = 2 if self._ya_han_estado(solo, paso) and len(gente) > 1 else 1
        valen = las_que_valen(self.situaciones, len(gente), not paso["sin_el"], menos)
        return {"anyOf": [self._forma_de(cual, situacion, paso, gente, menos) for cual, situacion in valen.items()]}

    def _forma_de(self, cual, situacion, paso, gente, menos):
        otros = [uno for uno in gente if uno != paso["quien"]]
        mas = min(situacion.mas - 1, len(otros))
        ademas = {"ademas": {**lista(uno_de(otros), mas), "minItems": max(situacion.menos, menos) - 1}} if mas else {}
        return obj(situacion=uno_de([cual]), **ademas, que_pasa=TXT)

    # Lo demás: cuándo, qué ocurre alrededor, quién se entera de qué y con quién acaba cada cosa

    def _lo_demas(self, pide, escena, toca, capitulo):
        cosas, secretos = self.cosas.forma(escena), dict(enumerate(toca["secretos"]))
        ya = [capitulo, *(otra["titulo"] for otra in self.escenas)]
        lineas = [LO_DEMAS.format(mientras=MIENTRAS[len(self.escenas) % len(MIENTRAS)]), *self._que_no_ocurra()]
        lineas += [
            f"- «sale_{n}»: quién se entera de «{secreto}», y si se lo cuenta alguien."
            for n, secreto in secretos.items()
        ]
        lineas += [AL_ACABAR] if cosas else []
        lineas.append(SU_TITULO.format(ya=", ".join(ya)))
        forma = obj(
            fecha=TXT,
            hora=TXT,
            mientras=TXT,
            **{campo: forma for campo, forma in self.campos.items() if campo not in LO_PONE_EL_PROGRAMA},
            **{f"sale_{n}": self._como_sale(secreto, escena["presentes"]) for n, secreto in secretos.items()},
            **({"al_acabar": obj(**cosas)} if cosas else {}),
            titulo=TXT,
        )
        pide = [*pide, {"role": "user", "content": "\n".join(lineas)}]
        dicho = self._pedir(pide, forma)
        if _esta(dicho["titulo"], ya, "titulo"):
            dicho["titulo"] = self._otro_titulo(pide, dicho, ya)
        return dicho

    def _otro_titulo(self, pide, dicho, ya):
        """«La confesión del capataz», dos seguidas. Si insiste, sin título: el programa le pone su número."""
        pide = [*pide, {"role": "assistant", "content": json.dumps(dicho, ensure_ascii=False)}]
        otro = self.modelo.datos(
            [*pide, {"role": "user", "content": OTRO_TITULO}], obj(titulo=TXT), 40, 0.8, self.semilla
        )
        titulo = otro.get("titulo") or ""
        return "" if _esta(titulo, ya, "titulo") else titulo

    def _como_sale(self, secreto, presentes):
        """O lo cuenta quien lo sabe a quien no, o lo descubre quien no lo sabe: no hay nada que comprobar después."""
        saben = [quien for quien in presentes if quien in self.saben[secreto]]
        fuera = [quien for quien in self.gente if quien not in self.saben[secreto]] or self.gente
        no_saben = [quien for quien in presentes if quien not in saben] or fuera
        descubre = obj(quien=uno_de(no_saben), secreto=uno_de([secreto]))
        revela = obj(quien=uno_de(saben), secreto=uno_de([secreto]), a=uno_de(no_saben))
        return {"anyOf": [revela, descubre]} if saben else descubre

    def _cerrada(self, escena, toca):
        """La escena con la forma del plan, y apuntado quién sabe qué y dónde queda cada cosa."""
        salen = [escena.pop(f"sale_{n}") for n in range(len(toca["secretos"]))]
        for uno in salen:
            self.saben[uno["secreto"]].add(uno.get("a") or uno["quien"])
        escena.update(_despues_de(self.escenas[-1] if self.escenas else None, escena))
        escena["mientras"] = self._otra_cosa_mientras(escena)
        ausentes = [ficha["nombre"] for ficha in fichas_de(self.plan, "ausentes")]
        escena["que_pasa"] = parentesco.sin_duda(escena["que_pasa"], [*self.gente, *ausentes])
        objetos = self.cosas.mover(escena, len(self.escenas)) + self._de_mano_en_mano(escena)
        escena.pop("al_acabar", None)
        return {
            **escena,
            "objetos": objetos,
            "revelaciones": [uno for uno in salen if "a" in uno],
            "descubrimientos": [uno for uno in salen if "a" not in uno],
            "plantea": toca["plantea"],
            "responde": toca["responde"],
            "muertes": [],
        }

    def _de_mano_en_mano(self, escena):
        """Lo que se dan y no era de los objetos del plan, que desde aquí también lo es."""
        if not self.cosas.dudan(escena):
            return []
        mensajes = [{"role": "system", "content": CAMBIA}, {"role": "user", "content": escena["que_pasa"]}]
        quienes = uno_de(escena["presentes"])
        dichas = self.modelo.datos(mensajes, obj(cosas=lista(obj(que=TXT, de=quienes, a=quienes), 2)), 120, 0.2)
        antes = len(self.cosas.nuevas)
        acciones = self.cosas.apuntar(fichas_de(dichas, "cosas"), escena, len(self.escenas))
        self.plan["objetos"] = [*fichas_de(self.plan, "objetos"), *self.cosas.nuevas[antes:]]
        return acciones

    def _pide(self, capitulo, orden, toca):
        """Lo que cambia de una escena a otra, al final: lo demás, el modelo no tiene que volver a leerlo."""
        n, pasos = len(self.escenas), capitulo["pasos"]
        ha_pasado = [
            f"{k}. [{una['lugar']}; {', '.join(una['presentes'])}] {una['que_pasa']}"
            for k, una in enumerate(self.escenas, 1)
        ]
        lineas = [
            "LO QUE YA HA PASADO:",
            *(ha_pasado or ["Nada: es la primera escena."]),
            "",
            f"AHORA, LA ESCENA {n + 1} DE {len(self.toca)}, del capítulo «{capitulo['titulo']}».",
        ]
        if orden == 0:
            lineas.append(f"El capítulo empieza el {capitulo['desde']}.")
        lineas.append(
            f"Pasa después, y aquí todavía no: {pasos[orden + 1]['que']}"
            if orden + 1 < len(pasos)
            else f"El capítulo acaba así: {capitulo['acaba']}"
        )
        if n + 1 == len(self.toca):
            lineas.append(contar_el_final(self.plan))
        lineas += contar_lo_que_toca(self.plan, toca) + contar_lo_que_se_calla(self.plan, self.toca[n + 1 :])
        lineas += self._los_olvidados() + self.cosas.contar(self.escenas)
        if self.escenas:
            lineas.append(f"La anterior fue el {self.escenas[-1]['fecha']} a las {self.escenas[-1]['hora']}.")
        paso = pasos[orden]  # lo último: con el paso de después más cerca, contaba ese
        lineas.append(f"Esta escena es en {paso['donde']}, y es de {paso['quien']}. Lo que pasa en ella: {paso['que']}")
        lineas += self.cosas.no_cuadran(paso)
        return "\n".join(lineas)

    def _otra_cosa_mientras(self, escena):
        """Lo que ocurre alrededor, si no ha ocurrido ya: el viento golpeaba algo en siete de veinte escenas."""
        mientras = escena["mientras"]
        for _ in range(OTRA_VEZ):
            if not self._ya_ocurria(mientras):
                return mientras
            self.semilla += 1
            pide = OTRO_MIENTRAS.format(
                **{campo: escena.get(campo) or "" for campo in ("lugar", "fecha", "hora", "que_pasa")},
                clase=MIENTRAS[(len(self.escenas) + self.semilla) % len(MIENTRAS)],
                ya="; ".join(otra["mientras"] for otra in self.escenas if otra["mientras"]),
            )
            dicho = self.modelo.datos([{"role": "user", "content": pide}], obj(mientras=TXT), 80, 0.8, self.semilla)
            mientras = dicho.get("mientras", "")  # si no lo acaba, nada: un adorno no puede echar a perder el plan
        return "" if self._ya_ocurria(mientras) else mientras  # mejor nada que otra vez las hojas secas

    def _ya_ocurria(self, mientras):
        """Si lo hace lo mismo que en otra escena («el viento…»), o casi todas sus palabras están gastadas."""
        suyas, que = _palabras(mientras), _lo_primero(mientras)
        return (
            not suyas
            or any(que == _lo_primero(otra["mientras"]) for otra in self.escenas)
            or len(suyas & self._gastadas()) * 2 > len(suyas)
        )

    def _gastadas(self):
        """Palabras de «mientras»: en siete de veinte escenas, el polvo flotaba en la luz."""
        dichas = Counter(palabra for escena in self.escenas for palabra in _palabras(escena["mientras"]))
        return {palabra for palabra, veces in dichas.items() if veces > 1}

    def _que_no_ocurra(self):
        gastadas = sorted(self._gastadas())
        return [f"En «mientras» ya no vale nada con: {', '.join(gastadas)}."] if gastadas else []

    def _los_olvidados(self):
        if len(self.escenas) < OLVIDADO:
            return []
        salen = {quien for escena in self.escenas[-OLVIDADO:] for quien in escena["presentes"]}
        faltan = [quien for quien in self.gente if quien not in salen]
        return [f"Hace tiempo que no salen: {', '.join(faltan)}."] if faltan else []


def _los_que_actuan(que_pasa, gente):
    """Quien empieza una frase, «Rosario, quien lo guarda», o a quien se le da o se le dice algo. «Damián teme a Irene» no dice
    que ella esté."""
    actuan = {*re.findall(r"(\w+), quien\b", que_pasa), *SE_LO_DA.findall(que_pasa)}
    for frase in prosa.frases(que_pasa):
        primeros = re.match(r"(\w+)(?: y (\w+))?", frase)
        actuan |= {quien for quien in gente if primeros and quien in primeros.groups()}
    return [quien for quien in gente if quien in actuan]


def _palabras(que_pasa):
    return {palabra for palabra in re.findall(r"\w+", plano(que_pasa)) if len(palabra) > CORTA}


def _lo_primero(mientras):
    """De qué habla: «viento», en «El viento golpea los cristales»."""
    return next((palabra for palabra in re.findall(r"\w+", plano(mientras)) if len(palabra) >= CORTA), "")


def _despues_de(anterior, escena):
    """Su fecha y su hora, si van después de la anterior. Si no, unas horas más tarde; y si se hace de noche, al otro día."""
    cuando, antes = _momento(escena), _momento(anterior or {})
    if antes and (not cuando or cuando < antes + AL_MENOS):
        cuando = antes + SALTO
        if cuando.date() != antes.date():
            cuando = cuando.replace(hour=9, minute=0)
    return {"fecha": f"{cuando:%Y-%m-%d}", "hora": f"{cuando:%H:%M}"} if cuando else {}


def _momento(escena):
    try:
        return datetime.datetime.strptime(f"{escena.get('fecha')} {escena.get('hora')}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _donde_y_quien(escena):
    return escena["lugar"], set(escena["presentes"])


def _esta(uno, otros, clase="personaje"):
    return clave_de(uno, clase) in {clave_de(otro, clase) for otro in otros or []}
