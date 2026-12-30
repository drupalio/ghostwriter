"""Cómo planea la IA un artículo o un manual: tus datos se reparten entre las partes y, además, cada parte dice qué explica.

Con todos los datos delante en cada parte, un artículo de tres decía lo mismo tres veces. Pero aquí no basta con repartirlos,
como en una biografía: «por qué hay mareas» no trae ninguno, y lo que se cuenta lo pone la IA.
"""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor import encargo, retoques
from ghostwriter.escritor.prosa import REDACTOR, reparto
from ghostwriter.ia.esquemas import TXT
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.aportado import DE_QUE_VA
from ghostwriter.manuscrito import prosa as leida
from ghostwriter.textos import lo_pedido, los_datos

POCO = 6  # palabras: menos, y no dice qué cuenta
CABEZA = "- «titulo»: el del texto entero."
DETALLE = """- «que_cuenta»: una o dos frases con lo que dirá esa parte, en concreto. No «se explica el problema», sino qué problema es.
- Las partes salen de lo que hay que explicar para que se cumpla lo que quiere el autor, no de sus datos: pon cada dato
  donde sirva. Puede haber partes sin ninguno, y un dato suelto no necesita una para él solo.
- Cada parte trata de una cosa distinta. Lo que se dice en una no se vuelve a decir en otra."""
EJEMPLO = {
    "titulo": "Volver a coser",
    "partes": [
        {
            "datos": [2, 4],
            "titulo": "La máquina de la tía Sole",
            "que_cuenta": "Cómo acabó en casa una máquina de coser de pedal y por qué estuvo diez años tapada con una sábana.",
        },
        {
            "datos": [3],
            "titulo": "Qué se aprende con un bajo",
            "que_cuenta": "Por qué coger el bajo de un pantalón es lo primero: es recto, no se ve y se puede repetir.",
        },
    ],
    "fuera": [1],
}


class Traduccion(reparto.Traduccion):
    def cabeza(self):
        """Lo que ha pedido vale para todas las partes, y sus nombres son suyos."""
        de_que_va = f'dato "{DE_QUE_VA}{reparto.lo_que_pide(self.idea)}"'
        return [*([f'tesis "{self.suyo.tesis}"'] if self.suyo.tesis else []), de_que_va]

    def de_la_parte(self, parte):
        que_cuenta = reparto.limpio(parte.get("que_cuenta"))
        return [f"  # qué pasa: {que_cuenta}"] if que_cuenta else []

    def comprobar(self, partes):
        """Que cada una diga qué cuenta, y sin cifras inventadas: acabarían en el texto."""
        historia = lectura.leer(f"genero {self.suyo.genero.clave}\n{self.ghost}")
        for parte in partes:
            que_cuenta, titulo = reparto.limpio(parte.get("que_cuenta")), parte.get("titulo")
            if len(que_cuenta.split()) < POCO:
                self.errores.append(f"«{titulo}» no dice qué cuenta: ponlo en una o dos frases, con lo concreto.")
            if los_datos.la_ia_propone(self.suyo.genero):
                continue
            for cifra in los_datos.cifras_nuevas(historia, que_cuenta):
                self.errores.append(f"El plan dice «{cifra}», y el autor no lo ha dicho: quítalo.")


def _dudar(historia, ghost, _idea, modelo):
    """Lo que el plan da por cierto y ni la propia IA se cree: si se queda en el plan, acaba en el texto."""
    if los_datos.sale_todo_del_autor(historia.genero):
        return []
    cuenta = {parte: encargo.bloque(ghost, parte).get("que_pasa") or "" for parte in historia.escenas}
    plan = "\n".join(f"- {historia.escenas[parte].titulo}: {dicho}" for parte, dicho in cuenta.items())
    frases = [frase for dicho in cuenta.values() for frase in leida.frases(dicho) if len(frase.split()) >= POCO]
    fallos = [(frase, modelo.que_falla(frase, historia.titulo, plan)) for frase in frases]
    return [
        f"El plan dice «{frase}», y parece falso: {falla} Dilo como es de verdad, o quítalo"
        for frase, falla in fallos
        if falla
    ]


def _anotar(historia, parte, prosa, anotado="", del_autor=False):
    """En un manual, con los pasos numerados."""
    if not del_autor and lo_pedido.va_por_pasos(historia.genero):
        prosa = retoques.en_pasos(prosa)
    return REDACTOR.anotar(historia, parte, prosa, anotado, del_autor)


ARTICULISTA = replace(
    REDACTOR,
    esquema=reparto.esquema(de_cada_parte={"que_cuenta": TXT}),
    planea=reparto.planea(CABEZA, DETALLE, EJEMPLO),
    dudar=_dudar,
    encargar=reparto.encargar,
    asentar=reparto.asentar,
    traducir=Traduccion,
    anotar=_anotar,
)
