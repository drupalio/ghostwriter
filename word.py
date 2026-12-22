"""Lee un Word (.docx) como capítulos de texto, sin librerías externas.

Los capítulos salen de los títulos con estilo (Título 1, Heading 2…). Si no hay ninguno, de las líneas
de separación (***), y si tampoco, de líneas como «Capítulo IV», igual que al importar un .txt.
"""
from __future__ import annotations
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SEPARADOR = re.compile(r"\s*(#|[⁂❦§]|[*∗✱✳~·•]( ?[*∗✱✳~·•])+|[-–—]{3,})\s*")  # #, ***, * * *, ⁂, ~~~, ---


def _estilos(z):
    """styleId -> nivel de título (0 = Title, 1 = Heading 1…) para los estilos de título."""
    try:
        raiz = ElementTree.fromstring(z.read("word/styles.xml"))
    except KeyError:
        return {}
    niveles = {}
    for s in raiz.iter(W + "style"):
        ident = s.get(W + "styleId", "")
        nombre = (s.find(W + "name").get(W + "val") if s.find(W + "name") is not None else "").lower()
        nivel = s.find(f"{W}pPr/{W}outlineLvl")
        if nombre in ("title", "título", "titulo"):
            niveles[ident] = 0
        elif nivel is not None and nivel.get(W + "val", "9").isdigit() and int(nivel.get(W + "val")) < 9:
            niveles[ident] = int(nivel.get(W + "val")) + 1
        elif m := re.fullmatch(r"(heading|título|titulo|überschrift|titre)\s*(\d)", nombre):
            niveles[ident] = int(m[2])
    return niveles


def _activo(r, propiedad):
    e = r.find(f"{W}rPr/{W}{propiedad}")
    return e is not None and e.get(W + "val", "true") not in ("0", "false", "none")


def _tamano(p):
    """El tamaño de letra mayor del párrafo, en medios puntos, o None."""
    t = [int(s.get(W + "val")) for s in p.iter(W + "sz") if (s.get(W + "val") or "").isdigit()]
    return max(t) if t else None


def _texto(p):
    """El párrafo con *cursiva* y **negrita**. Lo borrado con control de cambios no cuenta."""
    trozos = []
    for r in p.iter(W + "r"):
        if any(r in d.iter(W + "r") for d in p.iter(W + "del")):
            continue
        t = ""
        for x in r:
            if x.tag == W + "t":
                t += x.text or ""
            elif x.tag == W + "tab":
                t += " "
            elif x.tag in (W + "br", W + "cr") and x.get(W + "type") != "page":
                t += "\n"
            elif x.tag == W + "noBreakHyphen":
                t += "-"
        if not t:
            continue
        marca = "**" if _activo(r, "b") else ""
        marca += "*" if _activo(r, "i") else ""
        if trozos and trozos[-1][0] == marca:  # Word parte el texto en tramos sin motivo: se juntan
            trozos[-1] = (marca, trozos[-1][1] + t)
        else:
            trozos.append((marca, t))
    salida = ""
    for marca, t in trozos:  # las marcas no pueden abrazar espacios: «* hola*» no es cursiva
        if marca and t.strip():
            izq, der = t[:len(t) - len(t.lstrip())], t[len(t.rstrip()):]
            salida += f"{izq}{marca}{t.strip()}{marca[::-1]}{der}"
        else:
            salida += t
    return salida


def _titulos_a_mano(parrafos, tamanos):
    """Sin estilos de título, muchos escriben el capítulo en negrita o con letra más grande."""
    cuerpo = max(set(t for t in tamanos if t), key=tamanos.count, default=None)
    corto = lambda t: len(t) < 120 and "\n" not in t and not re.search(r"[.,;:]\**$", t)
    candidatos = {}
    for i, ((_, t), tam) in enumerate(zip(parrafos, tamanos)):
        grande = cuerpo and tam and tam > cuerpo
        negrita = re.fullmatch(r"\*\*[^*].*[^*]\*\*|\*\*\*.+\*\*\*", t) is not None
        if corto(t) and (grande or negrita):
            candidatos[i] = -(tam or 0) if grande else 0
    tamanos_t = sorted(set(candidatos.values()))  # el más grande, primero
    nivel = {v: n for n, v in enumerate(tamanos_t, 1)}
    salida = [(nivel[candidatos[i]] if i in candidatos else None, t) for i, (_, t) in enumerate(parrafos)]
    if salida and salida[0][0] == 1 and sum(n == 1 for n, _ in salida) == 1 and len(candidatos) > 1:
        salida[0] = (0, salida[0][1])  # el único con la letra más grande, al principio, es el título del libro
    return salida if sum(1 for n, _ in salida if n) > 1 else parrafos


def leer(ruta):
    """(título, [(título del capítulo, [párrafos])], hay_titulos)."""
    try:
        with zipfile.ZipFile(ruta) as z:
            niveles = _estilos(z)
            cuerpo = ElementTree.fromstring(z.read("word/document.xml")).find(W + "body")
            try:
                propio = ElementTree.fromstring(z.read("docProps/core.xml"))
                titulo = next((e.text for e in propio if e.tag.endswith("}title") and e.text), None)
            except KeyError:
                titulo = None
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        raise ValueError(f"no puedo leer {Path(ruta).name}: ¿es un Word (.docx) y está cerrado?") from None
    parrafos, crudos = [], []
    for p in cuerpo.iter(W + "p"):
        estilo = p.find(f"{W}pPr/{W}pStyle")
        nivel = niveles.get(estilo.get(W + "val")) if estilo is not None else None
        propio = p.find(f"{W}pPr/{W}outlineLvl")
        if nivel is None and propio is not None and propio.get(W + "val", "9").isdigit() and int(propio.get(W + "val")) < 9:
            nivel = int(propio.get(W + "val")) + 1
        texto = _texto(p).strip()
        if texto:
            parrafos.append((nivel, texto))
            crudos.append(_tamano(p))
    if not any(n for n, _ in parrafos):
        parrafos = _titulos_a_mano(parrafos, crudos)
    if parrafos and parrafos[0][0] == 0:
        titulo = re.sub(r"\*+", "", parrafos.pop(0)[1]).strip()
    titulo = titulo or Path(ruta).stem
    usados = sorted({n for n, _ in parrafos if n})
    if usados:  # el nivel de título más alto que se repite marca los capítulos
        corte = next((n for n in usados if sum(x == n for x, _ in parrafos) > 1), usados[0])
        capitulos, actual = [], None
        for n, t in parrafos:
            if n and n <= corte:
                actual = (re.sub(r"\*+", "", t).strip(), [])
                capitulos.append(actual)
            elif actual is None:
                continue  # dedicatoria, índice…: lo que va antes del primer capítulo
            elif n:
                actual[1].append(re.sub(r"\*+", "", t).strip())  # un subtítulo queda como párrafo
            else:
                actual[1].append(t)
        return titulo, [c for c in capitulos if c[1]], True
    if any(SEPARADOR.fullmatch(t) for _, t in parrafos):
        capitulos, actual = [], []
        for _, t in parrafos:
            if SEPARADOR.fullmatch(t):
                if actual:
                    capitulos.append(actual)
                actual = []
            else:
                actual.append(t)
        capitulos.append(actual)
        capitulos = [c for c in capitulos if c]
        if len(capitulos) > 1:
            return titulo, [(f"Escena {i}", c) for i, c in enumerate(capitulos, 1)], True
    return titulo, [("", [t for _, t in parrafos])], False
