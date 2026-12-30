"""Cómo se le pide al modelo que cambie una parte ya escrita en prosa. Vale para cualquier género: lo que no puede tocar lo
dice su oficio, en {conserva}, y lo demás, las reglas de su clase."""

from __future__ import annotations

CAMBIA = """El autor ha leído la escena y pide esto: {peticion}

Reescribe la escena entera con ese cambio. Lo demás, como estaba: {conserva}. Devuelve solo el texto."""
PULE = """La escena tal como está:

{prosa}

Estas frases tienen problemas:

{frases}

Reescribe cada una (con su número) para corregir su problema, sin cambiar el tono, {conserva}, y sin repetir lo
que ya dicen las frases vecinas. Cada cosa se sigue llamando como en el resto del texto: no busques sinónimos. Si una frase sobra,
devuélvela vacía. {reglas}Devuelve JSON: {{"frases": [{{"n": número, "nueva": frase}}]}}."""
COMPLETA = """El texto:

{prosa}

Le falta algo: {falta}

Escribe solo eso, en una frase. Si el texto ya acaba con ella, cópiala tal cual."""
REESCRIBE = """Reescribe la escena entera corrigiendo esto, sin cambiar {conserva}:
{problemas}
Cada cosa se sigue llamando como hasta ahora, sin sinónimos. {reglas}Devuelve solo el texto."""
