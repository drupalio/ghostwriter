"""La IA escribe y el autor aprueba: el plan primero y después parte por parte.

La IA trabaja en un borrador que se pone al día con la historia antes de cada escena, así que cuenta lo que el autor haya
cambiado mientras tanto. Nada entra en la historia hasta que se aprueba (o, si el autor lo prefiere, mientras no haya
dudas), y lo aprobado se puede deshacer.
"""

from __future__ import annotations

import re

from ghostwriter.arnes import respuestas, texto
from ghostwriter.escritor import discusion, encargo, oficios, retoques
from ghostwriter.escritor.borrador import NOMBRE, Borrador, Original, exigir_en_blanco
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.estado import ERROR, ESPERA, PARADA, PARADAS, PENSANDO, Estado
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea, Propuesta
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import frases, lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.peticiones import CUANTO
from ghostwriter.manuscrito import anotaciones
from ghostwriter.textos import lo_pedido

# Lo que pide que lo lea el autor aunque haya dicho «sigue mientras no dudes»: el texto no cuenta lo que dice el plan, o
# cuenta algo que no estaba previsto; en un ensayo, algo que la fuente quizá no dice; en una carta, algo que
# no ha dicho él. Lo demás son mejoras de estilo.
SON_DUDAS = {
    *(
        "auditor",
        "sin anotar",
        "se adelanta",
        "no lo apoya",
        "sin fuente",
        "no lo has dicho",
        "parece falso",
        "compruébalo",
        "no sigue",
        "en el aire",
        "sin responder",
        "fue otro",
    ),
    "cambia de lado",
}
MUCHO_POR_PULIR = 5  # hallazgos: aunque sean de estilo, la escena no está para entrar sola


class Parada(Exception):
    """El autor ha pulsado «Parar»."""


class Mesa:
    """Lo que hace falta para escribir una historia: el original, su borrador y por dónde va."""

    def __init__(self, taller, archivo):
        self.archivo = archivo
        self.original = Original(taller, archivo)
        carpeta = taller.carpeta.raiz / ".ghostwriter" / "escritura" / archivo.replace("/", "__")
        self.borrador = Borrador(taller, self.original, carpeta)
        self.estado = Estado(carpeta)

    def leer(self):
        """({escena: sus datos}, {escena: su texto}, por dónde va). Lo pendiente que ya no encaja, fuera."""
        proyecto, estado = self.original.abrir(), self.estado.leer()
        historia, prosas = lectura.leer(proyecto.ghost), texto.partir(proyecto.md)
        escenas = {ident: escena for ident, escena in historia.escenas.items() if ident not in historia.trasfondos}
        if not prosas and not oficios.tiene_plan(historia, proyecto.ghost):
            escenas = {}
        estado["por_aprobar"] = {
            ident: parte
            for ident, parte in estado["por_aprobar"].items()
            if ident in escenas and escenas[ident].titulo == parte["titulo"] and prosas.get(ident) == parte.get("sobre")
        }
        return escenas, prosas, estado

    def historia(self):
        return lectura.leer(self.original.abrir().ghost)

    def historia_con_su_texto(self):
        """Con lo que anota el texto: qué idea sostiene cada parte, a qué contesta."""
        actual = self.original.abrir()
        return lectura.leer(anotaciones.combinar(actual.ghost, actual.md)[0])

    @property
    def genero(self):
        return self.historia().genero

    @property
    def oficio(self):
        return oficios.de(self.genero)

    def textos_por_aprobar(self):
        return {escena: parte["texto"] for escena, parte in self.leer()[2]["por_aprobar"].items()}


