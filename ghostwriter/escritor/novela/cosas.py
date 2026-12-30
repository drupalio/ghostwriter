"""Quién lleva cada objeto, escena a escena.

Al modelo no se le pregunta qué se hace con ellos, que cogía la maleta en las veinte escenas y no decía que el cuaderno se lo
habían quitado. Dice con quién acaba cada uno de los que salen, y el programa saca lo que ha tenido que pasar.
"""

from __future__ import annotations

import re

from ghostwriter.escritor.novela.nombres import fichas_de, plano
from ghostwriter.ia.esquemas import uno_de
from ghostwriter.manuscrito import prosa

IGUAL, AQUI, ROTO = "donde estaba", "aquí", "destruido"
SE_ROMPE = r"\b(?:quem|romp|destr|rasg|hund|arroj|despedaz|ceniz|llamas|hoguer|fogat|trizas|anicos)"
SE_DA = re.compile(r"\b(?:entreg|da a|desliz|arrebat|quita|recib|devuel|rob|tiende|cede|regal|pasa a|se (?:la|lo) da)")
SE_COGE = re.compile(  # en presente, como se cuentan los planes: «guard» era también el guardia, y «sac», el saco
    r"\b(?:(?:re)?coge|toma|guarda|saca|lleva|agarra|extrae|esconde|mete|arranca|sostiene|sujeta|carga|levanta|despega|encuentra|se queda)n?\b"
)
COGIDA = 4  # a cuántas palabras del verbo: «encuentra el papel, pero el rollo tampoco está» no es coger el rollo
DELANTE = re.compile(  # «la vieja llave», «tres fajos»
    r"^(?:(?:el|la|los|las|un|una|su|sus|dos|tres|cuatro|cinco|vari[oa]s|otr[oa]s?|viej[oa]s?|antigu[oa]s?|pequeñ[oa]s?|nuev[oa]s?|gran|"
    r"grande|primer|primera|segund[oa]|últim[oa]s?) )+"
)
SE_SIGUEN, DE_VERDAD = 4, 4  # cuántas más se siguen, y las letras que tiene que tener su nombre
NO_SE_SIGUEN = set(
    "sobre dinero billete billetes fajo fajos moneda monedas vaso taza plato copa café mano manos".split()
)
CAMBIA = """Lees lo que pasa en una escena de un libro y apuntas las cosas que pasan de unas manos a otras. Devuelve JSON.
- «cosas»: cada una que alguien le da, le quita o le deja a otro. «que»: una palabra, tal como sale. «de»: quién la tenía. «a»: quién la
  tiene al acabar. Si no hay ninguna, la lista vacía."""
CANSA = 2  # escenas seguidas con el mismo objeto
AL_ACABAR = f"""- «al_acabar»: quién lleva encima cada una de esas cosas cuando acaba la escena; «{AQUI}», si se queda en ese sitio; «{IGUAL}», si solo se
  habla de ella. Si en lo que pasa después la lleva alguien, al acabar ya la tiene. «{ROTO}», solo si se quema o se rompe a la vista."""


