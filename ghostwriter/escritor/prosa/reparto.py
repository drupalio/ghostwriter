"""El plan de un texto en el que cada parte cuenta unos datos y no otros: una biografía, un contrato, un vídeo.

El modelo no copia los datos, que es cuando los cambia: dice el número de los que van en cada parte, y el texto lo pone el
programa. Así no se cuenta nada dos veces, y lo que se queda fuera se ve.
"""

from __future__ import annotations

import json

from ghostwriter.ia import clasificar
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.manuscrito import prosa
from ghostwriter.textos import los_datos

# Con tope: si no, a veces el modelo se queda repitiendo el mismo número hasta que se le acaba el sitio
NUMEROS = lista({"type": "integer", "minimum": 1, "maximum": 99}, 15)
CUANTAS = 30  # partes, como mucho
MARGEN = 2  # partes de más o de menos: que cada una tenga qué contar importa más que la cuenta justa


def planea(cabeza, detalle, ejemplo):
    """Lo que se le explica antes de pedirle el plan. `cabeza` y `detalle`: lo que lleva el de ese género, al principio y en
    cada parte."""
    return f"""Eres un redactor que planea {{clase}} antes de escribir. El autor te ha contado unas cosas, y van numeradas. Tú las
repartes. Devuelve el plan en JSON:
{cabeza}
- «partes»: en el orden en que se leen. En «datos», los números de lo que se cuenta en ella; «titulo» dice de qué trata.
{detalle}
- Cada número va en una sola parte y no puede faltar ninguno.
- «fuera»: los números de lo que no es para contarlo, como para quién es el texto o cómo lo quiere. Casi siempre, ninguno o uno.
{{reglas}}

Ejemplo de la forma, de otro texto:
{json.dumps(ejemplo, ensure_ascii=False)}"""


def esquema(de_cada_parte=None, **cabeza):
    parte = obj(datos=NUMEROS, titulo=TXT, **(de_cada_parte or {}))
    return obj(**cabeza, titulo=TXT, partes=lista(parte, CUANTAS), fuera=NUMEROS)


def limpio(texto, tope=800):
    return sintaxis.limpio(str(texto or ""))[:tope]


def lo_contado(idea):
    """Todo lo que ha dicho el autor, en frases. De lo que pide al ver el plan, lo que trae algún dato. Donde la IA explica
    cosas, sin la primera: dice de qué va el texto, y eso vale para todas las partes."""
    dichas = [limpio(frase) for frase in prosa.frases(idea.texto)][explica(idea) :]
    dichas += [limpio(frase) for pide in idea.peticiones for frase in prosa.frases(pide) if los_datos.tiene_algo(frase)]
    suyo = lectura.leer(idea.ghost)
    suyos = [dato for dato, _ in suyo.aportado if not dato.startswith(los_datos.NO_SE_CUENTAN)]
    return list(dict.fromkeys(suyos + [dicha for dicha in dichas if dicha]))


def explica(idea):
    """Si la IA pone de lo suyo, como en un artículo o un manual."""
    return not los_datos.sale_todo_del_autor(lectura.leer(idea.ghost).genero)


def lo_que_pide(idea):
    """La primera frase del encargo."""
    return limpio(prosa.frases(idea.texto)[0]).rstrip(".")


def encargar(idea):
    """Lo que quiere el autor, contado al que planea."""
    una, varias = lectura.leer(idea.ghost).genero.parte
    cuantas = f"una sola parte: {una}" if idea.escenas == 1 else f"unas {idea.escenas} partes: sus {varias}"
    contado = lo_contado(idea)
    return "\n".join(
        [
            *([f"El título: «{idea.titulo}»."] if idea.titulo else []),
            *([f"Lo que quiere el autor: {lo_que_pide(idea)}."] if explica(idea) else []),
            *(["Lo que cuenta el autor:"] if contado else ["No ha contado nada más: en «datos», nada."]),
            *(f"{n}. {dicho}" for n, dicho in enumerate(contado, 1)),
            *(["", "El autor pide, además:", *(f"- {una}" for una in idea.peticiones)] if idea.peticiones else []),
            "",
            f"Tendrá {cuantas}. Escribe el plan.",
        ]
    )


def asentar(plan, idea, desde=None):
    """El plan, con el texto de cada número en «dicen»: es lo que lee y corrige el autor. Si ya lo había corregido, así se
    queda."""
    if not isinstance(plan, dict):
        return plan
    dichos = dict(enumerate(lo_contado(idea), 1))
    for parte in (desde or {}).get("partes") or []:
        dichos.update(zip(parte.get("datos") or [], parte.get("dicen") or []))
    if not desde and dichos and _es_el_encargo(dichos[1], idea):
        plan["fuera"] = [1]
        for parte in plan.get("partes") or []:
            parte["datos"] = [n for n in parte.get("datos") or [] if n != 1]
    ya = set()
    for parte in plan.get("partes") or []:
        parte["datos"] = [n for n in dict.fromkeys(parte.get("datos") or []) if n in dichos and n not in ya]
        parte["dicen"] = [dichos[n] for n in parte["datos"]]
        ya.update(parte["datos"])
    plan["fuera"] = [n for n in dict.fromkeys(plan.get("fuera") or []) if n in dichos and n not in ya]
    plan["no_se_cuenta"] = [dichos[n] for n in plan["fuera"]]
    plan["sueltos"] = [n for n in dichos if n not in ya and n not in plan["fuera"]]
    if not desde and explica(idea):
        _con_su_vecino(plan, dichos)
    plan["sin_sitio"] = [dichos[n] for n in plan["sueltos"]]
    return plan


