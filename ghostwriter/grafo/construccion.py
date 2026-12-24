"""De lo que sabe el núcleo a los nodos y las aristas de cada capa. Una función por capa."""

from __future__ import annotations

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.modelo import Hecho


def construir(grafo):
    _estructura(grafo)
    _tiempo(grafo)
    _espacio(grafo)
    _personajes(grafo)
    _objetos(grafo)
    _saber(grafo)
    _trama(grafo)


def poner_capas(grafo):
    """En qué capas está cada nodo: la suya y las de todas sus aristas."""
    for nodo in grafo.nodos.values():
        nodo["capas"] = {nodo["capa"]}
    for arista in grafo.aristas:
        grafo.nodos[arista["de"]]["capas"].add(arista["capa"])
        grafo.nodos[arista["a"]]["capas"].add(arista["capa"])


# Estructura: (libros,) capítulos y escenas en el orden del libro


def _estructura(grafo):
    raiz = grafo.nodo("historia", "historia", grafo.titulo)
    libros = _libros(grafo, raiz)
    capitulos = {titulo: grafo.nodo("capitulo", titulo) for titulo, _ in grafo.historia.capitulos}
    for titulo, hecho in grafo.historia.capitulos:
        libro = grafo.libro_de(hecho.escena) or grafo.libro_del_capitulo(titulo)
        grafo.arista(libros.get(libro, raiz), capitulos[titulo], "contiene", "estructura", hecho)
    previa = None
    for numero, escena in enumerate(grafo.libro.escenas.values(), 1):
        libro = grafo.libro_de(escena.id)
        nodo = grafo.nodo(
            "escena",
            escena.id,
            f"{escena.id}. {escena.titulo}",
            numero=numero,
            capitulo=escena.capitulo,
            libro=libro,
        )
        contenedor = capitulos.get(escena.capitulo) or libros.get(libro, raiz)
        grafo.arista(contenedor, nodo, "contiene", "estructura", escena.hecho, escena=escena.id)
        if previa:
            grafo.arista(previa, nodo, "sigue", "estructura", escena=escena.id)
        previa = nodo
    for trasfondo in grafo.historia.trasfondos.values():
        grafo.nodo("trasfondo", trasfondo.id, trasfondo.titulo, escena=trasfondo.id)


def _libros(grafo, raiz):
    """{número: nodo} de los libros de la saga; vacío fuera de una saga."""
    nodos = {}
    for libro in grafo.saga.libros if grafo.saga else ():
        nodos[libro.numero] = grafo.nodo(
            "libro",
            str(libro.numero),
            f"{libro.numero}. {grafo.saga.titulos[libro.numero]}",
            numero=libro.numero,
            archivo=grafo.archivos.get(libro.numero),
            mundo=libro.mundo,
        )
        grafo.arista(raiz, nodos[libro.numero], "contiene", "estructura")
    return nodos


# Tiempo: lo que se sabe que va antes, dicho («tras») o deducido de las fechas


def _tiempo(grafo):
    dichas = set()
    for escena in grafo.historia.escenas.values():
        for otra, minimo, maximo, hecho in escena.tras:
            grafo.arista(
                grafo.id_escena(otra),
                grafo.id_escena(escena.id),
                "antes de",
                "tiempo",
                hecho,
                escena=escena.id,
                minimo=fechas.formato_duracion(minimo) if minimo else None,
                maximo=fechas.formato_duracion(maximo) if maximo is not None else None,
            )
            dichas.add((otra, escena.id))
        for otra, hecho in escena.durante:
            grafo.arista(
                grafo.id_escena(escena.id), grafo.id_escena(otra), "durante", "tiempo", hecho, escena=escena.id
            )
            dichas |= {(otra, escena.id), (escena.id, otra)}
    ventanas = grafo.nucleo.ventanas
    for a, b in zip(grafo.cronologia, grafo.cronologia[1:]):
        if (a, b) not in dichas and ventanas[a][1] < ventanas[b][0]:
            grafo.arista(grafo.id_escena(a), grafo.id_escena(b), "luego", "tiempo", escena=b, deducida=True)


