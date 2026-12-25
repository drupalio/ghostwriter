"""Escribe una cláusula: cada cosa que han acordado, en su frase, y cada cosa sin decidir, en la suya y con su hueco.

De un tirón, un modelo pequeño rellena: «el Cliente podrá suspender el pago», y nadie había acordado eso. Con una sola cosa
delante no le queda sitio para inventar, y se puede comprobar si la frase dice lo mismo. Si ninguna pasa, queda lo que dijo
el autor.
"""

from __future__ import annotations

import re
from functools import partial

from ghostwriter.catalogo.piezas import ESCRIBIR, FRASEAR
from ghostwriter.escritor import encargo, retoques
from ghostwriter.escritor.contrato.traduccion import LEE, POR_DECIDIR
from ghostwriter.lenguaje import instrucciones, sintaxis
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.textos import clausulas, firmas, los_datos, repartidos

INTENTOS = 3
APOYA = 0.4  # por debajo, el modelo cree que la frase no dice lo que se acordó
DE_MAS = 12  # palabras que puede ganar una frase al ponerla como en un contrato
QUIEN_HABLA = re.compile(r"\b(yo|m[íi]s?|me|conmigo|nos|nosotr[oa]s|nuestr[oa]s?)\b", re.I)
# Quién hace algo, por cómo está dicho. A esto no hace falta que conteste el modelo, y se equivocaba: «me paga» lo hace el otro
YO = re.compile(r"\byo\b|\b(?:me|nos|les?|se)\s+(?:l[oae]s?\s+)?(?!lo\b)(?:\w+o|\w*oy)\b(?!\s+que)", re.I)
ELLA = re.compile(r"(?<!\ba )(?<!\bde )(?<!\bcon )(?<!\bpor )(?<!\bpara )\b(?:él|ellas?|ellos)\b", re.I)
SIN_DECIR_QUIEN = (  # «si se echa atrás, pierde…»: quien cuenta algo suyo y no dice quién, habla del otro
    r"(?:^|,\s+|\bsi\s+)(?:no\s+)?(?:l[oae]s?\s+)?(?:se\s+echa\s+atrás|(?:pierde|renuncia|incumple|cancela|avisa|paga|devuelve|vende)\b)"
)
EL_OTRO = re.compile(rf"\b(?:me|nos)\s+(?:l[oae]s?\s+)?\w+\b|{ELLA.pattern}|{SIN_DECIR_QUIEN}", re.I)
SU_DOCUMENTO = re.compile(r",?\s+con\s|\[")  # empieza detrás de su nombre y de lo que es
OTRA_PERSONA = "otra persona, que habla de todos en tercera persona"
# El de quien habla se dice aparte: sin eso, «la pago yo» acababa siendo del que no era
ESCRIBE = """Escribes {clase}, en español claro. Te dan una sola cosa y la escribes como se escribe en un contrato:
- Llama a cada uno por su papel, siempre igual. Nunca «yo», «mi», «él» ni su nombre.
- En presente, y con lo que hace cada uno: paga, entrega, avisa.
- Con todas sus cifras, fechas, sitios y condiciones, tal como están.
{reglas}
Devuelve solo la frase, sin comillas, o dos si hace falta."""
# Con los papeles de este contrato: con otros, un modelo pequeño los acaba poniendo en la frase
LO_ACORDADO = """Ejemplos, de otro contrato en el que se llaman igual. Lo cuenta: {uno}.
«Le dejo mi bici azul por 200 euros.» → {Uno} deja {al_otro} su bicicleta azul por 200 euros.
«Las ruedas nuevas las pago yo.» → {Uno} paga las ruedas nuevas.
«La recoge el sábado en mi casa.» → {Otro} recoge la bicicleta el sábado en casa {del_uno}."""
SIN_DECIDIR = """Aquí te dan lo que aún no han decidido. Escribe la frase del contrato que lo dirá, con el hueco entre corchetes, igual que
te lo dan, en el sitio del dato que falta.

Ejemplos, de otro contrato.
Cláusula «La entrega», falta [en qué sitio se entrega] → La bicicleta se entrega en [en qué sitio se entrega].
Cláusula «La garantía», falta [cuánto dura la garantía] → La garantía de la bicicleta dura [cuánto dura la garantía]."""
DE_QUE_HABLA = (
    "de una persona: dice quién hace algo, o quién lo recibe",
    "solo de una cosa, un precio, un plazo o una norma: no dice de quién es cosa",
)
PREGUNTA = re.compile(
    r"(?:cómo|cuándo|cuánt[oa]s?|qué|quién|dónde)\b", re.I
)  # «Cómo se acaba el préstamo, las partes…»
DE_FUERA = re.compile(r"\[|«|cláusula", re.I)  # otro hueco, o hablar del contrato en vez de escribirlo
LEE_FRASES = """Lees frases sueltas de un acuerdo y contestas a una pregunta. «Pago», «me da», «lo recoge» y «le vendo» hablan de una
persona. «Se paga», «es de», «dura» y «hay», no. Responde solo con la letra."""
CAMBIA = """Esta es una cláusula de un contrato:
{texto}

Quien lo firma pide este cambio: {peticion}
Devuelve la cláusula entera con ese cambio y nada más. No añadas nada que no pida, y deja los huecos entre corchetes que no haya
rellenado."""


