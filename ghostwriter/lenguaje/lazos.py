"""Qué clase de lazo es una relación escrita con palabras: «hermana de», «enemigo de», «socia de»…"""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis

# El papel de quien va delante: en «madre de», Ana es la madre.
PARIENTES = {
    "madre": "parent",
    "padre": "parent",
    "hijo": "child",
    "hermano": "sibling",
    "gemelo": "sibling",
    "mellizo": "sibling",
    "esposo": "spouse",
    "marido": "spouse",
    "mujer": "spouse",
    "abuelo": "grandparent",
    "nieto": "grandchild",
    "tio": "uncle",
    "sobrino": "nephew",
    "primo": "cousin",
    "cunado": "in-law",
    "suegro": "in-law",
    "yerno": "in-law",
    "nuera": "in-law",
}
AMISTAD = {"amigo", "companero", "aliado", "confidente", "novio", "amante", "pareja"}
ENEMISTAD = {"enemigo", "rival", "adversario", "perseguidor"}
FEMENINAS = {"madre", "mujer", "nuera"}  # no hacen el masculino cambiando la «a»


def papel(relacion):
    """«hermana de» -> «sibling»; None si no es un parentesco."""
    return next((PARIENTES[palabra] for palabra in _palabras(relacion) if palabra in PARIENTES), None)


def clase(relacion):
    """«kinship», «friendship», «enmity» o «bond» (otro lazo cualquiera)."""
    if papel(relacion):
        return "kinship"
    palabras = _palabras(relacion)
    return "friendship" if AMISTAD & palabras else "enmity" if ENEMISTAD & palabras else "bond"


def _palabras(relacion):
    """Sin tildes y en masculino: «Hermana de» -> {«hermano», «de»}."""
    masculino = lambda p: p[:-1] + "o" if p.endswith("a") and p not in FEMENINAS else p
    return {masculino(palabra.replace("ñ", "n")) for palabra in sintaxis.llano(relacion).split()}
