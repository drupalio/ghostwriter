"""Mide cómo de bien se leen las ideas: python -m pruebas.medir_ideas [valdemora|triaca][-enrevesadas]. Necesita Ollama abierto.

No es una prueba automática: un modelo local no contesta igual en todas partes. Sirve para saber si un cambio en la
lectura (evaluador/descomponer.py) mejora o empeora. Cada idea lleva los hechos que de verdad cuenta; entre paréntesis,
los que también valen."""

from __future__ import annotations

import re
import shlex
import sys
import time

from ghostwriter.evaluador import caso, descomponer, entrada
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import lectura
from ghostwriter.nucleo.nucleo import Nucleo
from pruebas.comun import RAIZ

IDEAS = {
    "valdemora": """
Clara vuelve al taller y Tomás le confiesa que Inés vendió la maquinaria.
  en Taller; está Clara; está Tomás; revela Tomás venta Clara
En Madrid, Clara recibe una llamada de Inés.
  en Madrid; está Clara; (en Estudio)
Vidal muere en su finca y Mateo encuentra el cuerpo.
  en Finca; está Vidal; está Mateo; muere Vidal
Tomás se pierde por la plaza y no recuerda su nombre.
  en Plaza; está Tomás
Clara descubre en la carta de su madre que Julia sabía lo de la venta.
  está Clara; descubre Clara carta; (descubre Clara venta)
Mateo le cuenta a Clara que el reloj de la torre es una copia.
  está Mateo; está Clara; revela Mateo copia Clara
Clara habla con Lucía de Tomás.
  está Clara; está Lucía
Nadie viene a la inauguración en el Ayuntamiento.
  en Ayuntamiento
Inés, en la cocina, piensa en Julia y llora.
  está Inés; (en Casa)
Clara sueña con la muerte de su padre.
  está Clara
Tomás está a punto de morir, pero Clara llama al médico a tiempo.
  está Tomás; está Clara
Mateo le pregunta a Inés si vendió la maquinaria, y ella lo niega.
  está Mateo; está Inés
Vidal le enseña a Clara la maquinaria original en la finca y ella comprende que Inés la vendió.
  en Finca; está Vidal; está Clara; descubre Clara venta
Julia muere antes de contarle a nadie lo que sabe.
  está Julia; muere Julia
Lucía sube a la torre sola.
  en Torre; está Lucía
Clara encuentra los planos en la tapa del cuaderno, en el taller.
  en Taller; está Clara; descubre Clara planos
Inés le confiesa a Tomás la venta delante de Clara.
  está Inés; está Tomás; está Clara; revela Inés venta Tomás; (revela Inés venta Clara)
El Forastero llega a la estación y pregunta por Clara.
  en Estación; está Forastero
Clara no quiere contarle a Mateo que su padre está perdiendo la memoria.
  está Clara; (está Mateo)
Años después, Lucía vuelve a Valdemora y encuentra parado el reloj de la torre.
  en Valdemora; está Lucía
Tomás, Inés y Clara cenan en casa sin hablarse.
  en Casa; está Tomás; está Inés; está Clara
Clara viaja a Madrid para ver a Vidal, que ya no vive allí.
  en Madrid; está Clara
""",
    "triaca": """
Irene vuelve a la farmacia y Pilar le da la llave del armario.
  en Farmacia; está Irene; está Pilar
Teresa llama desde Valencia y le cuenta a Irene que Ramón la acusó de robar.
  está Irene; revela Teresa acusacion Irene; (está Teresa); (en Valencia)
Andrés muere en el bar.
  en Bar; está Andrés; muere Andrés
Pilar recuerda a Ramón mientras limpia la casa.
  en Casa; está Pilar
Irene descubre en el libro de cuentas que Ramón vendió el albarelo.
  está Irene; descubre Irene venta
Andrés le dice a Irene que Teresa era una ladrona.
  está Andrés; está Irene; (revela Andrés acusacion Irene)
Irene y Andrés discuten en la plaza por el precio de la farmacia.
  está Irene; está Andrés; (en Cerrolobo)
Teresa no se atreve a entrar en la farmacia.
  está Teresa; (en Farmacia)
Irene cree que Ramón ha muerto, pero Pilar lo encuentra dormido en su cama.
  está Pilar; está Ramón; (está Irene); (en Casa)
Ramón confiesa a Teresa que fue él quien vendió el albarelo.
  está Ramón; está Teresa; revela Ramón venta Teresa
Pilar se calla lo del encargo cuando Irene le pregunta.
  está Pilar; está Irene
En Cerrolobo entierran a Ramón y solo va Pilar.
  en Cerrolobo; está Pilar
Irene lee la carta de Ramón a su madre por teléfono.
  está Irene; (está Teresa)
Todo el pueblo espera a Irene en el bar.
  en Bar; (está Irene)
Andrés quema la libreta en la farmacia antes de que Irene la vea.
  en Farmacia; está Andrés
Si Teresa muriera, Irene no volvería a Valencia.
  (está Irene); (está Teresa)
Pilar le revela a Irene que la llave era solo para la hija de Teresa.
  está Pilar; está Irene; revela Pilar encargo Irene
Irene despierta en el piso de Valencia y no encuentra a su madre.
  en Piso; está Irene
""",
}
# Las que más cuestan: lo que se supone, se teme, se niega, se promete o se dice de lejos no ha pasado.
IDEAS["valdemora-enrevesadas"] = """
Si Vidal muriera, Mateo se quedaría con la finca.
  (está Mateo); (está Vidal)
¿Y si Vidal muere en su finca?
  en Finca; está Vidal; muere Vidal
Si Tomás se enterara de la venta, echaría a Inés del taller.
  (está Tomás); (está Inés)
Clara está a punto de contarle a Tomás que Inés vendió la maquinaria, pero se calla.
  está Clara; está Tomás
Tomás promete que irá a Madrid a ver a Clara.
  está Tomás; (está Clara)
Inés teme que Mateo le cuente a Clara lo de la venta.
  está Inés
Lucía finge que Tomás ha muerto para que Clara vuelva a Valdemora.
  está Lucía; (está Clara)
Clara llama por teléfono a Inés desde Madrid.
  está Clara; en Madrid; (está Inés); (en Estudio)
Mateo no le dice a nadie que ha visto a Vidal en el taller.
  está Mateo
Vidal escribe a Tomás una carta donde admite que compró la maquinaria.
  está Vidal
Aunque Inés se lo prohíbe, Clara entra en la torre.
  en Torre; está Clara; (está Inés)
Nadie sabe si Vidal ha muerto.
  (está Vidal)
Mateo le jura a Clara que Tomás no murió en la torre.
  está Mateo; está Clara
En vez de ir a la finca, Clara se queda en el taller con su padre.
  en Taller; está Clara; está Tomás
"""
IDEAS["triaca-enrevesadas"] = """
Si Pilar muriera, nadie abriría el armario de la farmacia.
  (está Pilar)
¿Y si Andrés muere en el bar?
  en Bar; está Andrés; muere Andrés
Si Irene se enterara de lo que pasó con el albarelo, no volvería a hablar con Pilar.
  (está Irene); (está Pilar)
Pilar está a punto de decirle a Irene quién vendió el albarelo, pero entra Andrés.
  está Pilar; está Irene; está Andrés
Andrés asegura que irá a Valencia a hablar con Teresa.
  está Andrés; (está Teresa)
Teresa teme que Pilar le cuente a Irene lo de la acusación.
  está Teresa
Andrés finge que Pilar ha muerto para quedarse con la farmacia.
  está Andrés
Irene llama a Teresa desde la farmacia y le pregunta por Ramón.
  en Farmacia; está Irene; (está Teresa)
Pilar no le cuenta a nadie que Ramón vendió el albarelo.
  está Pilar
Ramón le escribe a Teresa una carta que nunca envía.
  está Ramón
Aunque Pilar no quiere, Irene abre el armario de la farmacia.
  en Farmacia; está Irene; (está Pilar)
Teresa no sabe si Ramón sigue vivo o ha muerto.
  está Teresa
Andrés le jura a Irene que Ramón no murió en la farmacia.
  está Andrés; está Irene
En lugar de volver a Valencia, Irene se queda en Cerrolobo con Pilar.
  en Cerrolobo; está Irene; está Pilar
"""
HISTORIA = {"valdemora": ("valdemora.ghost", "12"), "triaca": ("novela/triaca.ghost", "5")}