class PorPasos:
    def __init__(self, taller):
        self.taller = taller
        self.estados = {}  # archivo -> su Estado: el hilo de la IA y la app comparten el cerrojo
        self._parar = False

    def _mesa(self, archivo):
        mesa = Mesa(self.taller, archivo)
        mesa.estado = self.estados.setdefault(archivo, mesa.estado)
        return mesa

    # Lo que pide la app

    def hacer(self, pide):
        """Hace una de las ACCIONES y contesta cómo queda."""
        if pide.get("accion") not in ACCIONES:
            raise ErrorGhost("acción desconocida")
        mesa = self._mesa(pide["archivo"])
        self._corregir(mesa, pide)
        ACCIONES[pide["accion"]](self, mesa, pide)
        return self.ver(pide["archivo"])

    def ver(self, archivo):
        """Todo lo que enseña la pantalla: por dónde va, lo que espera la aprobación y lo que falta."""
        mesa = self._mesa(archivo)
        escenas, prosas, estado = mesa.leer()
        if estado["como"] == PENSANDO and not self._escribiendo(archivo):
            estado["como"] = PARADA  # se cerró la app a medias
        por_aprobar = estado.pop("por_aprobar")
        return {
            **estado,
            "no_puede": _por_que_no(mesa.original.abrir()),
            "cuanto": _cuanto(mesa.genero, estado["ajustes"]),
            "escriben": _quien_escribe(estado) if estado["como"] != PENSANDO else [],
            "partes": [_en_el_indice(escena, prosas, por_aprobar) for escena in escenas.values()],
            "por_aprobar": self._con_su_revision(mesa, por_aprobar) if estado["como"] != PENSANDO else [],
            "discusion": discusion.para_el_autor(mesa, escenas, prosas, estado),
        }

    def _escribiendo(self, archivo):
        tarea = self.taller.tareas.actual
        return self.taller.tareas.leyendo and tarea.get("escribe") and tarea["archivo"] == archivo

    @staticmethod
    def _con_su_revision(mesa, por_aprobar):
        """Cada escena por aprobar, con lo que tenía que contar y lo que conviene mirar."""
        if not por_aprobar:
            return []
        mesa.borrador.poner_al_dia({escena: parte["texto"] for escena, parte in por_aprobar.items()})
        libro, ghost, oficio = mesa.borrador.libro(), mesa.borrador.abrir().ghost, mesa.oficio
        partes = []
        for escena, parte in por_aprobar.items():
            datos, prosa = libro.historia.escenas[escena], anotaciones.limpiar(parte["texto"]).strip()
            avisos = [
                oficio.avisar(libro.historia, escena, aviso["motivo"], parte["texto"])
                for aviso in libro.avisos_de(escena)
            ]
            ausentes, sin_nombrar = respuestas.presencias(libro.nucleo, escena, prosa) if datos.presentes else ([], [])
            partes.append(
                {
                    "escena": escena,
                    "titulo": datos.titulo,
                    "capitulo": datos.capitulo,
                    "que_pasa": encargo.bloque(ghost, escena).get("que_pasa"),
                    "texto": oficio.mostrar(libro.historia, escena, parte["texto"]),
                    "pruebas": oficio.pruebas(libro.historia, escena, parte["texto"], libro.carpeta),
                    "cuenta": [
                        frases.de_linea(hecho.texto.replace("debe", "", 1), libro.historia)
                        for piezas, hecho in datos.debe
                        if piezas[0] not in ("en", "presentes")
                    ],
                    "avisos": [libro.historia.genero.decir(motivo) for motivo in avisos],
                    "le_falta": libro.del_autor(escena) + libro.no_lleva(escena) + libro.le_falta(escena),
                    "ausentes": ausentes,  # parece que están, y el plan no los pone
                    "sin_nombrar": sin_nombrar,
                    "hallazgos": _copias(libro, escena, prosa) + libro.hallazgos(escena)[0],
                    "hay_anterior": bool(parte.get("anterior")),
                }
            )
        return partes

    # Las decisiones del autor

    @staticmethod
    def _corregir(mesa, pide):
        """Guarda lo que el autor ha tocado de lo que espera su aprobación: el `plan`, o los `textos` {escena: texto}."""
        plan, textos = pide.get("plan"), pide.get("textos") or {}
        if not plan and not textos:
            return
        por_aprobar, anotados = mesa.leer()[2]["por_aprobar"], {}
        for escena, prosa in textos.items():
            if escena not in por_aprobar:
                raise ErrorGhost("esa escena ya no está por aprobar")
            texto.exigir_sin_estructura(str(prosa))
            antes = por_aprobar[escena]["texto"]
            suyo = mesa.oficio.anotar(mesa.historia(), escena, str(prosa), antes, del_autor=True)
            anotados[escena] = _con_anotaciones(suyo, antes)
        with mesa.estado.cambiar() as estado:
            if plan and estado["plan"]:
                estado["plan"]["plan"] = plan
            for escena, anotado in anotados.items():
                estado["por_aprobar"][escena]["texto"] = anotado

    def _empezar(self, mesa, pide):
        """Con una idea, planea; si la historia ya tiene escenas sin texto, las escribe."""
        self._ajustar(mesa, pide)
        if mesa.leer()[0]:
            return self._seguir(mesa, pide)
        exigir_en_blanco(mesa.original.abrir())
        idea = " ".join(str(pide.get("idea") or "").split())
        if len(idea) < 10:
            raise ErrorGhost("cuenta la idea en una o dos frases")
        with mesa.estado.cambiar() as estado:
            cuantas = _cuanto(mesa.genero, {"partes": int(pide["escenas"])})["partes"]["es"]
            suya = {"texto": idea, "escenas": cuantas, "peticiones": []}
            estado.update(plan=None, idea=suya)
        self._planear(mesa)

    def _aprobar(self, mesa, pide):
        """Lleva a la historia el plan o las escenas, y sigue si no se le dice que pare. Con el texto entero, si defiende algo,
        lo siguiente es intentar echarlo abajo."""
        if mesa.estado.leer()["plan"]:
            self._aprobar_plan(mesa, bool(pide.get("aunque_choque")))
        else:
            self._aprobar_escenas(mesa)
        if pide.get("sigue", True):
            if self._falta(mesa):
                self._seguir(mesa, pide)
            elif discusion.toca(mesa):
                discusion.refutar(self, mesa, pide)

    def _aprobar_plan(self, mesa, aunque_choque):
        estado = mesa.estado.leer()
        plan, idea = estado["plan"]["plan"], _idea(mesa, estado)
        mesa.borrador.poner_al_dia({})
        propuesta = self.escritor(mesa).planificador.probar(plan, idea, aunque_choque=aunque_choque)
        if propuesta.problemas:
            with mesa.estado.cambiar() as estado:
                estado["plan"] = _guardable(propuesta)
            raise ErrorGhost("este plan no cuadra todavía: mira lo que falta, y cámbialo o pide otro")
        mesa.original.aprobar_plan(mesa.borrador.abrir().ghost)
        with mesa.estado.cambiar() as estado:
            estado.update(plan=None, como=ESPERA)

    @staticmethod
    def _aprobar_escenas(mesa):
        textos = mesa.textos_por_aprobar()
        if not textos:
            raise ErrorGhost("no hay ninguna escena por aprobar")
        if vacias := [escena for escena, prosa in textos.items() if not anotaciones.limpiar(prosa).strip()]:
            raise ErrorGhost(f"la escena {vacias[0]} está vacía: escribe algo o pide otra versión")
        mesa.original.aprobar_escenas(textos, mesa.borrador)
        with mesa.estado.cambiar() as estado:
            estado.update(por_aprobar={}, como=ESPERA)

    def _pedir_cambios(self, mesa, pide):
        """«Que Clara no llore», «más corto»: el plan o una escena, otra vez y con eso."""
        peticion = " ".join(str(pide.get("peticion") or "").split())
        if not peticion:
            raise ErrorGhost("di qué quieres cambiar")
        if mesa.estado.leer()["plan"]:
            with mesa.estado.cambiar() as estado:
                estado["idea"]["peticiones"].append(peticion)
            return self._planear(mesa, desde=mesa.estado.leer()["plan"]["plan"])
        escena = pide["escena"]
        anotado = self._por_aprobar(mesa, escena)["texto"]

        def cambiar(escritor, vez):
            borrador = escritor.cambiar(escena, anotado, peticion, semilla=vez)
            escritor.arnes.revisar(NOMBRE, escena)
            return borrador

        self._otra_version(mesa, escena, cambiar)

    def _poner_presente(self, mesa, pide):
        """El autor dice que alguien está en la escena, aunque el plan no lo ponga."""
        escena, quien = pide["escena"], pide["personaje"]
        self._por_aprobar(mesa, escena)
        if quien not in mesa.historia().personajes:
            raise ErrorGhost(f"«{quien}» no es un personaje de esta historia")
        with mesa.estado.cambiar() as estado:
            parte = estado["por_aprobar"][escena]
            parte["texto"] = re.sub(
                r"(?m)^:: presentes .*$",
                lambda linea: f"{linea[0].rstrip()}, {sintaxis.entrecomillar(quien)}",
                parte["texto"],
                count=1,
            )

    def _volver_a_la_anterior(self, mesa, pide):
        """La versión de antes de pedir otra. Vale para ir y volver."""
        escena = pide["escena"]
        if not self._por_aprobar(mesa, escena).get("anterior"):
            raise ErrorGhost("esa escena no tiene otra versión")
        with mesa.estado.cambiar() as estado:
            parte = estado["por_aprobar"][escena]
            parte["texto"], parte["anterior"] = parte["anterior"], parte["texto"]

    def _rehacer(self, mesa, pide):
        """Otra versión desde cero: del plan o de una escena."""
        if mesa.estado.leer()["plan"]:
            return self._planear(mesa)
        escena = pide["escena"]
        self._por_aprobar(mesa, escena)
        self._otra_version(mesa, escena, lambda escritor, vez: _escribir(escritor, escena, vez))

    @staticmethod
    def _por_aprobar(mesa, escena):
        por_aprobar = mesa.leer()[2]["por_aprobar"]
        if escena not in por_aprobar:
            raise ErrorGhost("esa escena ya no está por aprobar")
        return por_aprobar[escena]

    def _seguir(self, mesa, _pide):
        """Escribe lo que falta hasta que toque parar. Tras un plan a medias, vuelve a planear."""
        escenas, _, estado = mesa.leer()
        if not escenas:
            if not estado["idea"]:
                raise ErrorGhost("cuenta antes la idea")
            return self._planear(mesa)
        if not self._falta(mesa):
            if discusion.por_contestar(mesa):
                return self.trabajar(mesa, lambda: discusion.escribir_las_respuestas(self, mesa))
            raise ErrorGhost("todas las escenas del plan tienen ya su texto")
        self.trabajar(mesa, lambda: self._escribir_lo_que_falta(mesa))

    def _parar_ya(self, mesa, _pide):
        """No se corta a medias: para en cuanto el modelo acabe lo que está diciendo."""
        if self._escribiendo(mesa.archivo):
            self._parar = True

    def _ajustar(self, mesa, pide):
        with mesa.estado.cambiar() as estado:
            if pide.get("parar") in PARADAS:
                estado["ajustes"]["parar"] = pide["parar"]
            if pide.get("modelo") in ollama.QUE_ESCRIBEN:
                estado["ajustes"]["modelo"] = pide["modelo"]
            for que in ("palabras", "versos"):
                if pide.get(que):
                    estado["ajustes"][que] = _cuanto(mesa.genero, {que: int(pide[que])})[que]["es"]

    def _descartar(self, mesa, _pide):
        """Tira lo que está por aprobar: el plan, o las escenas. La historia no cambia."""
        if self._escribiendo(mesa.archivo):
            raise ErrorGhost("la IA está escribiendo: párala antes")
        with mesa.estado.cambiar() as estado:
            estado.update(plan=None, por_aprobar={}, como=None, error=None)

    @staticmethod
    def _falta(mesa):
        """Las escenas del plan que no tienen texto, ni suyo ni por aprobar."""
        escenas, prosas, estado = mesa.leer()
        return [escena for escena in escenas if escena not in prosas and escena not in estado["por_aprobar"]]

    # Lo que hace la IA, en su hilo

    def exigir_que_pueda(self, mesa):
        if no_puede := _por_que_no(mesa.original.abrir()):
            raise ErrorGhost(no_puede)
        self.taller.tareas.exigir_libre()

    def trabajar(self, mesa, hacer):
        self.exigir_que_pueda(mesa)
        genero, self._parar = mesa.genero, False
        with mesa.estado.cambiar() as estado:
            estado.update(como=PENSANDO, error=None, diario=[])

        def trabajo(_avance):
            try:
                hacer()
                como, error = ESPERA, None
            except Parada:
                como, error = PARADA, None
            except Exception as e:
                como, error = ERROR, genero.decir(str(e))
                raise
            finally:
                with mesa.estado.cambiar() as estado:
                    estado.update(como=como, error=error, ahora=None)
            return {}

        self.taller.tareas.empezar(trabajo, archivo=mesa.archivo, manuscrito="el borrador", escribe=True)

    def _exigir_seguir(self):
        if self._parar:
            raise Parada

    def decir(self, mesa):
        def decir(dicho):
            self._exigir_seguir()
            with mesa.estado.cambiar() as estado:
                estado["diario"].append(dicho.strip())

        return decir

    def escritor(self, mesa):
        ajustes = mesa.estado.leer()["ajustes"]
        return Escritor(
            mesa.borrador,
            NOMBRE,
            Modelo(_el_elegido(ajustes), antes=self._exigir_seguir),
            palabras=ajustes.get("palabras"),
            versos=ajustes.get("versos"),
            decir=self.decir(mesa),
            genero=mesa.genero,
        )

    def _planear(self, mesa, desde=None):
        def hacer():
            mesa.borrador.poner_al_dia({})
            planificador, vez = self.escritor(mesa).planificador, self.otra_vez(mesa)
            antes = _idea(mesa, mesa.estado.leer())
            idea = planificador.reunir(antes)
            mismo = idea.material == antes.material
            if not mismo:
                with mesa.estado.cambiar() as estado:  # el plan de antes citaba otras notas
                    estado.update(material=idea.material, plan=None)
            propuesta = planificador.planear(idea, desde=desde if mismo else None, semilla=100 * vez)
            guardar(propuesta, idea)  # ya se puede leer, aunque se pare antes de discutirlo
            guardar(planificador.discutir(propuesta, idea), idea)

        def guardar(propuesta, idea):
            with mesa.estado.cambiar() as estado:
                estado.update(plan=_guardable(propuesta), material=propuesta.material or idea.material)

        self.trabajar(mesa, hacer)

    def _escribir_lo_que_falta(self, mesa):
        while falta := self._falta(mesa):
            escena = falta[0]
            self.una_escena(mesa, escena, lambda escritor, vez, escena=escena: _escribir(escritor, escena, vez), 0)
            if self._toca_parar(mesa, escena):
                return
        if discusion.toca(mesa):
            discusion.intentar(self, mesa)

    def _otra_version(self, mesa, escena, escribir):
        """El texto de antes se queda hasta que haya otro."""
        self.trabajar(mesa, lambda: self.una_escena(mesa, escena, escribir, self.otra_vez(mesa)))

    def una_escena(self, mesa, escena, escribir, vez):
        """`escribir(escritor, vez)` deja la escena en el borrador."""
        with mesa.estado.cambiar() as estado:
            estado["ahora"] = escena
        demas = {otra: suyo for otra, suyo in mesa.textos_por_aprobar().items() if otra != escena}
        mesa.borrador.poner_al_dia(demas)
        self.decir(mesa)("Escribiéndola…" if not vez else "Escribiendo otra versión…")
        try:
            escribir(self.escritor(mesa), 100 * vez)
        except Parada:  # si ya estaba escrita y solo faltaba pulirla, no se tira
            if not vez:
                self._dejar_por_aprobar(mesa, escena)
            raise
        self._dejar_por_aprobar(mesa, escena)

    @staticmethod
    def otra_vez(mesa):
        """Un número nuevo cada vez que se pide otra versión de algo."""
        with mesa.estado.cambiar() as estado:
            estado["veces"] += 1
            return estado["veces"]

    @staticmethod
    def _dejar_por_aprobar(mesa, escena):
        libro, sobre = mesa.borrador.libro(), mesa.leer()[1].get(escena)
        if escena in libro.prosas:
            with mesa.estado.cambiar() as estado:
                estado["por_aprobar"][escena] = {
                    "titulo": libro.historia.escenas[escena].titulo,
                    "texto": libro.prosas[escena],
                    "anterior": estado["por_aprobar"].get(escena, {}).get("texto") or sobre,
                    "sobre": sobre,
                }

    def _toca_parar(self, mesa, escena):
        """Según lo que haya elegido el autor. Si no toca, las escenas entran solas en la historia."""
        escenas, _, estado = mesa.leer()
        parar = estado["ajustes"]["parar"]
        if parar == "parte":
            return True
        if parar == "capitulo":
            falta = self._falta(mesa)
            return not falta or escenas[falta[0]].capitulo != escenas[escena].capitulo
        with self.taller.turno:
            libro = mesa.borrador.libro()
            abiertos, sin_revisar = libro.hallazgos(escena)
            suyo = anotaciones.limpiar(estado["por_aprobar"][escena]["texto"]).strip()
            ausentes, _ = respuestas.presencias(libro.nucleo, escena, suyo)
            dudas = [*libro.avisos_de(escena), *ausentes, *_copias(libro, escena, suyo)]
            dudas += [uno for uno in abiertos if uno["tipo"] in SON_DUDAS]
            if dudas or sin_revisar or len(abiertos) >= MUCHO_POR_PULIR:
                return True
            self._aprobar_escenas(mesa)
        return False