class Redactor:
    def __init__(self, modelo, parte, decir, semilla):
        self.modelo, self.decir, self.semilla = modelo, decir, semilla
        self.historia, self.escena = parte.historia, parte.historia.escenas[parte.escena]
        self.genero = self.historia.genero.en(self.escena)
        self.contado = [dato for dato, _ in self.historia.aportado]
        self.acordado = [dato for dato, hecho in self.historia.aportado if hecho.escena == parte.escena]
        que_pasa = encargo.bloque(parte.ghost, parte.escena).get("que_pasa") or ""
        faltan = que_pasa.removeprefix(POR_DECIDIR).split(";") if que_pasa.startswith(POR_DECIDIR) else []
        self.faltan = [falta.strip() for falta in faltan if falta.strip()]
        self.idea = _idea(parte.ghost) or " ".join(self.contado)
        self.papel = instrucciones.con_reglas(ESCRIBE, self.genero, ESCRIBIR, FRASEAR)
        self.firman = sintaxis.con_y(
            f"{firmas.con_articulo(papel)} ({firmante.quien})" for papel, firmante in self.historia.firmantes.items()
        )

    def escribir(self):
        quien = self._quien_lo_cuenta()
        frases = [self._lo_acordado(dato, quien) for dato in self.acordado]
        frases += [self._sin_decidir(falta) for falta in self.faltan]
        return " ".join(frases)

    def cambiar(self, texto, peticion):
        """La cláusula, con lo que pide el autor. Lo que traiga de nuevo lo señala después el arnés."""
        pide = CAMBIA.format(texto=texto.strip(), peticion=peticion.strip())
        return self._con_su_papel(self._una(f"Firman: {self.firman}.\n\n{pide}", self.semilla + 1, 900)) or texto

    def _quien_lo_cuenta(self):
        """El papel de quien habla en primera persona, o None si lo cuenta otro."""
        papeles = list(self.historia.firmantes)
        if not papeles or not self.acordado:
            return None
        cual = self.modelo.cual(
            "¿Quién lo cuenta?",
            f"QUIÉNES FIRMAN: {self.firman}.\n\nLO QUE HA CONTADO:\n{self.idea}",
            [f"{firmas.con_articulo(papel)}, en primera persona" for papel in papeles] + [OTRA_PERSONA],
            LEE,
        )
        return papeles[cual] if cual < len(papeles) else None

    def _habla_de_alguien(self, dato):
        """«La fianza es de 300 euros» no dice quién la paga: se queda así. Si se le pide al modelo, dice que cualquiera."""
        if self._sin_nombres(dato) != dato or YO.search(dato) or EL_OTRO.search(dato):
            return True
        return self.modelo.cual("¿De qué habla la frase?", f"FRASE:\n{dato}", DE_QUE_HABLA, LEE_FRASES) == 0

    def _lo_acordado(self, dato, quien):
        if not self._habla_de_alguien(dato):
            return retoques.con_punto(dato)
        lo_cuenta = firmas.con_articulo(quien) if quien else "otra persona"
        lo_hace = self._quien_lo_hace(dato, quien)
        quien_es = f" (lo hace {firmas.con_articulo(lo_hace)})" if lo_hace else ""
        pedido = (
            f"{self._ejemplos(quien)}\n\nAhora. Firman: {self.firman}. Lo cuenta: {lo_cuenta}.\n"
            f"Todo lo que contó, solo para que lo entiendas: {self.idea}\n\nEscribe solo esto:\n«{dato}»{quien_es} →"
        )
        pruebas, falla = [f"Firman {self.firman}. Lo cuenta {lo_cuenta}.", *self.contado], ""
        for intento in range(INTENTOS):
            escrita = self._una(pedido + falla, self.semilla + intento + 1)
            frase = self._con_su_papel(escrita)
            motivo = self._por_que_no(frase, dato, lo_hace)
            if not motivo and self.modelo.lo_apoya(escrita, pruebas) >= APOYA:
                return frase
            falla = (
                f"\n\nHas escrito «{escrita}», y no vale: {motivo or 'no dice lo mismo'}. Escríbela otra vez, entera →"
            )
        self.decir(f"No he sabido poner como en un contrato «{dato}»: se queda como lo has dicho.")
        return retoques.con_punto(self._sin_pronombre(dato, lo_hace))

    def _sin_pronombre(self, dato, papel):
        """«El seguro lo cambia ella» → «El seguro lo cambia la Compradora», si se sabe quién es."""
        return ELLA.sub(firmas.con_articulo(papel), dato) if papel else dato

    def _quien_lo_hace(self, dato, quien):
        """El papel de quien hace lo que se dice, si se sabe por la gramática y firman dos."""
        otros = [papel for papel in self.historia.firmantes if papel != quien]
        if quien and YO.search(dato):
            return quien
        return otros[0] if quien and len(otros) == 1 and EL_OTRO.search(dato) else None

    def _lo_hace(self, frase, papel):
        """Que la frase no empiece por otro: «El Vendedor paga» cuando paga la Compradora."""
        otros = [firmas.con_articulo(otro) for otro in self.historia.firmantes if otro != papel]
        return not papel or not llano(frase).startswith(tuple(f"{llano(otro)} " for otro in otros))

    def _ejemplos(self, quien):
        uno, otro, *_ = [quien, *(papel for papel in self.historia.firmantes if papel != quien), "Otro", "Otro"]
        uno = uno or otro
        el_uno, el_otro = firmas.con_articulo(uno), firmas.con_articulo(otro)
        return LO_ACORDADO.format(
            uno=el_uno,
            Uno=el_uno[0].upper() + el_uno[1:],
            Otro=el_otro[0].upper() + el_otro[1:],
            al_otro=f"a {el_otro}".replace("a el ", "al "),
            del_uno=firmas.de_quien(uno),
        )

    def _sin_decidir(self, falta):
        hueco = f"[{falta}]"
        pedido = f"{SIN_DECIDIR}\n\nAhora. Firman: {self.firman}.\nCláusula «{self.escena.titulo}», falta {hueco} →"
        for intento in range(INTENTOS):
            frase = self._con_su_papel(self._una(pedido, self.semilla + intento + 1))
            fuera = frase.replace(hueco, "")
            vale = frase.count(hueco) == 1 and 2 < len(fuera.split()) <= 2 * DE_MAS and not DE_FUERA.search(fuera)
            if (
                vale
                and not PREGUNTA.match(frase)
                and self._no_carga_a_nadie(fuera)
                and not self._nuevo(fuera, self.idea)
            ):
                return frase
        return f"{falta[0].upper()}{falta[1:]}: {hueco}."  # al rellenarlo se sigue leyendo bien

    def _no_carga_a_nadie(self, frase):
        """Si no se ha decidido, tampoco se sabe a quién le toca: o los nombra a todos, o a ninguno."""
        nombra = [firmas.con_articulo(papel) in frase.lower() or papel in frase for papel in self.historia.firmantes]
        return all(nombra) or not any(nombra)

    def _una(self, pedido, semilla, tope=250):
        mensajes = [{"role": "system", "content": self.papel}, {"role": "user", "content": pedido}]
        dicho = self.modelo.texto(mensajes, tope, 0.2 if semilla == 1 else 0.5, semilla)
        return retoques.con_punto(" ".join(dicho.split()).strip(' «»"→'))

    def _con_su_papel(self, frase):
        """«al Comprador» → «a la Compradora», si se llama así; «de Marta Solís» → «del Cliente»; «de El Arrendatario» → «del
        Arrendatario»."""
        for papel, firmante in self.historia.firmantes.items():
            como = partial(_en_su_sitio, papel)
            nombre = los_datos.NOMBRE.match(firmante.quien)
            if nombre and " " in nombre[0]:
                frase = re.sub(rf"\b(?:(a|de) )?{re.escape(nombre[0])}\b", como, frase)
            for suya in _lo_que_es(firmante):  # «La panadería pone…»
                frase = re.sub(rf"^(?:El|La) {suya}\b(?: [A-ZÁÉÍÓÚÑ]\w+)*()", como, frase)
            for otro in _del_otro_genero(papel) - {llano(uno) for uno in self.historia.firmantes}:
                frase = re.sub(rf"\b(?:(a|de) la|(a|de)l|(?:el|la)) {otro}\b", como, frase, flags=re.I)
            articulo = firmas.con_articulo(papel).split()[0]
            frase = re.sub(rf"(?<=\w )(?:el|la) {re.escape(papel)}\b", f"{articulo} {papel}", frase, flags=re.I)
        return re.sub(r"\b([Dd]e|[Aa]) el (?=[A-ZÁÉÍÓÚÑ])", r"\1l ", frase)

    # Lo que se comprueba sin preguntar a nadie

    def _por_que_no(self, frase, dato, lo_hace=None):
        """Por qué no vale, dicho para el modelo, o "": que no traiga nada nuevo, que no le falte nada y que llame a cada uno
        por su papel."""
        if not frase or QUIEN_HABLA.search(frase):
            return "tiene que llamar a cada uno por su papel"
        if len(frase.split()) > len(dato.split()) + DE_MAS or self._nuevo(frase, "\n".join(self.contado)):
            return "trae cosas que nadie ha dicho"
        suyo = self._sin_nombres(dato)
        if falta := repartidos.sin_contar(suyo, frase):
            return f"falta decir «{falta[0]}»"
        if not los_datos.sale_en(suyo, frase):
            return "falta algún dato"
        return "" if self._lo_hace(frase, lo_hace) else f"quien lo hace es {firmas.con_articulo(lo_hace)}"

    def _nuevo(self, frase, dicho):
        """Si trae una cifra, una fecha o un nombre que no estaba, o llama a alguien de otra manera."""
        papeles = " ".join(f"Es {firmas.con_articulo(papel)}." for papel in self.historia.firmantes)
        return not los_datos.sale_en(frase, f"{dicho}\n{papeles}") or any(
            clausulas.los_que_firman(self.historia, frase)
        )

    def _sin_nombres(self, dato):
        """Lo acordado, sin nada de lo que dice quiénes son los que firman (su nombre, su panadería): en la frase va su papel."""
        dicen = " ".join(firmante.quien for firmante in self.historia.firmantes.values())
        suyas = {llano(palabra) for palabra in re.findall(r"\w{3,}", dicen)} - {"con", "del", "los", "las", "documento"}
        return re.sub(r"\w{3,}", lambda m: "" if llano(m[0]) in suyas else m[0], dato)


def _lo_que_es(firmante):
    """«Marta Solís, de la panadería Trigo Limpio, con DNI…» → [«panadería»]."""
    return re.findall(r"\b[a-záéíóúñ]{5,}\b", SU_DOCUMENTO.split(firmante.quien)[0])


def _del_otro_genero(papel):
    """«Compradora» → {«comprador»}; «Cliente» → {«clienta»}."""
    es = llano(papel)
    if es.endswith("a"):
        return {es[:-1], f"{es[:-1]}o", f"{es[:-1]}e"}
    return {f"{es}a"} if es.endswith("r") else {f"{es[:-1]}a"} if es[-1] in "oe" else set()


def _en_su_sitio(papel, m):
    """El papel donde estaba otra manera de llamarle, con su artículo y la preposición que llevaba."""
    preposicion = next(filter(None, m.groups()), "")
    dicho = re.sub(r"^(a|de) el ", r"\1l ", f"{preposicion} {firmas.con_articulo(papel)}".strip(), flags=re.I)
    return dicho[0].upper() + dicho[1:] if m.start() == 0 else dicho


def _idea(ghost):
    return next((linea.removeprefix("# idea: ") for linea in ghost.splitlines() if linea.startswith("# idea: ")), "")
