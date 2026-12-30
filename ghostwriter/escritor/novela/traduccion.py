"""El plan del modelo (un JSON), llevado al lenguaje .ghost."""

from __future__ import annotations

import datetime

from ghostwriter.escritor.novela.nombres import Nombres, identificador
from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.modelo import SIN_TITULO, ErrorGhost
from ghostwriter.lenguaje.vocabulario import DE_OBJETO

CADA = 8  # una de más o de menos por cada ocho: si se piden veinte, dieciocho valen, y otro plan son cuatro minutos
SE_DESCRIBEN = ("personaje", "objeto", "lugar")
EN_EL_AIRE = "se queda en el aire: lo completa el lector"


def _linea(texto, tope=400):
    """En una sola línea y sin comillas dobles, que en el .ghost cierran el texto."""
    return " ".join(str(texto or "").replace('"', "'").split())[:tope]


def _fichas(plan, clave):
    return plan.get(clave) or []


class Traduccion:
    """El plan en lenguaje .ghost, con los errores que se ven sin el núcleo (nombres que no existen, fechas mal
    escritas…), dichos de forma que el modelo los pueda corregir."""

    def __init__(self, plan, idea, modelo, pedidas=None, es_un_relato=False):
        """`pedidas`: cuántas escenas se pidieron, si se pidió un número. Un relato no se parte en capítulos, y da igual
        la edad de quien sale en él si el plan no la dice."""
        self.plan, self.es_un_relato = plan if isinstance(plan, dict) else {}, es_un_relato
        self.errores = []
        self.nombres = Nombres(self.errores)
        self.preguntas = {}  # hilo -> ("abierta" o "respondida", en qué escena)
        self.saben = set()  # (personaje, secreto)
        self.lineas = [
            f"# Plan del escritor local ({modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
            f"# idea: {_linea(idea, 1000)}",
            *([f"# mundo: {_linea(self.plan['mundo'])}"] if self.plan.get("mundo") else []),
            f'historia "{_linea(self.plan.get("titulo")) or SIN_TITULO}"',
            "",
        ]
        self._personajes()
        self._relaciones()
        self._lugares()
        self._secretos()
        self._preguntas()
        self._objetos()
        self._lo_que_no_cambia()
        self._antes_del_libro()
        self._capitulos(pedidas)

    @property
    def ghost(self):
        return "\n".join(self.lineas).rstrip() + "\n"

    # Las fichas

    def _personajes(self):
        for ficha in _fichas(self.plan, "personajes"):
            nombre = self.nombres.registrar("personaje", ficha.get("nombre"))
            if not nombre:
                continue
            nace = ficha.get("nace")
            if self.es_un_relato and not nace:
                nace = None
            elif not isinstance(nace, int) or not 1000 <= nace <= 2200:
                self.errores.append(f"El año de nacimiento de {nombre} («{nace}») tiene que ser un año, como 1975.")
                nace = None
            self.lineas.append(f"personaje {nombre}" + (f" nace {nace}" if nace else ""))
            if ficha.get("quien_es"):
                self.lineas.append(f"# {nombre}: {_linea(ficha['quien_es'])}")
            for tipo in ("deseo", "miedo"):
                if _linea(ficha.get(tipo)):
                    self.lineas.append(f'psique {nombre} {tipo} "{_linea(ficha[tipo], 200)}"')

    def _relaciones(self):
        for ficha in _fichas(self.plan, "relaciones"):
            de = self.nombres.buscar("personaje", ficha.get("de"), "Una relación")
            de_quien = self.nombres.buscar("personaje", ficha.get("de_quien"), "Una relación")
            es = _linea(ficha.get("es"), 60).lower()
            if es and not es.endswith(" de"):
                es += " de"
            if de and de_quien and es:
                self.lineas.append(f'relacion {de} "{es}" {de_quien}')

    def _lugares(self):
        """Los que contienen a otros, antes."""
        faltan = [ficha for ficha in _fichas(self.plan, "lugares") if isinstance(ficha, dict)]
        for ficha in faltan:
            self.nombres.registrar("lugar", ficha.get("nombre"))
        hechos = set()
        while faltan:
            listos = [ficha for ficha in faltan if self._ya_esta_su_sitio(ficha, hechos)]
            if not listos:
                nombres = ", ".join(str(ficha.get("nombre")) for ficha in faltan)
                self.errores.append(f"Los lugares se contienen unos a otros en círculo: {nombres}.")
                return
            for ficha in listos:
                faltan.remove(ficha)
                self._lugar(ficha, hechos)

    def _ya_esta_su_sitio(self, ficha, hechos):
        sitio = self.nombres.exacto("lugar", ficha.get("dentro_de")) if _linea(ficha.get("dentro_de")) else None
        return not sitio or sitio in hechos

    def _lugar(self, ficha, hechos):
        nombre = self.nombres.exacto("lugar", ficha.get("nombre"))
        if not nombre or nombre in hechos:
            return
        sitio = None
        if _linea(ficha.get("dentro_de")):
            sitio = self.nombres.buscar("lugar", ficha["dentro_de"], f"El lugar {nombre} está dentro de algo que")
        self.lineas.append(f"lugar {nombre}" + (f" en {sitio}" if sitio and sitio != nombre else ""))
        hechos.add(nombre)

    def _secretos(self):
        for ficha in _fichas(self.plan, "secretos"):
            nombre = self.nombres.registrar("secreto", ficha.get("clave"))
            if not nombre:
                continue
            self.lineas.append(f'secreto {nombre} "{_linea(ficha.get("que")) or nombre}"')
            for crudo in ficha.get("lo_saben_al_empezar") or []:
                quien = self.nombres.buscar("personaje", crudo, f"Quien sabe el secreto {nombre} al empezar")
                if quien:
                    self.saben.add((quien, nombre))
                    self.lineas.append(f"sabe {quien} {nombre}")

    def _preguntas(self):
        for ficha in _fichas(self.plan, "preguntas"):
            nombre = self.nombres.registrar("pregunta", ficha.get("clave"))
            if nombre:
                self.lineas.append(f'hilo {nombre} "{_linea(ficha.get("pregunta")) or nombre}"')
                if respuesta := _linea(ficha.get("respuesta")):
                    self.lineas.append(f"# respuesta a {nombre}: {respuesta}")

    def _objetos(self):
        for ficha in _fichas(self.plan, "objetos"):
            nombre = self.nombres.registrar("objeto", ficha.get("clave"))
            if not nombre:
                continue
            self.lineas.append(f"objeto {nombre}{self._donde_empieza(ficha, nombre)}")
            if ficha.get("que_es"):
                self.lineas.append(f"# {nombre}: {_linea(ficha['que_es'])}")

    def _donde_empieza(self, ficha, objeto):
        if _linea(ficha.get("lo_tiene")):
            quien = self.nombres.buscar("personaje", ficha["lo_tiene"], f"Quien tiene el objeto {objeto}")
            return f" de {quien}" if quien else ""
        if _linea(ficha.get("esta_en")):
            sitio = self.nombres.buscar("lugar", ficha["esta_en"], f"Donde está el objeto {objeto}")
            return f" en {sitio}" if sitio else ""
        return ""

    # Los detalles y lo de antes ayudan a escribir. Si uno está mal dicho, se queda fuera: no vale la pena pedir otro plan

    def _lo_que_no_cambia(self):
        dichos = set()
        for ficha in _fichas(self.plan, "no_cambia"):
            de = next(filter(None, (self.nombres.exacto(de_que, ficha.get("de")) for de_que in SE_DESCRIBEN)), None)
            que, es = _linea(ficha.get("que"), 80), _linea(ficha.get("es"), 200)
            if de and que and es and (de, que.lower()) not in dichos:
                dichos.add((de, que.lower()))
                self.lineas.append(f'dato {de} "{que}" "{es}"')

    def _antes_del_libro(self):
        puestos = set()
        for ficha in _fichas(self.plan, "antes_del_libro"):
            nombre, que = identificador(ficha.get("clave"), "suceso"), _linea(ficha.get("que"), 200)
            fecha = str(ficha.get("fecha") or "").strip()
            try:
                fechas.leer_fecha(fecha)
            except ErrorGhost:
                continue
            if nombre and que and nombre not in puestos:
                puestos.add(nombre)
                self.lineas += [f'trasfondo {nombre} "{que}"', f"  cuando {fecha}"]

    # Las escenas

    def _capitulos(self, pedidas):
        numero = 0
        capitulos = [capitulo for capitulo in _fichas(self.plan, "capitulos") if isinstance(capitulo, dict)]
        self.una_sola = sum(len(capitulo.get("escenas") or []) for capitulo in capitulos) == 1
        for capitulo in capitulos:
            self.lineas.append("")
            if not self.es_un_relato:
                self.lineas.append(f'capitulo "{_linea(capitulo.get("titulo"), 120) or "Capítulo"}"')
            for escena in capitulo.get("escenas") or []:
                numero += 1
                self.ESCENA(self, numero, escena if isinstance(escena, dict) else {}).traducir()
        if self.una_sola:
            self._quedan_en_el_aire()
        if numero == 0:
            self.errores.append("El plan no tiene escenas: los capítulos llevan sus escenas dentro.")
        elif pedidas and not pedidas - max(1, pedidas // CADA) <= numero <= pedidas + max(2, pedidas // CADA):
            self.errores.append(f"Se pidieron {pedidas} escenas y el plan tiene {numero}.")

    def _quedan_en_el_aire(self):
        """En una sola escena no hay otra donde responder: la pregunta que se queda abierta lo está a propósito."""
        abiertas = {f"hilo {hilo}" for hilo, (estado, _) in self.preguntas.items() if estado == "abierta"}
        self.lineas = [
            f'{linea} abierto "{EN_EL_AIRE}"' if linea.partition(' "')[0] in abiertas else linea
            for linea in self.lineas
        ]


class Escena:
    """Una escena del plan: su cabecera y lo que tiene que pasar en ella, como líneas «debe»."""

    def __init__(self, traduccion, numero, datos):
        self.traduccion, self.lineas, self.errores = traduccion, traduccion.lineas, traduccion.errores
        self.nombres, self.preguntas = traduccion.nombres, traduccion.preguntas
        self.una_sola = traduccion.una_sola
        self.numero, self.datos, self.donde = numero, datos, f"En la escena {numero}"
        self.presentes = []

    def traducir(self):
        titulo = _linea(self.datos.get("titulo"), 120) or f"Escena {self.numero}"
        self.lineas.append(f'escena {self.numero} "{titulo}"')
        self._cuando()
        if self.datos.get("mientras"):
            self.lineas.append(f"  # mientras: {_linea(self.datos['mientras'], 300)}")
        if self.datos.get("que_pasa"):
            self.lineas.append(f"  # qué pasa: {_linea(self.datos['que_pasa'], 600)}")
        lugar = self._buscar("lugar", self.datos.get("lugar"), "el lugar")
        self.lo_demas(lugar)
        if lugar:
            self._debe(f"en {lugar}")
        self._quien_esta()
        for crudo in self._lista("plantea"):
            self._plantea(crudo)
        for crudo in self._lista("responde"):
            self._responde(crudo)
        for descubrimiento in self._lista("descubrimientos"):
            self._descubre(descubrimiento)
        for revelacion in self._lista("revelaciones"):
            self._revela(revelacion)
        for objeto in self._lista("objetos"):
            self._objeto(objeto)
        for crudo in self._lista("muertes"):
            muerto = self._buscar("personaje", crudo, "quien muere")
            if muerto:
                self._debe(f"muere {muerto}")

    def lo_demas(self, lugar):
        """Lo que lleva cada escena en un género y no en otro."""

    def _lista(self, clave):
        return self.datos.get(clave) or []

    def _debe(self, hecho):
        self.lineas.append(f"  debe {hecho}")

    def _buscar(self, clase, crudo, papel):
        return self.nombres.buscar(clase, crudo, f"{self.donde}, {papel}")

    def _exigir_presente(self, personaje, papel):
        if personaje not in self.presentes:
            hay = ", ".join(self.presentes) or "nadie"
            self.errores.append(f"{self.donde}, {personaje} {papel} pero no está entre los presentes ({hay}).")

    def _cuando(self):
        fecha = str(self.datos.get("fecha") or "").strip()
        hora = str(self.datos.get("hora") or "").strip() or "12:00"
        try:
            datetime.datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M")
        except ValueError:
            self.errores.append(
                f"{self.donde}, la fecha «{fecha}» y la hora «{hora}» tienen que ser AAAA-MM-DD y HH:MM."
            )
        else:
            self.lineas.append(f"  # cuando: {fecha} {hora}")

    def _quien_esta(self):
        for crudo in self._lista("presentes"):
            personaje = self._buscar("personaje", crudo, "un presente")
            if personaje and personaje not in self.presentes:
                self.presentes.append(personaje)
        if self.presentes:
            self._debe("presentes " + ", ".join(self.presentes))
        else:
            self.errores.append(f"{self.donde} no hay nadie presente: cada escena tiene al menos un personaje.")

    def _plantea(self, crudo):
        hilo = self._buscar("pregunta", crudo, "una pregunta que se plantea")
        if not hilo:
            return
        estado, escena = self.preguntas.get(hilo, (None, None))
        if estado is None:
            self.preguntas[hilo] = ("abierta", self.numero)
            self._debe(f"abre {hilo}")
        elif estado == "abierta":  # plantearla otra vez es retomarla
            self._debe(f"avanza {hilo}")
        else:
            self.errores.append(
                f"{self.donde} se plantea la pregunta «{hilo}», que ya se respondió en la escena {escena}: "
                "plantéala antes de responderla."
            )

    def _responde(self, crudo):
        hilo = self._buscar("pregunta", crudo, "una pregunta que se responde")
        if not hilo:
            return
        estado, escena = self.preguntas.get(hilo, (None, None))
        if estado == "respondida":
            self.errores.append(
                f"{self.donde} se responde la pregunta «{hilo}», que ya se respondió en la escena {escena}: "
                "respóndela una sola vez."
            )
            return
        if escena == self.numero and not self.una_sola:
            self.errores.append(
                f"{self.donde} se plantea y se responde la pregunta «{hilo}»: respóndela en una escena posterior, "
                "para que dure."
            )
        self.preguntas[hilo] = ("respondida", self.numero)
        self._debe(f"cierra {hilo}")

    def _descubre(self, datos):
        quien = self._buscar("personaje", datos.get("quien"), "quien descubre")
        secreto = self._buscar("secreto", datos.get("secreto"), "lo que se descubre")
        if quien and secreto:
            contado = {(uno.get("a"), uno.get("secreto")) for uno in self._lista("revelaciones")}
            if (quien, secreto) in self.traduccion.saben or (datos.get("quien"), datos.get("secreto")) in contado:
                return  # ya lo sabe, o se lo cuentan en esta misma escena: no lo descubre
            self.traduccion.saben.add((quien, secreto))
            self._exigir_presente(quien, "descubre algo")
            self._debe(f"descubre {quien} {secreto}")

    def _revela(self, datos):
        quien = self._buscar("personaje", datos.get("quien"), "quien revela")
        secreto = self._buscar("secreto", datos.get("secreto"), "lo que se revela")
        a_quien = self._buscar("personaje", datos.get("a"), "a quien se le revela")
        if quien and secreto and a_quien:
            self._exigir_presente(quien, "revela algo")
            self._exigir_presente(a_quien, "recibe una revelación")
            self.traduccion.saben.add((a_quien, secreto))
            self._debe(f"revela {quien} {secreto} a {a_quien}")

    def _objeto(self, datos):
        accion = datos.get("accion")
        objeto = self._buscar("objeto", datos.get("objeto"), "un objeto")
        if not objeto or accion not in DE_OBJETO:
            return
        if DE_OBJETO[accion] == 0:
            self._debe(f"{accion} {objeto}")
            return
        quien = self._buscar("personaje", datos.get("quien"), f"quien hace «{accion}»")
        if not quien:
            return
        self._exigir_presente(quien, f"hace «{accion}» con {objeto}")
        if accion != "da":
            self._debe(f"{accion} {quien} {objeto}")
            return
        a_quien = self._buscar("personaje", datos.get("a"), f"a quien se le da {objeto}")
        if a_quien:
            self._exigir_presente(a_quien, f"recibe {objeto}")
            self._debe(f"da {quien} {objeto} a {a_quien}")


Traduccion.ESCENA = Escena  # la que traduce cada escena: un guion tiene la suya
