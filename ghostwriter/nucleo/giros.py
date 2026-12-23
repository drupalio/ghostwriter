"""Los cambios de carácter y de vínculos que piden una explicación."""

from __future__ import annotations

SALTO = 3  # un vínculo que cambia tanto de golpe pide una explicación


def buscar(nucleo):
    """Cambios interiores que nada prepara. Avisa, no acusa: la gente cambia."""
    puesto = {e: i for i, e in enumerate(nucleo.cronologia)}
    cuando = lambda f: (puesto.get(f.escena, -1), f.linea)
    superado = {}
    for verbo, personaje, tipo, texto, _, hecho in nucleo.historia.giros:
        if verbo == "supera":
            superado.setdefault((personaje, tipo, texto), []).append(puesto[hecho.escena])
    for verbo, personaje, tipo, texto, porque, hecho in nucleo.historia.giros:
        if (
            verbo == "contradice"
            and not porque
            and not any(x <= puesto[hecho.escena] for x in superado.get((personaje, tipo, texto), []))
        ):
            nombre = {"limite": "límite"}.get(tipo, tipo)
            nucleo.sin_explicar.append(
                (
                    f"{personaje} actúa contra su {nombre} «{texto}» en la escena {hecho.escena}, y nada lo explica",
                    hecho,
                )
            )
    ultimo = {}
    for a, b, valores, porque, hecho in sorted(nucleo.historia.vinculos, key=lambda v: cuando(v[-1])):
        saltos = []
        for clase, v in valores.items():
            previo = ultimo.get((a, b, clase))
            if previo is not None and abs(v - previo) >= SALTO:
                saltos.append(f"{'el afecto' if clase == 'afecto' else 'la confianza'} pasa de {previo} a {v}")
            ultimo[a, b, clase] = v
        if saltos and not porque and hecho.escena:
            nucleo.sin_explicar.append(
                (
                    f"Lo que {a} siente por {b} cambia de golpe en la escena {hecho.escena}: "
                    f"{' y '.join(saltos)}, y nada lo explica",
                    hecho,
                )
            )