def _con_su_vecino(plan, dichos):
    """Lo que el modelo no ha puesto en ningún sitio va con lo que el autor dijo justo antes. Él lo ve en el plan."""
    for suelto in plan["sueltos"] if plan.get("partes") else []:
        va = next((parte for parte in plan["partes"] if suelto - 1 in parte["datos"]), plan["partes"][0])
        va["datos"].append(suelto)
        va["dicen"].append(dichos[suelto])
    if plan.get("partes"):
        plan["sueltos"] = []


def _es_el_encargo(frase, idea):
    """«Una semblanza para la web de un congreso» dice qué se quiere, no algo que contar. Si trae un dato, no es solo eso. Y «el
    contrato dura dos años», en un contrato, sí es algo que contar."""
    genero = lectura.leer(idea.ghost).genero
    if explica(idea):
        return False
    clave, _ = clasificar.por_su_nombre(frase)
    return clave in genero.linaje and not genero.se_firma and not los_datos.tiene_algo(frase)


class Traduccion:
    """El plan en lenguaje .ghost: cada dato, dentro de la parte que lo cuenta."""

    def __init__(self, plan, idea, modelo, pedidas=None):
        """`pedidas`: cuántas partes se pidieron, si se pidió un número."""
        self.plan, self.idea = plan if isinstance(plan, dict) else {}, idea
        self.suyo, self.errores = lectura.leer(idea.ghost), []
        self.dudas = []  # lo que estaría mejor de otra manera, pero no estropea el plan: lo decide el autor
        self.dicho = "\n".join([self.suyo.titulo or "", idea.texto, *idea.peticiones, *self._todos_sus_datos()])
        # la que no cuenta nada no se escribe: si no, habría que inventárselo
        partes = [parte for parte in self.plan.get("partes") or [] if self._dicen(parte) or self.de_la_parte(parte)]
        self._exigir_partes(partes, pedidas)
        titulo = limpio(self.plan.get("titulo"), 120) or self.suyo.titulo
        lineas = [
            f"# Plan del escritor local ({modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
            f"# idea: {limpio(idea.texto, 1000)}",
            f'historia "{titulo}"',
            *self.cabeza(),
        ]
        titulos = set()
        for n, parte in enumerate(partes, 1):
            suya = titulo if len(partes) == 1 else limpio(parte.get("titulo"), 120) or f"Parte {n}"
            if sintaxis.llano(suya) in titulos:
                self.errores.append(f"Hay dos partes que se titulan «{suya}»: cada una tiene que tratar de otra cosa.")
            titulos.add(sintaxis.llano(suya))
            datos = [f'  dato "{dato}"' for dato in self._dicen(parte)]
            lineas += ["", f'escena {n} "{suya}"', *self.de_la_parte(parte), *datos]
        self.ghost = "\n".join(lineas) + "\n"
        self.comprobar(partes)

    def cabeza(self):
        """[línea]: lo que va delante de las partes. Lo pone cada género."""
        return []

    def de_la_parte(self, _parte):
        """[línea]: lo que lleva cada una, además de sus datos."""
        return []

    def comprobar(self, partes):
        """Lo que tiene que cumplir el plan de ese género: lo que falle, a `self.errores`."""

    def lo_ha_dicho(self, texto):
        """Si lo que se puede comprobar de un texto (un nombre, un año, un número) sale en lo que ha contado el autor."""
        return los_datos.sale_en(texto, self.dicho)

    @staticmethod
    def _dicen(parte):
        return [dato for dato in map(limpio, parte.get("dicen") or []) if dato]

    def _todos_sus_datos(self):
        return [dato for parte in self.plan.get("partes") or [] for dato in parte.get("dicen") or []]

    def _exigir_partes(self, partes, pedidas):
        if not partes:
            self.errores.append("El plan no tiene partes con algo que contar.")
        una, varias = self.suyo.genero.parte
        if pedidas and len(partes) > pedidas + (MARGEN if pedidas > 1 else 0):
            self.errores.append(f"El plan tiene {len(partes)} {varias} y tienen que ser unas {pedidas}.")
        elif pedidas and 0 < len(partes) < pedidas - MARGEN:  # quizá es que el autor no ha contado más
            cuantas = f"{len(partes)} {una if len(partes) == 1 else varias}"
            self.dudas.append(
                f"El plan tiene {cuantas} y se pedían unas {pedidas}: separa lo que trate de cosas distintas."
            )
        for falta in self.plan.get("sin_sitio") or []:
            self.errores.append(f"No está en ninguna parte: «{falta}». Ponlo en la suya, o en «fuera».")
