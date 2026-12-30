"""El plan de un contrato, llevado al lenguaje .ghost: quiénes firman y qué se acuerda en cada cláusula."""

from __future__ import annotations

import re

from ghostwriter.escritor.prosa import reparto
from ghostwriter.lenguaje import sintaxis
from ghostwriter.textos import firmas, los_datos

DOS = 2
SE_PRESENTA = re.compile(
    r"^(?:yo\s+)?(?:soy|me llamo)\b|^(?:(?:el|la|mi)\s+)?\w+\s+(?:es|se llama)\s+[A-ZÁÉÍÓÚÑ]", re.I
)
POR_DECIDIR = "Queda por decidir: "
LEE = "Lees lo que ha contado alguien sobre un acuerdo y contestas a una pregunta. Responde solo con la letra."
YA_LO_DICE = ["sí, ya lo dice", "no, falta por decir"]
SU_NUMERO = re.compile(r"\d{5,}|\b(?=\w*\d)(?=\w*[^\W\d_])\w{6,}\b")  # el del documento de cada uno
EJEMPLO = {
    "firmantes": [{"papel": "Dueño", "quien": "Marta Gil, con documento 11223344"}, {"papel": "Cuidador", "quien": ""}],
    "titulo": "Contrato para cuidar un huerto",
    "partes": [
        {"datos": [1, 3], "titulo": "Qué se cuida", "falta": []},
        {"datos": [2], "titulo": "El pago", "falta": ["qué día se paga"]},
        {"datos": [], "titulo": "Cómo se acaba", "falta": ["con cuánto tiempo hay que avisar"]},
    ],
    "fuera": [],
}


def asentar(plan, idea, desde=None):
    """Como en los demás, pero lo que solo dice quién es alguien ya está en «firmantes»: no hace falta en una cláusula."""
    plan = reparto.asentar(plan, idea, desde)
    if not isinstance(plan, dict):
        return plan
    firman = "\n".join(f"{uno.get('papel')}: {uno.get('quien')}" for uno in plan.get("firmantes") or [])
    for donde, numeros, dichos in (
        (plan, "sueltos", "sin_sitio"),
        *((uno, "datos", "dicen") for uno in plan["partes"]),
    ):
        quedan = [
            (numero, dicho)
            for numero, dicho in zip(donde[numeros], donde[dichos])
            if not (SE_PRESENTA.search(dicho) and los_datos.tiene_algo(dicho) and los_datos.sale_en(dicho, firman))
        ]
        donde[numeros], donde[dichos] = [numero for numero, _ in quedan], [dicho for _, dicho in quedan]
    return plan


def repasar(plan, _idea, modelo):
    """Quita de lo que falta por decidir lo que el autor ya ha dicho: al modelo se le escapa al planear, pero si se le pregunta
    una cosa sola, lo ve."""
    if not isinstance(plan, dict):
        return plan
    partes, ya = plan.get("partes") or [], set()
    acordado = [dato for parte in partes for dato in parte.get("dicen") or []]
    acordado += [f"{uno.get('papel')}: {uno.get('quien')}" for uno in plan.get("firmantes") or []]
    contexto = "LO ACORDADO:\n" + "\n".join(f"- {dato}" for dato in acordado)
    for parte in partes:
        faltan = [falta for falta in parte.get("falta") or [] if sintaxis.llano(str(falta)) not in ya]
        parte["falta"] = [
            falta
            for falta in dict.fromkeys(faltan)
            if modelo.cual(f"¿Dice ya lo acordado esto?: {falta}", contexto, YA_LO_DICE, LEE) == 1
        ]
        ya.update(sintaxis.llano(str(falta)) for falta in parte["falta"])
    return plan


class Traduccion(reparto.Traduccion):
    def cabeza(self):
        if self.suyo.firmantes:
            return [firmante.hecho.texto for firmante in self.suyo.firmantes.values()]
        salida = {}
        for uno in self.plan.get("firmantes") or []:
            papel = reparto.limpio(uno.get("papel"), 40)
            if papel:
                papel = papel[0].upper() + papel[1:]
                salida.setdefault(papel, f'firmante {sintaxis.entrecomillar(papel)} "{self._quien(papel, uno)}"')
        if len(salida) < DOS:
            self.errores.append("En «firmantes» tienen que estar todos los que firman, y son al menos dos.")
        return list(salida.values())

    def _quien(self, papel, uno):
        """Lo que se sabe de él; lo que falta, como un hueco que rellena el autor."""
        quien = reparto.limpio(uno.get("quien"), 300).rstrip(".")
        if quien and not self.lo_ha_dicho(f"Es {quien}"):
            self.errores.append(
                f"El autor no ha dado esos datos de «{papel}»: en «quien» pon solo lo que dice él, o nada."
            )
        if not re.search(r"[A-ZÁÉÍÓÚÑ]", quien):
            return f"[nombre completo {firmas.de_quien(papel)}], con documento [número del documento {firmas.de_quien(papel)}]"
        if SU_NUMERO.search(quien):
            return quien
        return f"{quien}, con documento [número del documento {firmas.de_quien(papel)}]"

    def de_la_parte(self, parte):
        faltan = [falta for uno in parte.get("falta") or [] if (falta := reparto.limpio(uno, 80).strip(" .[]"))]
        return [f"  # qué pasa: {POR_DECIDIR}{'; '.join(faltan)}"] if faltan else []