def hechos_de(linea):
    """«revela Inés venta a Tomás, Clara #?» -> un hecho por cada cosa que se puede acertar o fallar."""
    verbo, *args = [a.strip(",") for a in shlex.split(linea.replace("#?", "").replace(",", " "))]
    if verbo == "presentes":
        return {f"está {quien}" for quien in args}
    if verbo == "revela":
        quien, secreto, _, *oyentes = args
        return {f"revela {quien} {secreto} {otro}" for otro in oyentes}
    return {" ".join([verbo, *args])}


def medir(cual, modelo=MODELO, avisar=print):
    """(aciertos, inventados, olvidados)"""
    archivo, escena = HISTORIA[cual.partition("-")[0]]
    texto = (RAIZ / archivo).read_text(encoding="utf-8")
    nucleo = Nucleo(lectura.leer(texto))
    bien = de_mas = de_menos = 0
    for idea, notas in re.findall(r"^(\S.*)\n  (.*)$", IDEAS[cual], re.M):
        propuesta = {"text": idea, "kind": caso.IDEA, "scene": escena}
        este = caso.preparar(archivo, propuesta, texto, nucleo, {}, caso.Motores(None, None, modelo))
        dicho = descomponer.descomponer(este, {"intake": entrada.entrada(este, {})})
        leidos = set().union(*map(hechos_de, dicho["lines"]))
        notas = notas.split("; ")
        pide, vale = {n for n in notas if n[0] != "("}, {n.strip("()") for n in notas}
        bien += len(leidos & pide)
        de_mas += len(leidos - vale)
        de_menos += len(pide - leidos)
        if leidos - vale or pide - leidos:
            avisar(f"- {idea}\n    inventa: {sorted(leidos - vale)}  olvida: {sorted(pide - leidos)}")
    return bien, de_mas, de_menos


if __name__ == "__main__":
    for cual in sys.argv[1:] or IDEAS:
        empieza = time.time()
        bien, de_mas, de_menos = medir(cual)
        print(f"{cual}: {bien} aciertos, {de_mas} inventados, {de_menos} olvidados ({time.time() - empieza:.0f} s)")