class Cosas:
    def __init__(self, plan):
        self.sitio, self.vistas = {}, set()  # objeto -> («persona» o «lugar», cuál)
        self.desde, self.rotas = {}, set()  # objeto -> la escena en que llegó a donde está; las que ya no existen
        self.nuevas = []  # las que no estaban en el plan y han cambiado de manos
        self.dentro = {ficha["clave"]: ficha["dentro"] for ficha in fichas_de(plan, "objetos") if ficha.get("dentro")}
        for ficha in fichas_de(plan, "objetos"):
            tiene = ficha.get("lo_tiene")
            self.sitio[ficha["clave"]] = ("persona", tiene) if tiene else ("lugar", ficha.get("esta_en") or "")

    def forma(self, escena):
        """Con quién puede acabar cada cosa que sale en la escena. De las demás no hay nada que preguntar."""
        rota = [ROTO] if re.search(SE_ROMPE, plano(escena["que_pasa"])) else []
        salen = [objeto for objeto in self.sitio if _sale(objeto, escena) and self._a_mano(objeto, escena)]
        return {objeto: uno_de([IGUAL, AQUI, *self._quienes(objeto, escena), *rota]) for objeto in salen}

    def _quienes(self, objeto, escena):
        """Los que pueden acabar con ella. Si nadie la da ni la coge, solo quien la usa: Amparo ponía el papel en la mesa, y se lo quedaba uno
        que miraba desde la pared."""
        frases = prosa.frases(escena["que_pasa"])
        suyas = [n for n, frase in enumerate(frases) if _sale(objeto, {"que_pasa": frase})]
        cerca = plano(" ".join(frases[k] for k in sorted({*suyas, *(n + 1 for n in suyas)}) if k < len(frases)))
        if SE_DA.search(cerca) or SE_COGE.search(cerca):
            return escena["presentes"]
        la_usan = " ".join(frases[n] for n in suyas)
        return [quien for quien in escena["presentes"] if re.search(rf"\b{re.escape(quien)}\b", la_usan)]

    def la_coge_sin_estar(self, objeto, escena):
        """Si alguien coge aquí lo que tiene otro que no está. No hace falta preguntarlo: al modelo le parecía bien que Nicanor se guardara la
        copia, y dos escenas después la sacaba Amparo."""
        if objeto not in self.sitio or self._a_mano(objeto, escena):
            return False
        dicho = plano(escena["que_pasa"])
        detras = (dicho[verbo.end() :].split()[:COGIDA] for verbo in SE_COGE.finditer(dicho))
        return any(_sale(objeto, {"que_pasa": " ".join(palabras)}) for palabras in detras)

    def _la_ensena_su_dueno(self, objeto, escena):
        """«Amparo coloca sobre la mesa el cuaderno»: si lo lleva ella, no hay nada que preguntar."""
        primera = next((una for una in prosa.frases(escena["que_pasa"]) if _sale(objeto, {"que_pasa": una})), "")
        return primera.startswith(f"{self.sitio[objeto][1]} ")

    def sospechosas(self, escena):
        """[(objeto, dónde está, qué decirle al modelo)] de lo que se nombra y no se puede usar así como así. A veces solo se habla de
        ello, y eso hay que preguntarlo."""
        for objeto in filter(lambda uno: _sale(uno, escena), sorted(self.rotas)):
            yield objeto, f"«{objeto}» ya no existe: se destruyó.", f"«{objeto}» ya no existe: ni sale ni se usa."
        for objeto, (clase, donde) in self.sitio.items():
            if not donde or not _sale(objeto, escena):
                continue
            if not self._a_mano(objeto, escena):
                yield (
                    objeto,
                    self._donde(objeto),
                    f"{self._donde(objeto)} Aquí no está: que hablen de ello, o que no salga.",
                )
            elif clase == "persona" and len(escena["presentes"]) > 1 and not self._la_ensena_su_dueno(objeto, escena):
                pero = f"{self._donde(objeto)} Que lo enseñe él, o que se vea cómo se lo quitan."
                yield objeto, self._donde(objeto), pero

    def quien_la_trajo(self, objeto, escena, escenas):
        """(en qué escena, quién): la última vez que alguien de esta estuvo donde está la cosa. None si nadie ha podido traerla."""
        if objeto not in self.sitio or self._a_mano(objeto, escena):
            return None
        clase, donde = self.sitio[objeto]
        for n in range(len(escenas) - 1, self.desde.get(objeto, 0) - 1, -1):
            estaba = donde == escenas[n]["lugar"] if clase == "lugar" else donde in escenas[n]["presentes"]
            quienes = [quien for quien in escena["presentes"] if quien in escenas[n]["presentes"]]
            if estaba and quienes:
                return n, quienes[0]
        return None

    def traer(self, objeto, escena, escenas):
        """Se la llevó entonces, y se apunta en aquella escena: la libreta estaba en la caseta, y Julia la sacaba del maletín."""
        n, quien = self.quien_la_trajo(objeto, escena, escenas)
        clase, donde = self.sitio[objeto]
        for uno in [objeto, *(uno for uno, otro in self.dentro.items() if otro == objeto)]:
            lo_da = {"accion": "da", "quien": donde, "objeto": uno, "a": quien}
            lo_coge = {"accion": "coge", "quien": quien, "objeto": uno}
            escenas[n]["objetos"].append(lo_da if clase == "persona" else lo_coge)
            self.sitio[uno], self.desde[uno] = ("persona", quien), n
            self.vistas.add(uno)

    def mover(self, escena, n=0):
        """Las acciones que explican dónde acaba cada cosa en la escena número `n`. Lo que no puede ser se queda como estaba."""
        acciones, cambios = [], dict(self._cambios(escena))
        for objeto, acaba in cambios.items():
            if self._a_mano(objeto, escena) and (accion := self._accion(objeto, acaba, escena)):
                acciones.append(accion)
                self.desde[objeto] = n
            if acaba != cambios.get(self.dentro.get(objeto)):
                self.dentro.pop(objeto, None)  # el billete ha salido de la maleta
        movidos = {accion["objeto"] for accion in acciones}
        for objeto in self.sitio.keys() - self.vistas - movidos:
            if _sale(objeto, escena) and self._a_mano(objeto, escena):
                acciones.append({"accion": "muestra", "objeto": objeto})
        self.vistas |= {accion["objeto"] for accion in acciones}
        for objeto in self.sitio:  # se ha visto aquí: lo que haya pasado con ella, ha sido después
            if _sale(objeto, escena) and self._a_mano(objeto, escena):
                self.desde[objeto] = n
        return acciones

    def dudan(self, escena):
        """Si en la escena alguien da o quita algo que no se está siguiendo: se le pregunta al modelo qué es."""
        return len(self.nuevas) < SE_SIGUEN and len(escena["presentes"]) > 1 and SE_DA.search(plano(escena["que_pasa"]))

    def apuntar(self, dichas, escena, n):
        """Nicanor se llevaba la libreta del telegrafista, y seis escenas después la abría el telegrafista. `dichas`: [{«que», «de»,
        «a»}]. Desde aquí se sigue como las del plan. Devuelve lo que ha pasado con ellas en esta."""
        acciones = []
        for dicha in dichas:
            cosa = DELANTE.sub("", str(dicha.get("que") or "").strip().lower()).partition(" ")[0]
            de, a = dicha.get("de"), dicha.get("a")
            vale = len(cosa) >= DE_VERDAD and cosa.isalpha() and cosa not in (*NO_SE_SIGUEN, *self.sitio, *self.rotas)
            if not vale or de == a or not {de, a} <= {*escena["presentes"]} or not _sale(cosa, escena):
                continue
            if len(self.nuevas) == SE_SIGUEN:
                break
            self.nuevas.append({"clave": cosa, "que_es": "", "lo_tiene": de, "esta_en": ""})
            self.sitio[cosa], self.desde[cosa] = ("persona", a), n
            self.vistas.add(cosa)
            acciones.append({"accion": "da", "quien": de, "objeto": cosa, "a": a})
        return acciones

    def contar(self, escenas):
        ultimas = escenas[-CANSA:]
        cansan = [uno for uno in self.sitio if len(ultimas) == CANSA and all(_sale(uno, escena) for escena in ultimas)]
        return self.donde() + [
            f"En esta escena no sale «{uno}», que ya ha salido en las dos últimas." for uno in cansan
        ]

    def no_cuadran(self, paso):
        """Lo que su paso da por hecho y ya no es así: Mateo dejaba en el banco la libreta que llevaba Julia."""
        como_escena = {"lugar": paso["donde"], "presentes": [paso["quien"]], "que_pasa": paso["que"]}
        salen = [uno for uno in self.sitio if _sale(uno, como_escena) and not self._a_mano(uno, como_escena)]
        dichos = " ".join(self._donde(uno) for uno in salen)
        return [f"Pero ahora {dichos} Cuéntalo de forma que cuadre con eso."] if salen else []

    def donde(self):
        rotas = [f"«{objeto}» ya no existe: se destruyó." for objeto in sorted(self.rotas)]
        dentro = [f"«{objeto}» va dentro de «{otro}»." for objeto, otro in self.dentro.items()]
        return [self._donde(objeto) for objeto, (_, donde) in self.sitio.items() if donde] + dentro + rotas

    def _cambios(self, escena):
        """[(objeto, con quién o dónde acaba)], solo de los que acaban de otra manera. Lo que va dentro de otro va con él."""
        suyos = dict(self._cambian(escena))
        return [*suyos.items()] + [
            (objeto, suyos[otro]) for objeto, otro in self.dentro.items() if otro in suyos and objeto not in suyos
        ]

    def _cambian(self, escena):
        for objeto, acaba in (escena.get("al_acabar") or {}).items():
            clase, donde = self.sitio.get(objeto, ("", ""))
            ahora = AQUI if clase == "lugar" and donde == escena["lugar"] else donde
            if clase and acaba not in (IGUAL, ahora):
                yield objeto, acaba

    def _accion(self, objeto, acaba, escena):
        clase, donde = self.sitio[objeto]
        if acaba == ROTO:
            if not re.search(SE_ROMPE, plano(escena["que_pasa"])):
                return None
            del self.sitio[objeto]
            self.rotas.add(objeto)
            return {"accion": "destruye", "objeto": objeto}
        if acaba == AQUI:
            self.sitio[objeto] = ("lugar", escena["lugar"])
            return {"accion": "deja", "quien": donde, "objeto": objeto} if clase == "persona" else None
        if acaba not in escena["presentes"]:
            return None
        self.sitio[objeto] = ("persona", acaba)
        if clase == "persona":
            return {"accion": "da", "quien": donde, "objeto": objeto, "a": acaba}
        return {"accion": "coge", "quien": acaba, "objeto": objeto}

    def _a_mano(self, objeto, escena):
        clase, donde = self.sitio[objeto]
        return donde in escena["presentes"] if clase == "persona" else donde in ("", escena["lugar"])

    def _donde(self, objeto):
        clase, donde = self.sitio[objeto]
        return f"«{objeto}» {'lo lleva' if clase == 'persona' else 'está en'} {donde}."


def _sale(objeto, escena):
    """«acta» no sale en «exacta»."""
    return bool(re.search(rf"\b{re.escape(plano(objeto.replace('_', ' ')))}(?:e?s)?\b", plano(escena["que_pasa"])))