ACCIONES = {
    "empezar": PorPasos._empezar,
    "aprobar": PorPasos._aprobar,
    "cambiar": PorPasos._pedir_cambios,
    "presente": PorPasos._poner_presente,
    "anterior": PorPasos._volver_a_la_anterior,
    "corregir": lambda *_: None,  # lo que manda ya se ha guardado
    "rehacer": PorPasos._rehacer,
    "seguir": PorPasos._seguir,
    "parar": PorPasos._parar_ya,
    "ajustar": PorPasos._ajustar,
    "descartar": PorPasos._descartar,
    "refutar": discusion.refutar,
    "contestar": discusion.contestar,
    "no_hace_falta": discusion.no_hace_falta,
}


def _escribir(escritor, escena, semilla):
    borrador = escritor.escribir_escena(escena, semilla)
    escritor.revisar(borrador)


def _copias(libro, escena, prosa):
    """Las frases calcadas de otra escena, como hallazgos."""
    otras = {otra: anotaciones.limpiar(suyo) for otra, suyo in libro.prosas.items() if otra != escena}
    return [
        {"tipo": "copia", "motivo": f"Repite casi igual una frase de la escena {donde}", "cita": frase}
        for frase, donde in retoques.copiadas(prosa, otras)
    ]


def _idea(mesa, estado):
    """El encargo, con lo que el autor ya tiene en su historia."""
    idea, original = estado["idea"], mesa.original.abrir()
    return Idea(
        idea["texto"],
        idea["escenas"],
        lectura.leer(original.ghost).su_titulo,
        tuple(idea["peticiones"]),
        original.ghost,
        original.ruta_ghost.parent,
        estado["material"],
    )