def _espacio(grafo):
    historia = grafo.historia
    for lugar, padre in historia.lugares.items():
        nodo = grafo.nodo("lugar", lugar)
        if padre:
            grafo.arista(nodo, grafo.nodo("lugar", padre), "dentro de", "espacio")
    for a, b, minutos in historia.viajes:
        dura = fechas.formato_duracion(minutos)
        grafo.arista(grafo.nodo("lugar", a), grafo.nodo("lugar", b), "viaje", "espacio", dura=dura)
    for escena in historia.escenas.values():
        if escena.lugar:
            lugar, hecho = escena.lugar
            grafo.arista(
                grafo.id_escena(escena.id), grafo.nodo("lugar", lugar), "pasa en", "espacio", hecho, escena=escena.id
            )


def _personajes(grafo):
    historia = grafo.historia
    persona = lambda nombre: grafo.nodo("personaje", nombre)
    for personaje, nace in historia.personajes.items():
        extra = {}
        if nace:
            primero, ultimo, _ = nace
            extra["nace"] = (
                primero.isoformat() if primero == ultimo else f"entre {primero.isoformat()} y {ultimo.isoformat()}"
            )
        grafo.nodo("personaje", personaje, **extra)
    for institucion, que in historia.instituciones.items():
        grafo.nodo("institucion", institucion, que=que)
    alguien = lambda nombre: grafo.nodo("institucion", nombre) if nombre in historia.instituciones else persona(nombre)
    for a, relacion, b, hecho in historia.relaciones:
        grafo.arista(alguien(a), alguien(b), relacion, "personajes", hecho)
    if historia.narra:
        grafo.arista("historia", persona(historia.narra[0]), "la cuenta", "personajes", historia.narra[1])
    for de, hacia, valores, porque, hecho in historia.vinculos:
        grafo.arista(
            persona(de),
            persona(hacia),
            "vínculo",
            "personajes",
            hecho,
            afecto=valores.get("afecto"),
            confianza=valores.get("confianza"),
            porque=porque,
        )
    for escena in historia.escenas.values():
        nodo = grafo.id_escena(escena.id)
        for personaje in escena.presentes:
            hecho = escena.quienes.get(personaje)
            grafo.arista(nodo, persona(personaje), "está", "personajes", hecho, escena=escena.id)
        if escena.narra:
            grafo.arista(nodo, persona(escena.narra[0]), "la cuenta", "personajes", escena.narra[1])
        for verbo, personaje, secreto, hecho in escena.a_solas:
            if secreto is None:  # si cuenta un secreto, va en la capa de quién sabe qué
                grafo.arista(nodo, persona(personaje), verbo, "personajes", hecho)


def _objetos(grafo):
    """De quién es cada objeto, o dónde está, al empezar. Por qué manos pasa va con los sucesos."""
    for objeto, inicio in grafo.historia.objetos.items():
        nodo = grafo.nodo("objeto", objeto)
        if inicio:
            clase, donde = inicio
            tipo, enlace = ("personaje", "de") if clase == "persona" else ("lugar", "en")
            grafo.arista(nodo, grafo.nodo(tipo, donde), enlace, "objetos")


# Quién sabe qué


def _saber(grafo):
    historia = grafo.historia
    persona = lambda nombre: grafo.nodo("personaje", nombre)
    secreto_ = lambda nombre: grafo.nodo("secreto", nombre)
    lector = grafo.nodo("lector", "lector", "El lector")
    for secreto, texto in historia.secretos.items():
        grafo.nodo("secreto", secreto, texto)
    for personaje, secreto, hecho in historia.sabidos:
        grafo.arista(persona(personaje), secreto_(secreto), "sabe", "saber", hecho, desde="el principio")
    for escena in historia.escenas.values():
        for verbo, personaje, secreto, oyentes, hecho in escena.saberes:
            grafo.arista(
                persona(personaje), secreto_(secreto), verbo, "saber", hecho, oyentes=", ".join(oyentes) or None
            )
            for oyente in oyentes:
                grafo.arista(persona(oyente), secreto_(secreto), "se entera", "saber", hecho, por=personaje)
    for version in grafo.nucleo.versiones:
        _version(grafo, version)
    for a, b, hecho in historia.identidades:
        grafo.arista(persona(a), persona(b), "es la misma persona que", "personajes", hecho, simetrica=True)
    for secreto, escena in grafo.nucleo.se_entera_en.items():
        grafo.arista(lector, secreto_(secreto), "se entera", "saber", escena=escena)


