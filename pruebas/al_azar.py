"""Historias al azar, muchas con contradicciones, para enfrentar a los dos comprobadores: el núcleo (Z3) y Lean."""

import random

PERSONAS = ["Ana", "Leo", "Eva"]
LUGARES = ["Madrid", "Toledo", "Cocina"]
OBJETOS = ["llave", "carta"]


def historia(semilla):
    azar = random.Random(semilla)
    lineas = [*_fichas(azar)]
    dia = 0
    for n in range(1, azar.randint(3, 6)):
        dia += azar.randint(0, 2)
        lineas += [f'escena {n} "Escena {n}"', *(f"  {linea}" for linea in _escena(azar, n, dia))]
    return "\n".join(lineas) + "\n"


def _alguna(azar, probable, *lineas):
    return [azar.choice(lineas)] if azar.random() < probable else []


def _fichas(azar):
    yield from ("lugar Madrid", "lugar Toledo", "lugar Cocina en Madrid", 'secreto robo "quién robó"')
    yield f"viaje Madrid Toledo {azar.randint(1, 30)}h"
    yield 'suceso incendio "arde la casa"'
    yield 'suceso ruina "se arruinan"'
    yield from _alguna(azar, 0.5, "regla incendio causa ruina", "regla incendio impide ruina")
    for quien in PERSONAS:
        nace = azar.choice(["", f" nace {azar.randint(1970, 2005)}", f" nace {azar.randint(1970, 2005)}-05-20"])
        yield f"personaje {quien}{nace}"
    for objeto in OBJETOS:
        yield f"objeto {objeto}" + azar.choice(["", " de Ana", " en Toledo"])
    yield from _alguna(
        azar, 0.3, 'relacion Ana "madre de" Eva', 'relacion Eva "hija de" Ana', 'relacion Leo "padre de" Ana'
    )
    yield from _alguna(azar, 0.2, "sabe Ana robo", "sabe Leo robo")
    yield from _alguna(azar, 0.3, "dato Ana ojos verdes", "dato Leo ojos negros")


def _escena(azar, n, dia):
    dentro = azar.randint(1, max(1, n - 1))
    yield from _alguna(azar, 0.6, f"cuando 2020-03-{dia + 1:02} {azar.randint(6, 22):02}:00")
    if n > 1:
        yield from _alguna(
            azar,
            0.4,
            f"tras {dentro}",
            f"tras {dentro} al menos 2d",
            f"tras {dentro} al menos 1h como mucho 3d",
            f"durante {dentro}",
        )
    yield from _alguna(azar, 0.1, "dia lunes", "dia domingo")
    yield from _alguna(azar, 0.8, *(f"en {lugar}" for lugar in LUGARES))
    yield f"presentes {', '.join(azar.sample(PERSONAS, azar.randint(1, 3)))}"
    for _ in range(azar.randint(0, 3)):
        uno, otro = azar.sample(PERSONAS, 2)
        objeto, ojos = azar.choice(OBJETOS), azar.choice(["verdes", "negros"])
        yield azar.choice(
            [
                f"descubre {uno} robo",
                f"revela {uno} robo a {otro}",
                f"usa {uno} {objeto}",
                f"coge {uno} {objeto}",
                f"da {uno} {objeto} a {otro}",
                f"deja {uno} {objeto}",
                f"edad {uno} {azar.randint(15, 50)}",
                f"dato {uno} ojos {ojos}",
                f'cambia {uno} ojos {ojos} porque "lentillas"',
                f'sufre {uno} "fiebre"',
                f'sana {uno} "fiebre"',
                "ocurre incendio",
                "ocurre ruina",
            ]
        )
    yield from _alguna(azar, 0.12, *(f"muere {quien}" for quien in PERSONAS))
    yield from _alguna(azar, 0.05, "mismo Ana Leo", "mismo Leo Eva")
    yield from _alguna(azar, 0.1, *(f'intencional {que} "es un sueño"' for que in ("tiempo", "vida", "lugar", "dato")))