def _guardable(propuesta: Propuesta):
    return {"plan": propuesta.plan, "problemas": propuesta.problemas, "dudas": propuesta.dudas}


def _con_anotaciones(prosa, anotado):
    """El texto del autor, con las anotaciones que ya llevaba el de la IA."""
    lineas = [linea.strip() for linea in anotado.split("\n") if linea.lstrip().startswith("::")]
    return "\n\n".join(filter(None, [prosa.replace("\r\n", "\n").strip(), "\n".join(lineas)]))


def _en_el_indice(escena, prosas, por_aprobar):
    como = "falta"
    if escena.id in por_aprobar:
        como = "cambiada" if escena.id in prosas else "por aprobar"
    elif escena.id in prosas:
        como = "escrita"
    return {"escena": escena.id, "titulo": escena.titulo, "capitulo": escena.capitulo, "como": como}


def _por_que_no(proyecto):
    """Si la IA no puede escribir en esta historia, por qué."""
    historia = lectura.leer(proyecto.ghost)
    if historia.origen:
        return f"El texto sale de {historia.origen}: se escribe en Word y Ghostwriter lo sigue."
    if not historia.escenas:
        try:
            exigir_en_blanco(proyecto)
        except ErrorGhost as e:
            return str(e)[:1].upper() + str(e)[1:] + "."
    if chocan := lo_pedido.choques(historia):
        parte, choque = chocan[0]
        donde = f" (escena {parte})" if parte else ""
        return historia.genero.decir(f"No cabe todo lo que pides{donde}. {lo_pedido.decir(choque)}.")
    if historia.genero.argumenta and not historia.fuentes:
        return "Añade antes tus documentos en «Fuentes»: la IA solo escribe con lo que hay en ellos."
    return None


def _el_elegido(ajustes):
    """El modelo que ha elegido el autor, si sigue instalado; si no, el mejor que tenga."""
    hay = ollama.los_que_escriben()
    return ajustes.get("modelo") if ajustes.get("modelo") in hay else hay[0]


def _quien_escribe(estado):
    """Los modelos entre los que puede elegir."""
    elegido = _el_elegido(estado["ajustes"])
    return [
        {"modelo": modelo, "dice": ollama.QUE_ESCRIBEN[modelo], "este": modelo == elegido}
        for modelo in ollama.los_que_escriben()
    ]


def _cuanto(genero, elegido):
    """{"palabras": {"es", "de", "a"}…}: lo que se puede elegir en este texto, y lo que hay elegido. Si solo cabe un
    número, «de» y «a» son el mismo."""
    suya, salida = genero.configuracion(), {}
    for que, (minimo, maximo, normal) in CUANTO.items():
        de, a = suya.limites(que, minimo, maximo)
        es = suya.cuantas(que, elegido.get(que), normal)
        salida[que] = {"es": max(de, min(a, es)), "de": de, "a": a}
    return salida