def _version(grafo, version):
    """Lo que se cuenta y no es verdad: quién lo dice y quién se queda con ello."""
    hecho = Hecho(version["linea"], "", None, version["escena"])
    secreto = grafo.nodo("secreto", version["secreto"])
    grafo.arista(
        grafo.nodo("personaje", version["quien"]),
        secreto,
        "miente sobre" if version["miente"] else "cuenta otra versión de",
        "saber",
        hecho,
        dice=version["texto"],
        oyentes=", ".join(version["a"]) or "el lector",
    )
    for oyente in version["a"]:
        grafo.arista(
            grafo.nodo("personaje", oyente),
            secreto,
            "oye mentir sobre" if oyente in version["ya"] else "cree otra versión de",
            "saber",
            hecho,
            dice=version["texto"],
            por=version["quien"],
        )


# Trama: hilos, sucesos, las reglas que los encadenan y lo que pasa en cada escena


def _trama(grafo):
    historia = grafo.historia
    for nombre, pregunta in historia.hilos.items():
        grafo.nodo("hilo", nombre, pregunta, abierto=historia.abiertos.get(("hilo", nombre)))
    for nombre, texto in historia.posibles.items():
        grafo.nodo("suceso", nombre, texto)
    for nombre, texto in historia.temas.items():
        grafo.nodo("tema", nombre, texto)
    for escena in historia.escenas.values():
        for tema, hecho in escena.temas:
            grafo.arista(grafo.id_escena(escena.id), grafo.nodo("tema", tema), "trata de", "trama", hecho)
    for causas, efecto, resultado, porque, hecho in historia.reglas:
        for causa in causas:
            grafo.arista(
                grafo.nodo("suceso", causa),
                grafo.nodo("suceso", resultado),
                efecto,
                "trama",
                hecho,
                porque=porque,
                junto=", ".join(otra for otra in causas if otra != causa) or None,
            )
    for suceso in historia.sucesos:
        _suceso(grafo, *suceso)


def _suceso(grafo, verbo, args, porque, hecho):
    if verbo in ("coge", "usa", "da", "deja"):
        _cambia_de_manos(grafo, verbo, args, porque, hecho)
        return
    if verbo == "lector":  # lector sabe|pista|necesita|ignora SECRETO
        grafo.arista(grafo.nodo("lector", "lector"), grafo.nodo("secreto", args[1]), args[0], "saber", hecho)
        return
    escena = grafo.id_escena(hecho.escena) if hecho.escena is not None else "historia"
    detalle = args[1] if len(args) > 1 else None
    if verbo in ("abre", "avanza", "cierra"):
        grafo.arista(escena, grafo.nodo("hilo", args[0]), verbo, "trama", hecho)
    elif verbo == "presenta":
        grafo.arista(escena, grafo.nodo("personaje", args[0]), verbo, "trama", hecho)
    elif verbo in ("ocurre", "evita"):
        grafo.arista(escena, grafo.nodo("suceso", args[0]), verbo, "trama", hecho, quien=detalle)
    elif verbo in ("muere", "sufre", "sana"):
        grafo.arista(escena, grafo.nodo("personaje", args[0]), verbo, "personajes", hecho, que=detalle, porque=porque)
    elif verbo in ("muestra", "destruye"):
        grafo.arista(escena, grafo.nodo("objeto", args[0]), verbo, "objetos", hecho, porque=porque)


def _cambia_de_manos(grafo, verbo, args, porque, hecho):
    personaje, objeto = grafo.nodo("personaje", args[0]), grafo.nodo("objeto", args[1])
    para = args[3] if verbo == "da" else None
    grafo.arista(personaje, objeto, verbo, "objetos", hecho, para=para, porque=porque)
    if verbo == "da":
        grafo.arista(objeto, grafo.nodo("personaje", para), "pasa a", "objetos", hecho)
    elif verbo == "deja":
        lugar = grafo.historia.escenas[hecho.escena].lugar
        sitio = args[3] if len(args) > 3 else lugar and lugar[0]
        if sitio:
            grafo.arista(objeto, grafo.nodo("lugar", sitio), "queda en", "objetos", hecho)
