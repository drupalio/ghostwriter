"""Escribe un libro entero con el modelo local, a través del arnés."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ghostwriter.arnes import texto
from ghostwriter.catalogo.piezas import ESCRIBIR, FRASEAR
from ghostwriter.escritor import encargo, oficios, retoques
from ghostwriter.escritor.adversario import en_la_prosa
from ghostwriter.escritor.adversario import textos as del_tribunal
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.oficio import Parte
from ghostwriter.escritor.planificador import Planificador
from ghostwriter.fuentes import respaldo
from ghostwriter.lenguaje import frases, generos, instrucciones, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.peticiones import CUANTO
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision import imagenes
from ghostwriter.revision.auditor import SE_ADELANTA, por_anotar
from ghostwriter.revision.auditor_de_datos import COMPRUEBALO, PARECE_FALSO
from ghostwriter.textos import lo_pedido, los_datos, repartidos
from ghostwriter.textos.avisos import CLASES as DEL_TEXTO

CORTADA = "Esta frase tiene una palabra cortada por la mitad y no se entiende: escríbela entera."
YA_VISTO = (
    "{imagen} ya han salido juntas en {veces} escenas: cuenta lo mismo con otro detalle, uno que solo pueda darse aquí. "
    "Las cosas se siguen llamando por su nombre: cambia lo que se hace con ellas"
)
SIN_PRESENTAR = (
    "«{nombre}» no está en el plan ni ha salido antes: no le pongas nombre, di quién o qué es («aquel hombre»)"
)
YA_DESCRITO = "El lector ya sabe cómo es «{que}»: aquí basta con su nombre, sin describirlo otra vez"
SIN_SALIR = (
    "el texto no lo nombra."  # la pista que sí es un fallo; si se nombra a quien no está, puede que solo se hable de él
)
DE_FUENTES = (respaldo.FALSO, respaldo.SIN_FUENTE)  # avisos que dicen en qué frase está el problema
ENCOGE = 0.6  # si al corregirlo se queda en menos de esto, no lo ha corregido: lo ha borrado
DE_LA_ESCENA = 0.15  # lo que se le puede quitar de una vez: con más, se quedaría en nada
MUY_CORTA = 40  # palabras: el modelo se ha quedado a medias, salvo que se le pidieran pocas
PALABRAS, VERSOS = CUANTO["palabras"][-1], CUANTO["versos"][-1]  # los de una parte, si no se dice otra cosa
SIN_CAMBIOS = "la IA no ha cambiado nada: prueba a pedirlo de otra manera, más concreta"


@dataclass
class Borrador:
    """Una escena a medio hacer: lo que se le pidió al modelo, lo que lleva escrito y las anotaciones de su plan."""

    escena: str
    mensajes: list
    prosa: str
    anotaciones: list
    anotado: str = ""  # el texto de partida, si ya lo había: sus citas conservan su número
    corrector: Corrector | None = None  # el suyo, con lo que se pide para esta parte


def _pesan(problemas):
    """Lo que falta va antes que lo demás: vale la pena tenerlo aunque luego haya que pulir su frase."""
    return sum(problema.falta for problema in problemas), len(problemas)


def _borra(borrador, nueva):
    """Quitar lo que no gusta es la manera más fácil de no dejar fallos. Si el texto era demasiado largo, se puede."""
    antes, ahora = len(borrador.prosa.split()), len(nueva.split())
    return ahora < min(antes, borrador.corrector.palabras) * ENCOGE


def _igual(una, otra):
    return una.split() == otra.split()


class Escritor:
    def __init__(
        self,
        arnes,
        proyecto,
        modelo,
        palabras=None,
        rondas=2,
        revisar=True,
        decir=print,
        genero=generos.NOVELA,
        versos=None,
    ):
        """`palabras` y `versos`: los de cada parte, si se han elegido esta vez. Manda lo que pida el .ghost."""
        self.arnes, self.proyecto, self.modelo, self.genero = arnes, proyecto, modelo, genero
        self.decir = lambda dicho: decir(genero.decir(dicho))
        self.palabras, self.rondas, self.versos = palabras, rondas, versos
        self.oficio = oficios.de(genero)
        self.con_revision = revisar
        modelo.temperatura = self.oficio.temperatura
        self.planificador = Planificador(arnes, proyecto, modelo, self.decir, self.oficio, genero)
        self.problemas = []  # lo que se queda sin arreglar, para el resumen

    def ghost(self):
        return self.arnes.abrir(self.proyecto).ghost

    def _historia(self):
        return lectura.leer(self.ghost())

    def prosas(self):
        return texto.partir(self.arnes.abrir(self.proyecto).md)

    def tiene_plan(self):
        try:
            return bool(self.prosas()) or oficios.tiene_plan(self._historia(), self.ghost())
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
            elif self.con_revision and not self.oficio.autor and self.arnes.libro(self.proyecto).hallazgos(escena)[1]:
                self.decir(f"{cual}, ya escrita; la reviso.")
                self.revisar(self._borrador(escena, self.prosas()[escena]))

    # Escribir

    def _borrador(self, escena, anotado=""):
        ghost = self.ghost()
        historia, estado = lectura.leer(ghost), self.arnes.estado(self.proyecto, escena)
        if self.oficio.idea:
            estado = {**estado, "idea": self.oficio.idea(historia, ghost, escena, self.modelo)}
        if self.genero.cuenta:
            libro = self.arnes.libro(self.proyecto)
            estado = {**estado, "ya_hecho": libro.cuaderno.apuntes_de_antes(escena, libro.nucleo)}
        genero = historia.genero.en(historia.escenas[escena])
        palabras = genero.configuracion().cuantas("palabras", self.palabras, PALABRAS)
        pedido = self.oficio.pedido(historia, ghost, escena, estado, palabras)
        mensajes = [
            {"role": "system", "content": instrucciones.con_reglas(self.oficio.escribe, genero, ESCRIBIR, FRASEAR)},
            {"role": "user", "content": instrucciones.al_final(pedido, genero, ESCRIBIR, FRASEAR)},
        ]
        prosa, anotaciones_del_plan = (
            self.oficio.mostrar(historia, escena, anotado),
            encargo.anotar(historia, ghost, escena),
        )
        corrector = Corrector(self.modelo, palabras, self.oficio, genero, historia)
        return Borrador(escena, mensajes, prosa, anotaciones_del_plan, anotado, corrector)

    def escribir_escena(self, escena, semilla=0):
        """Con otra `semilla`, sale otra versión."""
        if self.oficio.autor:
            return self._con_su_autor(escena, self._autor(escena, semilla).escribir())
        borrador = self._borrador(escena)
        escribir = borrador.corrector.escribir
        prosa = escribir(borrador.mensajes, semilla + 1)
        if len(prosa.split()) < min(MUY_CORTA, borrador.corrector.palabras // 3):
            prosa = escribir(borrador.mensajes, semilla + 2) or prosa
        if not prosa.strip():
            raise ErrorGhost(f"el modelo no escribió nada para la escena {escena}")
        if vueltas := self.oficio.vueltas(prosa):
            otra = escribir(borrador.mensajes, semilla + 3)
            prosa = otra if otra.strip() and self.oficio.vueltas(otra) < vueltas else prosa
        borrador.prosa = prosa
        respuesta, problemas = self.poner(borrador, prosa)
        self.decir(
            f"  Escrita: {respuesta['palabras']} palabras, {self._como_queda(respuesta)}, "
            f"{len(problemas)} cosa{'s' if len(problemas) != 1 else ''} por pulir."
        )
        respuesta = self._corregir(borrador, respuesta, problemas)
        if motivos := [aviso["motivo"] for aviso in respuesta.get("en_esta_escena", [])]:
            self.problemas.append(f"La escena {escena} no compila: {'; '.join(motivos)}")
        return borrador

    def _autor(self, escena, semilla):
        ghost = self.ghost()
        historia = lectura.leer(ghost)
        suya = historia.genero.en(historia.escenas[escena]).configuracion()
        parte = Parte(historia, ghost, escena, suya.cuantas("versos", self.versos, VERSOS))
        return self.oficio.autor(self.modelo, parte, lambda dicho: self.decir(f"  {dicho}"), semilla)

    def _con_su_autor(self, escena, texto):
        """Lo que escribe un oficio a su manera ya viene comprobado: se pone, y lo que no cuadre lo decide el autor."""
        if not texto.strip():
            raise ErrorGhost(f"el modelo no escribió nada para la escena {escena}")
        borrador = Borrador(escena, [], texto, [])
        respuesta, _ = self.poner(borrador, texto)
        fallan = len(respuesta.get("en_esta_escena", []))
        con_forma = lectura.leer(self.ghost()).escenas[escena].forma
        self.decir(f"  Hecho{f': {fallan} por mirar' if fallan else ': cumple su forma' if con_forma else ''}.")
        return borrador

    @staticmethod
    def _como_queda(respuesta):
        avisos = respuesta.get("en_esta_escena", [])
        if not avisos:
            return "cuadra con el resto"
        clase = avisos[0]["clase"]
        if clase in DE_FUENTES:
            return "con algo sin respaldar"
        return "se sale de lo que se pide" if clase in DEL_TEXTO else "choca con el resto"

    def cambiar(self, escena, anotado, peticion, semilla=0):
        """La escena, reescrita como pide el autor. No se le corrige nada más: se perdería lo que ha pedido."""
        if self.oficio.autor:
            nueva = self._autor(escena, semilla).cambiar(anotado, peticion)
            if _igual(nueva, anotado):
                raise ErrorGhost(SIN_CAMBIOS)
            return self._con_su_autor(escena, nueva)
        borrador = self._borrador(escena, anotado)
        mensajes = [
            *borrador.mensajes,
            {"role": "assistant", "content": borrador.prosa},
            {"role": "user", "content": borrador.corrector.pedir_cambio(peticion)},
        ]
        nueva = borrador.corrector.escribir(mensajes, semilla + 1)
        if _igual(nueva, borrador.prosa):  # un modelo pequeño a veces devuelve el texto tal cual
            insiste = f"Has devuelto el mismo texto. Esta vez tiene que notarse el cambio: {peticion}"
            nueva = borrador.corrector.escribir([*mensajes, {"role": "user", "content": insiste}], semilla + 101)
        if not nueva.strip() or _igual(nueva, borrador.prosa):
            raise ErrorGhost(SIN_CAMBIOS)
        borrador.prosa = nueva
        self.poner(borrador, nueva)
        return borrador

    # Cuando le llevan la contraria

    def contestar(self, escena, nombres, semilla=0):
        """La parte, con un párrafo más: el que contesta a esas objeciones. Lo que ya decía no se toca."""
        borrador, historia = self._borrador(escena, self.prosas()[escena]), self._historia()
        objeciones = "\n".join(f"- {historia.objeciones[nombre].texto}" for nombre in nombres)
        mensajes = [
            *borrador.mensajes,
            {"role": "assistant", "content": borrador.prosa},
            {"role": "user", "content": self.genero.decir(del_tribunal.CONTESTA).format(objeciones=objeciones)},
        ]
        parrafo = borrador.corrector.escribir(mensajes, semilla + 1)
        ya_dichas = [frase for frase, _ in retoques.copiadas(parrafo, {escena: borrador.prosa})]
        parrafo = retoques.sin_repetidas(parrafo, ya_dichas).strip()
        if not parrafo:
            raise ErrorGhost(f"el modelo no ha sabido qué contestar en la escena {escena}: prueba otra vez")
        borrador.prosa = f"{borrador.prosa}\n\n{parrafo}"
        self.poner(borrador, borrador.prosa)
        self._poner_bien_las_citas(borrador, self._que_puede_arreglar(escena))
        return borrador

    def concluir(self, escena, semilla=0):
        """La última parte, otra vez, para que no concluya más de lo que ha quedado en pie."""
        historia = self._historia()
        objeciones = "\n".join(f"- {una.texto}" for una in historia.objeciones.values())
        peticion = self.genero.decir(del_tribunal.CONCLUYE).format(tesis=historia.tesis, objeciones=objeciones)
        borrador = self.cambiar(escena, self.prosas()[escena], peticion, semilla)
        self._poner_bien_las_citas(borrador, self._que_puede_arreglar(escena))
        return borrador

    def _corregir(self, borrador, respuesta, problemas):
        """Unas rondas de arreglos, mientras mejoren: de cada cinco que siguen a una que no mejora, sirve una. Devuelve la respuesta
        del arnés a lo que queda."""
        for ronda in range(self.rondas):
            if not problemas:
                break
            nueva, como = borrador.corrector.arreglar(borrador.mensajes, borrador.prosa, problemas, semilla=3 + ronda)
            if not nueva.strip():
                continue
            otra, quedan = self.poner(borrador, nueva)
            if _pesan(quedan) < _pesan(problemas) and otra["compila"] >= respuesta["compila"]:
                self.decir(f"  {como}: {len(problemas)} → {len(quedan)} por pulir.")
                borrador.prosa, respuesta, problemas = nueva, otra, quedan
            else:
                self.decir(f"  {como}, no mejora ({len(quedan)}): me quedo con la anterior.")
                respuesta, problemas = self.poner(borrador, borrador.prosa)
                break
        nueva = retoques.sin_repetidas(borrador.prosa, self._ya_dichas(borrador))
        if nueva != borrador.prosa and not _borra(borrador, nueva):
            self.decir("  Quitado lo que ya estaba dicho.")
            borrador.prosa, respuesta = nueva, self.poner(borrador, nueva)[0]
        return respuesta

    def _ya_dichas(self, borrador):
        """Las frases que sobran seguro. En una historia o en una receta, ninguna: repetir puede ser a propósito."""
        if self.genero.argumenta:
            return [frase for frase, _ in self._repite(borrador)]
        historia, frases = self._historia(), [frase for _, frase in retoques.en_frases(borrador.prosa)]
        return [frase for frase in frases if repartidos.de_otra(historia, borrador.escena, frase)]

    def _repite(self, borrador, prosa=None):
        """Lo que ya dice otra escena, o esta misma si es un texto que argumenta: [(frase, en qué escena)]."""
        prosa, escena = borrador.prosa if prosa is None else prosa, borrador.escena
        otras = {ident: anotaciones.limpiar(otra) for ident, otra in self.prosas().items() if ident != escena}
        de_aqui = [(frase, escena) for frase in retoques.repetidas(prosa)] if self.genero.argumenta else []
        return list(dict(de_aqui + retoques.copiadas(prosa, otras)).items())

    def poner(self, borrador, prosa):
        """Escribe la escena con sus anotaciones y devuelve (respuesta del arnés, problemas que puede arreglar)."""
        escena, historia = borrador.escena, self._historia()
        anotada = self.oficio.anotar(historia, escena, prosa, borrador.anotado)
        respuesta = self.arnes.escribir(self.proyecto, escena, anotada + "\n\n" + "\n".join(borrador.anotaciones))
        if not respuesta.get("guardado"):
            raise ErrorGhost(f"la escena {escena} no se pudo guardar: {respuesta.get('error')}")
        problemas = [
            self._de_aviso(aviso, self.oficio.avisar(historia, escena, aviso["motivo"], borrador.anotado))
            for aviso in respuesta.get("en_esta_escena", [])
        ]
        problemas += [Problema(motivo, falta=True, al_final=True) for motivo in respuesta.get("le_falta", [])]
        problemas += [Problema(motivo, falta=True) for motivo in respuesta.get("no_lleva", [])]
        problemas += [Problema(pista) for pista in respuesta.get("pistas", []) if pista.endswith(SIN_SALIR)]
        problemas += [
            Problema(**retoques.para_el_modelo(estorbo, historia))
            for estorbo in respuesta.get("estilo", [])
            if self._sabe_arreglarlo(estorbo)
        ]
        # En una historia, la frase es parte de lo que pasa: sin ella, la siguiente no se sabe de qué habla
        cuenta = self.genero.cuenta
        que_hacer = (
            "cuéntalo de otra manera, con palabras corrientes y sin sinónimos raros"
            if cuenta
            else "di otra cosa, o devuélvela vacía"
        )
        problemas += [
            Problema(f"Esta frase repite casi igual otra de la escena {donde}: {que_hacer}.", frase, se_queda=cuenta)
            for frase, donde in self._repite(borrador, prosa)
        ]
        problemas += self._lo_de_siempre(escena, prosa) + self._sin_presentar(escena, prosa)
        problemas += [
            Problema(motivo, frase, se_queda=True)
            for frase, motivo in en_la_prosa.mal_contadas(historia, escena, prosa, self.modelo)
        ]
        problemas += [Problema(CORTADA, frase) for frase in retoques.cortadas(prosa)]
        return respuesta, [problema._replace(motivo=self.genero.decir(problema.motivo)) for problema in problemas]

    def _sin_presentar(self, escena, prosa):
        """Las frases en las que alguien estrena nombre. En lo que no se cuenta como una historia, los nombres son de verdad."""
        if not self.genero.cuenta:
            return []
        lo_dicho = "\n".join([self.ghost(), *(suya for otra, suya in self.prosas().items() if otra != escena)])
        return [
            Problema(SIN_PRESENTAR.format(nombre=nombre), frase, se_queda=True)
            for nombre in encargo.sin_presentar(prosa, lo_dicho)
            for _, frase in retoques.en_frases(prosa)
            if nombre in frase
        ]

    def _lo_de_siempre(self, escena, prosa):
        """Las frases con una imagen que ya ha salido en muchas escenas, primero las que más."""
        if not self.genero.cuenta:
            return []
        libro = self.arnes.libro(self.proyecto)
        vuelven = imagenes.que_vuelven(prosa, libro.gastadas(escena), libro.historia)
        vuelven.sort(key=lambda una: -len(una[1].escenas))
        describe = encargo.comentarios(self.ghost())
        como_son = [describe.get(objeto, objeto) for objeto in libro.historia.objetos]
        como_son += [que for verbo, _, que, _, _ in libro.historia.datos if verbo == "dato"]

        def motivo(imagen):
            if que := imagenes.lo_que_describe(imagen, como_son):
                return YA_DESCRITO.format(que=que)
            return YA_VISTO.format(imagen=imagenes.decir(imagen), veces=len(imagen.escenas))

        return [Problema(motivo(imagen), frase, se_queda=True, imagen=True) for frase, imagen in vuelven]

    @staticmethod
    def _de_aviso(aviso, motivo):
        if aviso["clase"] not in DEL_TEXTO:
            return Problema(f"Choca con el resto del libro: {motivo}")
        cita = next((hecho["cita"] for hecho in aviso["hechos"] if hecho.get("cita")), None)
        return Problema(motivo, cita)

    # Revisar: el auditor, el crítico y el estilo

    def revisar(self, borrador):
        """Pasa la escena, ya escrita, por la revisión, y arregla lo que diga mientras mejore."""
        if self.oficio.autor:
            self._hallazgos(borrador.escena)  # queda apuntado para el autor: aquí no hay nada que reescribir
            return
        abiertos = self._que_puede_arreglar(borrador.escena)
        if self._anotar_lo_que_cuenta(borrador):
            abiertos = self._que_puede_arreglar(borrador.escena, repaso=True)
        if abiertos is None:
            return
        self.decir(
            f"  Revisada: {len(abiertos)} hallazgo{'s' if len(abiertos) != 1 else ''} del auditor, el crítico "
            "y el estilo."
        )
        self._leer_lo_guardado(borrador)
        abiertos = self._poner_bien_las_citas(borrador, abiertos)
        solo_lo_dicho = los_datos.mejor_que_falte(self.genero)
        if abiertos and solo_lo_dicho:
            abiertos = self._quitar_lo_inventado(borrador, abiertos)
        for ronda in range(self.rondas):
            if not abiertos:
                break
            historia = self._historia()
            problemas = [Problema(**retoques.para_el_modelo(hallazgo, historia)) for hallazgo in abiertos]
            nueva, como = borrador.corrector.arreglar(borrador.mensajes, borrador.prosa, problemas, semilla=7 + ronda)
            if not nueva.strip():
                continue
            quedan = None if self._estropea(borrador, nueva) else self._que_puede_arreglar(borrador.escena, repaso=True)
            if quedan is not None and len(quedan) < len(abiertos):
                self.decir(f"  {como} tras la revisión: {len(abiertos)} → {len(quedan)} hallazgos.")
                borrador.prosa, abiertos = nueva, quedan
            else:
                self.decir(f"  {como} tras la revisión, no mejora: vuelvo a la anterior.")
                self.poner(borrador, borrador.prosa)
                self._hallazgos(borrador.escena, repaso=True)
                break  # otra ronda después de una que no mejora solo sirve una vez de cada doce
        if abiertos and solo_lo_dicho:
            abiertos = self._quitar_lo_inventado(borrador, abiertos, tambien_lo_falso=True)
        abiertos = self._quitar_lo_adelantado(borrador, abiertos)
        if abiertos:
            self.problemas.append(
                f"La escena {borrador.escena} queda con {len(abiertos)} hallazgo(s) abiertos: los tienes en la app, "
                "en «Pulir»."
            )

    def _leer_lo_guardado(self, borrador):
        """El texto como está en el manuscrito, que es del que habla la revisión: al guardarlo se le ponen citas que faltaban, y quién
        lo dice. Sin esto, la frase señalada no se encontraba, y se volvía a escribir la parte entera."""
        borrador.anotado = self.prosas()[borrador.escena]
        borrador.prosa = self.oficio.mostrar(self._historia(), borrador.escena, borrador.anotado)

    def _poner_bien_las_citas(self, borrador, abiertos):
        """Las que no apoyan lo que se dice, si se sabe cuál lo apoya o que es una opinión. No hay nada que escribir: se cambian
        o se quitan, y si entonces algo se queda sin respaldo, se dejan. Devuelve lo que queda abierto."""
        cambiadas = 0
        for uno in abiertos or []:
            if "en_su_lugar" not in uno:
                continue
            self._leer_lo_guardado(borrador)
            de_antes = borrador.prosa
            chocaban = len(self.arnes.libro(self.proyecto).avisos_de(borrador.escena))
            nueva = self.oficio.con_otras_pruebas(
                self._historia(), borrador.escena, de_antes, uno["cita"], uno["en_su_lugar"], borrador.anotado
            )
            if nueva == de_antes:
                continue
            self.poner(borrador, nueva)
            if len(self.arnes.libro(self.proyecto).avisos_de(borrador.escena)) > chocaban:
                self.poner(borrador, de_antes)
            else:
                borrador.prosa, cambiadas = nueva, cambiadas + 1
        if not cambiadas:
            return abiertos
        self._leer_lo_guardado(borrador)
        self.decir(f"  Citas puestas en su sitio: {cambiadas}.")
        return self._que_puede_arreglar(borrador.escena, repaso=True)

    def _anotar_lo_que_cuenta(self, borrador):
        """Si en la escena alguien se entera de algo que el lector ya sabe, no sobra: le faltaba la anotación. Dice si ha puesto
        alguna. No la pone si no cuadra con el resto o si habla de alguien que no está: eso lo verá el autor."""
        libro, puestas = self.arnes.libro(self.proyecto), []
        ya_se_sabe, historia = libro.ya_se_sabe(borrador.escena), libro.historia
        ausentes = set(historia.personajes) - set(historia.escenas[borrador.escena].presentes)
        for hecho in dict.fromkeys(por_anotar(hallazgo) for hallazgo in libro.hallazgos(borrador.escena)[0]):
            nombres = set(re.findall(r"\w+", hecho))
            if not ya_se_sabe & nombres or ausentes & nombres or f":: {hecho}" in borrador.anotaciones:
                continue
            chocaban = len(self.arnes.libro(self.proyecto).avisos)
            borrador.anotaciones.append(f":: {hecho}")
            try:
                self.poner(borrador, borrador.prosa)
                cuadra = len(self.arnes.libro(self.proyecto).avisos) <= chocaban
            except ErrorGhost:  # no se entiende, y no se ha guardado
                cuadra = False
            if cuadra:
                puestas.append(frases.de_linea(hecho))
            else:
                borrador.anotaciones.pop()
                self.poner(borrador, borrador.prosa)
        if puestas:
            self.decir(f"  Anotado lo que cuenta: {'; '.join(puestas)}.")
        return bool(puestas)

    def _quitar_lo_adelantado(self, borrador, abiertos):
        """Lo que sigue contando un secreto antes de tiempo, fuera. En la cuarta escena se decía «el dinero se repartió», y tocaba en la
        doce: mejor una réplica menos que un libro sin misterio. Solo unas pocas frases, y si con eso queda mejor."""
        citas = [uno.get("cita") for uno in abiertos if uno.get("tipo") == SE_ADELANTA]
        sobran = {n for cita in citas if cita for n in retoques.localizar(borrador.prosa, cita)}
        frases = [frase for _, frase in retoques.en_frases(borrador.prosa)]
        cuanto = sum(len(frases[n].split()) for n in sobran)
        if not sobran or cuanto > DE_LA_ESCENA * len(borrador.prosa.split()):
            return abiertos
        nueva = retoques.sustituir(borrador.prosa, dict.fromkeys(sobran, ""))
        quedan = None if self._estropea(borrador, nueva) else self._que_puede_arreglar(borrador.escena, repaso=True)
        if quedan is None or len(quedan) >= len(abiertos):
            self.poner(borrador, borrador.prosa)
            self._hallazgos(borrador.escena, repaso=True)
            return abiertos
        borrador.prosa = nueva
        self.decir(f"  Quitado lo que se adelantaba: {len(abiertos)} → {len(quedan)} hallazgos.")
        return quedan

    def _quitar_lo_inventado(self, borrador, abiertos, tambien_lo_falso=False):
        """Lo que no ha dicho el autor, fuera: solo la cola de la frase, si es ahí donde está, o la frase entera. Si con eso se
        fuera también un dato suyo, se queda, y lo decide él. `tambien_lo_falso`: lo que la IA ha explicado y no se cree, si
        reescribirlo no ha servido; un paso de un manual no, que sin él puede ser peor."""
        historia, quitadas = self._historia(), 0
        datos = [dato for dato, _ in historia.aportado]
        vale = {
            los_datos.NO_LO_HAS_DICHO: lambda corta: self.modelo.lo_ha_dicho(corta, datos),
        }
        if tambien_lo_falso and not lo_pedido.va_por_pasos(historia.genero):
            vale[PARECE_FALSO] = lambda corta: not self.modelo.que_falla(corta, historia.titulo, borrador.prosa)
        for hallazgo in abiertos:
            donde = retoques.localizar(borrador.prosa, hallazgo.get("cita"))
            if hallazgo.get("tipo") not in vale or len(donde) != 1:
                continue
            _, frase = retoques.en_frases(borrador.prosa)[donde[0]]
            cortas = (corta for corta in retoques.sin_la_cola(frase) if vale[hallazgo["tipo"]](corta))
            # Lo que el autor no ha dicho se va siempre; de lo demás, mejor un aviso que un «Esta atracción…» sin decir cuál
            falta = hallazgo["tipo"] == PARECE_FALSO and retoques.se_echaria_en_falta(borrador.prosa, donde[0])
            for queda in cortas if falta else (*cortas, ""):
                nueva = retoques.sustituir(borrador.prosa, {donde[0]: queda})
                if nueva.strip() and self._sin_perder_datos(borrador, nueva):
                    borrador.prosa, quitadas = nueva, quitadas + 1
                    break
        if not quitadas:
            return abiertos
        que = "lo que no has dicho o parece falso" if PARECE_FALSO in vale else "lo que no has dicho"
        self.decir(f"  Quitado {que} en {quitadas} frase{'s' if quitadas > 1 else ''}.")
        return self._que_puede_arreglar(borrador.escena) or []

    def _sin_perder_datos(self, borrador, nueva):
        """Pone la nueva, y si le falta un dato que la de antes tenía, vuelve a poner la de antes."""
        faltaban = len(self.arnes.libro(self.proyecto).no_lleva(borrador.escena))
        self.poner(borrador, nueva)
        if len(self.arnes.libro(self.proyecto).no_lleva(borrador.escena)) <= faltaban:
            return True
        self.poner(borrador, borrador.prosa)
        return False

    def _estropea(self, borrador, nueva):
        """Escribe el arreglo y dice si, al pulir, se ha llevado por delante algo que ya estaba bien."""
        chocaban = len(self.arnes.libro(self.proyecto).avisos_de(borrador.escena))
        respuesta, problemas = self.poner(borrador, nueva)
        return (
            any(problema.falta for problema in problemas)  # algo que su clase lleva siempre
            or len(respuesta.get("en_esta_escena", [])) > chocaban  # la cita de una prueba
            or _borra(borrador, nueva)
            or len(self._repite(borrador, nueva)) > len(self._repite(borrador))
            or self._calla(borrador, nueva)
        )

    def _calla(self, borrador, nueva):
        """Si el arreglo se lleva lo que la escena tenía que contar: el secreto que alguien descubre o confiesa en ella."""
        secretos = self._historia().secretos
        cuentan = [linea.split() for linea in borrador.anotaciones if linea.startswith((":: descubre", ":: revela"))]
        suyos = {pieza for piezas in cuentan for pieza in piezas if pieza in secretos}
        lo_cuenta = self.modelo.lo_cuenta
        return any(lo_cuenta(borrador.prosa, secretos[uno]) and not lo_cuenta(nueva, secretos[uno]) for uno in suyos)

    def _que_puede_arreglar(self, escena, repaso=False):
        """Los hallazgos, menos los que solo puede resolver el autor. None si la revisión no termina."""
        abiertos = self._hallazgos(escena, repaso)
        if not abiertos:
            return abiertos
        ya_se_sabe = self.arnes.libro(self.proyecto).ya_se_sabe(escena)
        lo_pide = encargo.bloque(self.arnes.libro(self.proyecto).proyecto.ghost, escena).get("que_pasa") or ""
        return [
            uno
            for uno in abiertos
            if self._sabe_arreglarlo(uno)
            and not ya_se_sabe & set(por_anotar(uno).split())
            and (uno.get("objeto") or "\n") not in lo_pide  # sin la maleta, la escena que la abre no sería esa
        ]

    def _sabe_arreglarlo(self, hallazgo):
        """Lo que hay que comprobar, solo el autor. Y en un ensayo, el ritmo: con las citas tal cual casi nunca lo mejora, y cada
        intento son veinte segundos. Los dos avisos se quedan en «Pulir»."""
        return hallazgo.get("tipo") not in ((COMPRUEBALO, "ritmo") if self.genero.argumenta else (COMPRUEBALO,))

    def _hallazgos(self, escena, repaso=False):
        """Lo que la revisión deja abierto, o None si la IA no la termina ni a la segunda. `repaso`: el texto es casi el que ya se
        había revisado."""
        for _ in range(2):
            respuesta = self.arnes.revisar(self.proyecto, escena, repaso=repaso)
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
        cuantas = informe["escenas_en_plan"]
        self.decir(
            f"«{informe['titulo']}»: {informe['escritas']} de {cuantas} escena{'s' if cuantas != 1 else ''}, "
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
