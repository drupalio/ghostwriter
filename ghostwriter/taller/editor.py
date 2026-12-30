"""El editor: el texto y el .ghost, comprobados mientras se escribe."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import citas, partes
from ghostwriter.nucleo import cumplimiento, mentiras
from ghostwriter.taller import ficha, sumar
from ghostwriter.textos import avisos, metrica

PRINCIPIO = {"fichero": "ghost", "linea": 1, "desde": 0, "hasta": 0}


class Editor:
    """El editor: el texto y el .ghost, comprobados mientras se escribe."""

    def __init__(self, carpeta, historial, biblioteca, sagas, revisiones, turno):
        self.carpeta, self.historial, self.biblioteca = carpeta, historial, biblioteca
        self.sagas, self.revisiones, self.turno = sagas, revisiones, turno

    def abrir(self, nombre):
        """Los dos archivos que se editan: el .ghost y, si lo hay, su manuscrito con anotaciones."""
        ruta = self.carpeta.ruta(nombre)
        ghost = ruta.read_text(encoding="utf-8")
        md = self.carpeta.manuscrito_de(ruta, ghost)
        return {
            "ghost": {"nombre": ruta.name, "texto": ghost},
            "md": {"nombre": md.name, "texto": md.read_text(encoding="utf-8")} if md else None,
            "origen": _word_de(ghost),
        }

    def comprobar(self, pide):
        """Revisa lo que hay en el editor, guardado o no. Cada aviso dice en qué archivo, línea y columnas está."""
        ruta, ghost = self.carpeta.ruta(pide["archivo"]), pide["ghost"]
        texto, origen, md = self.biblioteca.todo(ruta, ghost, pide.get("md"))
        tramos = partes.tramos(md) if md else []
        sitios = _Sitios(ghost, origen)
        escenas = {
            "md": [{"id": ident, "linea": md.count("\n", 0, desde) + 1} for ident, desde, _ in tramos],
            "ghost": [
                {"id": m[1], "linea": ghost.count("\n", 0, m.start()) + 1}
                for m in re.finditer(r'(?m)^[ \t]*escena\s+"?([^"\s]+)', ghost)
            ],
        }
        try:
            nucleo = self.biblioteca.nucleo(texto)
        except ErrorGhost as e:
            return {"diagnosticos": [_error(sitios, str(e))], "escenas": escenas, "pendiente": []}
        historia, resueltos = nucleo.historia, self.sagas.resueltos(pide["archivo"], texto, nucleo)
        perdidas = citas.citas_perdidas(historia, ruta.parent) if md and historia.manuscrito else []
        perdidas = [hecho for hecho in perdidas if hecho.linea not in origen]
        decir = historia.genero.decir
        diagnosticos = [
            *_del_texto(sitios, historia, md, ruta.parent),
            *_diagnosticos(sitios, nucleo, resueltos, perdidas),
        ]
        return {
            "diagnosticos": [{**uno, "texto": decir(uno["texto"])} for uno in diagnosticos],
            "escenas": escenas,
            "pendiente": [{**uno, "texto": decir(uno["texto"])} for uno in _pendiente(sitios, nucleo, resueltos)],
            "nombres": sorted(
                {
                    *historia.personajes,
                    *historia.lugares,
                    *historia.secretos,
                    *historia.hilos,
                    *historia.objetos,
                    *historia.posibles,
                    *historia.instituciones,
                    *historia.temas,
                    *historia.notas,
                    *historia.ideas,
                    *historia.objeciones,
                }
            ),
            "sugerencias": sumar.sugerir_presentes(historia, md, tramos),
            "poemas": metrica.verso_a_verso(historia, md) if historia.genero.versifica else [],
        }

    def estado_en(self, pide):
        """Cómo están las cosas al empezar una escena: lo que Lean llama el estado de la prueba."""
        ident = pide["escena"]
        texto = self.biblioteca.todo(self.carpeta.ruta(pide["archivo"]), pide["ghost"], pide.get("md"))[0]
        nucleo = self.biblioteca.nucleo(texto)
        sintaxis.conocido(ident, nucleo.libro.escenas, "escena")
        escena, rasgos = nucleo.historia.escenas[ident], nucleo.rasgos(ident)
        estado = {
            "escena": ident,
            "titulo": escena.titulo,
            "capitulo": escena.capitulo,
            "cuando": ficha.cuando(escena),
            "lugar": escena.lugar[0] if escena.lugar else None,
            "presentes": escena.presentes,
            "gente": _gente(nucleo, escena, rasgos),
            "lector": _lector(nucleo, ident),
            "reglas": _reglas(nucleo, ident),
        }
        cosas = {de: suyos for de, suyos in rasgos.items() if de not in nucleo.historia.personajes}
        if cosas:
            estado["cosas"] = cosas
        if nucleo.historia.genero.argumenta:
            estado["ideas"] = _ideas(nucleo.historia, escena)
            estado["objeciones"] = _objeciones(nucleo.historia, escena)
        if pide.get("md"):
            estado["revision"] = self.revisiones.pulir(pide, nucleo, ident)
        return estado

    def guardar(self, pide):
        """Guarda lo escrito en el editor, si nadie ha cambiado los archivos mientras tanto. Se puede deshacer."""
        ruta, ghost, texto = self.carpeta.ruta(pide["archivo"]), pide["ghost"], pide.get("md")
        with self.turno:
            ghost_antes = ruta.read_text(encoding="utf-8")
            if ghost_antes != pide["ghost_original"]:
                raise ErrorGhost("el .ghost ha cambiado mientras escribías; recarga el editor")
            md = self.carpeta.manuscrito_de(ruta, ghost_antes)
            texto_antes = md.read_text(encoding="utf-8") if md else None
            if texto is None:
                texto = texto_antes
            elif md and texto_antes != pide.get("md_original"):
                raise ErrorGhost("el texto ha cambiado mientras escribías; recarga el editor")
            if texto != texto_antes and _word_de(ghost_antes):
                raise ErrorGhost("el texto sale de Word: cámbialo allí")
            if md and self.carpeta.manuscrito_de(ruta, ghost) != md:
                raise ErrorGhost("el editor no cambia de manuscrito; hazlo en el .ghost a mano")
            self.historial.guardar(pide["archivo"], [(ruta, ghost_antes, ghost), (md, texto_antes, texto)])
        return self.abrir(pide["archivo"])


def _word_de(ghost):
    """El Word del que sale el texto, si sale de uno. Un .ghost a medio escribir también se puede abrir y guardar."""
    try:
        return lectura.leer(ghost).origen
    except ErrorGhost:
        return None


# Los avisos, cada uno en su sitio


class _Sitios:
    """Dónde está escrito cada hecho: en el .ghost o anotado en el texto."""

    def __init__(self, ghost, origen):
        self.lineas, self.origen = ghost.removesuffix("\n").split("\n"), origen

    def de(self, linea):
        if linea in self.origen:
            numero, desde, hasta = self.origen[linea]
            return {"fichero": "md", "linea": numero, "desde": desde, "hasta": hasta}
        if linea <= len(self.lineas):
            escrito = self.lineas[linea - 1]
            sangria = len(escrito) - len(escrito.lstrip())
            return {"fichero": "ghost", "linea": linea, "desde": sangria, "hasta": len(escrito)}
        return None


def _error(sitios, mensaje):
    """La historia no se puede leer: dónde y por qué."""
    m = re.match(r"línea (\d+): (.*)", mensaje, re.DOTALL)
    sitio = sitios.de(int(m[1])) if m else None
    return {**(sitio or PRINCIPIO), "clase": "error", "texto": m[2] if m else mensaje}


def _diagnosticos(sitios, nucleo, resueltos, perdidas):
    avisos = [
        *(("choque", c.regla.motivo, c.hechos) for c in nucleo.conflictos),
        *(("hueco", texto, [hecho]) for texto, hecho in nucleo.sin_explicar if texto not in resueltos),
        *(("hueco", f"No se pudo decidir: {r.motivo}", r.hechos) for r in nucleo.sin_resolver),
        *(("hueco", "Esta cita no está en el manuscrito", [hecho]) for hecho in perdidas),
        *(("intencional", f"{c.regla.motivo}. Motivo: {m}", c.hechos) for c, _, m in nucleo.intencionales),
    ]
    salida = []
    for clase, texto, hechos in avisos:
        donde = [sitio for hecho in hechos if (sitio := sitios.de(hecho.linea))]
        for i, sitio in enumerate(donde):  # se subraya en cada línea que interviene
            otros = donde[:i] + donde[i + 1 :]
            principal = i == len(donde) - 1
            salida.append({**sitio, "clase": clase, "texto": texto, "con": otros, "principal": principal})
    return salida


def _del_texto(sitios, historia, md, carpeta):
    """Lo que no cuadra según el género (un dato sin fuente, un verso que no mide), en la línea que lo dice."""
    salida = []
    for aviso in avisos.comprobar(historia, md, carpeta):
        if aviso.sitio:
            sitio = dict(zip(("fichero", "linea", "desde", "hasta"), ("md", *aviso.sitio)))
        else:
            sitio = (sitios.de(aviso.hechos[-1].linea) if aviso.hechos else None) or PRINCIPIO
        clase = avisos.CLASES[aviso.clase]
        salida.append(
            {
                **sitio,
                "clase": clase.como,
                "nombre": clase.nombre,
                "texto": aviso.motivo,
                "con": [],
                "principal": True,
                "de_todo": bool(aviso.sitio and not aviso.frase),  # no es de esa línea: es del poema entero
            }
        )
    return salida


def _pendiente(sitios, nucleo, resueltos):
    """Lo que la historia deja por contar."""
    pendiente = [
        *((texto, hecho) for texto, hecho in nucleo.abiertos if texto not in resueltos),
        *nucleo.historia.pendientes,
        *((cumplimiento.decir(escena, t, nucleo.historia), hecho) for escena, t, hecho in nucleo.por_escribir),
    ]
    return [{"texto": texto, **(sitios.de(hecho.linea) or {})} for texto, hecho in pendiente]


# El estado al empezar una escena


def _ideas(historia, escena):
    """Lo que sostiene una sección de un ensayo, y qué notas de cada idea cita ya."""
    ordenes = [(piezas[0], piezas[1:]) for piezas, _ in escena.debe] + [(v, args) for v, args, _ in escena.lineas]
    citadas = {nota for verbo, args, _ in escena.lineas if verbo == "cita" for nota in args}
    ideas = dict.fromkeys(args[0] for verbo, args in ordenes if verbo == "sostiene")
    return [
        {
            "nombre": idea,
            "texto": historia.ideas[idea].texto,
            "dicha": cumplimiento.cumplido(("sostiene", idea), escena.lineas, historia.ideas),
            "propia": historia.ideas[idea].propia,
            "notas": [
                {"nombre": nota, "texto": historia.notas[nota].texto, "citada": nota in citadas}
                for nota in historia.ideas[idea].notas
            ],
        }
        for idea in ideas
    ]


def _objeciones(historia, escena):
    """A lo que tiene que contestar una sección, y si ya lo hace."""
    pedidas = [piezas for piezas, _ in escena.debe if piezas[0] == "contesta"]
    return [
        {
            "nombre": nombre,
            "texto": historia.objeciones[nombre].texto,
            "contestada": cumplimiento.cumplido((verbo, nombre), escena.lineas, historia.ideas),
        }
        for verbo, nombre in pedidas
    ]


def _gente(nucleo, escena, rasgos):
    """Cómo llega cada uno de los presentes. Lo que no hay que contar, no sale."""
    presentes = nucleo.personas(escena.presentes)
    secretos, situacion = nucleo.historia.secretos, nucleo.situacion.get(escena.id, {})
    gente = []
    for personaje, edad, donde, sabe in nucleo.estado(escena.id):
        if personaje not in presentes:
            continue
        suya, otros_nombres = situacion.get(personaje, {}), nucleo.nombres(personaje)[1:]
        uno = {
            "personaje": personaje,
            "edad": edad,
            "donde": donde,
            "sabe": [secretos[s] for s in sabe],
            "lleva": suya.get("lleva", []),
            "sufre": suya.get("sufre", []),
        }
        if otros_nombres:
            uno["tambien"] = otros_nombres
        if personaje in rasgos:
            uno["rasgos"] = rasgos[personaje]
        if suya.get("cree"):
            uno["cree"] = [f"{secretos[s]}: {mentiras.decir_version(v, personaje)}" for s, v in suya["cree"].items()]
        gente.append(uno)
    return gente


def _lector(nucleo, ident):
    historia, lector = nucleo.historia, nucleo.lector[ident]
    estado = {
        "sabe": [historia.secretos[s] for s in lector["sabe"]],
        "hilos": [historia.hilos[hilo] for hilo in lector["hilos"]],
    }
    if lector.get("cree"):
        estado["cree"] = [f"{historia.secretos[s]}: {mentiras.decir_version(v)}" for s, v in lector["cree"].items()]
    if lector.get("mismos"):
        estado["mismos"] = [f"{sintaxis.con_y(nombres)} son la misma persona" for nombres in lector["mismos"]]
    return estado


def _reglas(nucleo, ident):
    """Lo que las reglas de la historia anuncian en ese momento."""
    if ident not in nucleo.cronologia:
        return []
    predicciones = nucleo.momentos[nucleo.cronologia.index(ident)]["predicciones"]
    posibles = nucleo.historia.posibles
    return [{"suceso": posibles.get(p["suceso"], p["suceso"]), "seguro": p["seguro"]} for p in predicciones]
