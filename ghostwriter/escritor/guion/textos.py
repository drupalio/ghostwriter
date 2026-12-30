"""Lo que se le pide al modelo que escribe un guion, donde no vale lo de una novela."""

from __future__ import annotations

from ghostwriter.escritor.novela import textos
from ghostwriter.ia.esquemas import lista, obj, uno_de

DENTRO, FUERA = "interior", "exterior"
ESCENA = obj(**{**textos.ESCENA["properties"], "donde_es": uno_de([DENTRO, FUERA])})
PLAN = obj(**{**textos.PLAN["properties"], "capitulos": lista(obj(escenas=lista(ESCENA)))})
DE_CADA_ESCENA = f"""- «donde_es»: «{DENTRO}» o «{FUERA}», según dónde esté ese lugar.
- «que_pasa»: lo que se ve y de qué hablan. Lo que alguien piensa no se ve.
"""
DE_UN_GUION = f"""- Todas las escenas van en un solo elemento de «capitulos»: un guion no tiene capítulos.
{DE_CADA_ESCENA}- «nace»: 0 si la edad no importa.
"""
ESCRIBE = """Eres un guionista que escribe en español una escena de {clase}. Devuelve SOLO la escena, con esta forma:
- Lo que se ve, en su propia línea.
- Cuando alguien habla, una línea con su nombre en mayúsculas, dos puntos y lo que dice. Nunca con una raya. Si hace falta decir
  cómo lo dice, entre paréntesis detrás de los dos puntos. Pocas veces.
Sin encabezado, sin título, sin planos ni movimientos de cámara, sin comentarios y sin Markdown.
{reglas}

Ejemplo de la forma, de otro guion:
Una mujer entra con la chaqueta empapada. El hombre no levanta la vista del plato.
MUJER: ¿Ya has cenado?
HOMBRE: Se enfría.
Ella cuelga la chaqueta en la silla. Gotea.
MUJER: (por la silla) Luego lo seco."""
CONSERVA = "lo que pasa, quién está, quién dice cada cosa y lo que tiene que quedar contado"


def encargar(idea):
    """La idea del autor, contada al que planea."""
    return textos.encargar_que_no_se_parte(idea, "guion")
