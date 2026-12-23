"""Versiones de cada historia, borradores aparte y copia fuera de la máquina, con git por debajo.

Cada historia tiene su propio repositorio git «desnudo» en .ghostwriter/versiones/<historia>.git. Git nunca toca
la carpeta de las historias: Ghostwriter guarda cada versión con órdenes de bajo nivel (hash-object y
update-index sobre un índice provisional, write-tree, commit-tree, update-ref) y escribe él mismo los archivos al
volver a una versión o cambiar de borrador. Así, git solo guarda; quien escribe en tus archivos es Ghostwriter.

- Una versión es un commit de la rama del borrador en el que estás («principal» o un borrador aparte).
- Las versiones automáticas llevan en el cuerpo del mensaje la línea «Ghostwriter: automatica».
- La copia a una carpeta (iCloud Drive, un disco, Dropbox…) deja un .bundle por historia, con todas las versiones
  y borradores, y una copia legible de los textos. La copia a un repositorio (GitHub…) sube las ramas de cada
  historia como <historia>/<borrador>.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

PRINCIPAL = "principal"
AUTOMATICA = "Ghostwriter: automatica"
CADA = 30 * 60  # una versión automática, como mucho, cada media hora de trabajo
AVISO_DIAS = 3  # sin copia desde hace más días, la app avisa
CARPETA_COPIA = "Ghostwriter"  # dentro de la carpeta de copia elegida
CERO = "0" * 40


class ErrorVersiones(ValueError):
    """Un error que se puede contar a quien escribe."""


# -- git

_GIT = None


def git_exe():
    """La ruta de git, o None. GHOSTWRITER_GIT la cambia (para las pruebas)."""
    return os.environ.get("GHOSTWRITER_GIT") or shutil.which("git")


def sin_git():
    """None si git funciona; si no, por qué no (en palabras para quien escribe)."""
    global _GIT
    if _GIT is not None and _GIT[0] == git_exe():
        return _GIT[1]
    exe, motivo = git_exe(), None
    if not exe:
        motivo = "Para guardar versiones hace falta git, y no está en este equipo."
    elif sys.platform == "darwin" and exe == "/usr/bin/git":
        # /usr/bin/git es un atajo de macOS: sin las herramientas de desarrollo abre un instalador en vez de funcionar
        r = subprocess.run(["xcode-select", "-p"], capture_output=True, text=True)
        if r.returncode != 0 or not Path(r.stdout.strip()).is_dir():
            motivo = "Para guardar versiones hace falta git, que viene con las herramientas de desarrollo de Apple."
    if motivo is None:
        try:
            subprocess.run([exe, "--version"], capture_output=True, timeout=20, check=True)
        except (OSError, subprocess.SubprocessError):
            motivo = "Para guardar versiones hace falta git, y el de este equipo no responde."
    _GIT = (exe, motivo)
    return motivo


class Git:
    """Órdenes de git sobre un repositorio desnudo, sin hooks, firmas, paginador ni preguntas por la terminal."""

    def __init__(self, gitdir):
        self.dir = Path(gitdir)

    def __call__(self, *args, entrada=None, indice=None, red=False, tiempo=60):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_DIR=str(self.dir), GIT_TERMINAL_PROMPT="0", LC_ALL="C",
                   GIT_AUTHOR_NAME="Ghostwriter", GIT_AUTHOR_EMAIL="ghostwriter@localhost",
                   GIT_COMMITTER_NAME="Ghostwriter", GIT_COMMITTER_EMAIL="ghostwriter@localhost")
        if indice:
            env["GIT_INDEX_FILE"] = str(indice)
        if red:  # que falle enseguida en vez de quedarse esperando una contraseña
            env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=20"
        orden = [git_exe(), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
                 "-c", "core.quotePath=false", "-c", "gc.auto=0", *args]
        try:
            r = subprocess.run(orden, input=entrada, capture_output=True, env=env, timeout=tiempo)
        except subprocess.TimeoutExpired:
            raise ErrorVersiones("git tarda demasiado en responder") from None
        if r.returncode != 0:
            raise ErrorVersiones((r.stderr or r.stdout).decode("utf-8", "replace").strip() or f"git {args[0]} falló")
        return r.stdout

    def texto(self, *args, **k):
        return self(*args, **k).decode("utf-8").strip()


def _codificar(nombre):
    """novela/triaca.ghost → novela__triaca: un nombre de archivo y de rama sin barras."""
    return nombre[:-len(".ghost")].replace("/", "__") if nombre.endswith(".ghost") else nombre.replace("/", "__")


def _decodificar(cod):
    return cod.replace("__", "/") + ".ghost"


def nombre_rama(titulo):
    """El nombre de rama de un borrador: su título con _ en vez de espacios."""
    t = " ".join(str(titulo).split())
    if not t:
        raise ErrorVersiones("el borrador necesita un nombre")
    if len(t) > 60:
        raise ErrorVersiones("el nombre del borrador es demasiado largo (60 letras como mucho)")
    if re.search(r"[/\\~^:?*\[\]@{}]|\.\.|^[.-]|\.$|\.lock$|_", t) or any(ord(c) < 32 for c in t):
        raise ErrorVersiones("el nombre del borrador solo puede llevar letras, números, espacios, puntos, comas y guiones")
    if t.replace(" ", "_").lower() in (PRINCIPAL, "head"):
        raise ErrorVersiones("ese nombre lo usa Ghostwriter; elige otro")
    return t.replace(" ", "_")


def titulo_rama(rama):
    return "Principal" if rama == PRINCIPAL else rama.replace("_", " ")


def _hora(ts):
    return datetime.fromtimestamp(ts).isoformat(timespec="minutes")


# -- comparar


def _frases(texto):
    """El texto en frases (y párrafos), para comparar frase a frase."""
    out = []
    for parrafo in re.split(r"\n\s*\n", texto):
        p = " ".join(parrafo.split())
        if not p:
            continue
        cortes = [m.end() for m in re.finditer(r"[.!?…][»”\"')]*\s+", p + " ")]
        a = 0
        for c in cortes:
            if p[a:c].strip():
                out.append(p[a:c].strip())
            a = c
        if p[a:].strip():
            out.append(p[a:].strip())
        out.append("¶")
    return out[:-1] if out and out[-1] == "¶" else out


def _anotaciones(texto):
    import anotaciones
    return [" ".join(m.split()) for m in anotaciones.EN_FRASE.findall(texto)] + \
           [" ".join(m.split()) for m in anotaciones.DE_ESCENA.findall(texto)]


def _diferencias(a, b, contexto=1):
    """[(signo, frase)] con «=», «-», «+» y «…» para lo igual que se salta."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            iguales = a[i1:i2]
            if len(iguales) > 2 * contexto + 1:
                cabeza = iguales[:contexto] if out else []
                cola = iguales[-contexto:] if i2 < len(a) else []
                out += [("=", f) for f in cabeza] + [("…", "")] + [("=", f) for f in cola]
            else:
                out += [("=", f) for f in iguales]
        else:
            out += [("-", f) for f in a[i1:i2]] + [("+", f) for f in b[j1:j2]]
    return [x for x in out if x != ("=", "¶")]


def _escenas(contenido, nombre):
    """[(id, título, texto con anotaciones)] de un contenido {ruta: bytes} de la historia."""
    import extraer
    ghost = contenido.get(nombre, b"").decode("utf-8", "replace")
    titulos = dict(re.findall(r'(?m)^\s*escena\s+(\S+)\s+"([^"]*)"', ghost))
    m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', ghost)
    md_ruta = (Path(nombre).parent / m[1]).as_posix() if m else None
    md = contenido.get(md_ruta, b"").decode("utf-8", "replace") if md_ruta else ""
    if not md:  # sin manuscrito: las escenas son las del .ghost
        return [(i, t, "") for i, t in titulos.items()], ghost
    return [(i, titulos.get(i, f"Escena {i}"), md[a:b]) for i, a, b in extraer.tramos(md)], ghost


def comparar_contenidos(viejo, nuevo, nombre):
    """Qué cambia de `viejo` a `nuevo` ({ruta: bytes}): escena a escena, frase a frase, y las fichas."""
    import anotaciones
    ea, ga = _escenas(viejo, nombre)
    eb, gb = _escenas(nuevo, nombre)
    clave = lambda e: e[1].strip().lower()
    pares = []
    sm = difflib.SequenceMatcher(None, [clave(e) for e in ea], [clave(e) for e in eb], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ("equal", "replace"):
            n = min(i2 - i1, j2 - j1)
            pares += [(ea[i1 + k], eb[j1 + k]) for k in range(n)]
            pares += [(e, None) for e in ea[i1 + n:i2]] + [(None, e) for e in eb[j1 + n:j2]]
        else:
            pares += [(e, None) for e in ea[i1:i2]] + [(None, e) for e in eb[j1:j2]]
    escenas = []
    for a, b in pares:
        ref = b or a
        fa = _frases(anotaciones.limpiar(a[2])) if a else []
        fb = _frases(anotaciones.limpiar(b[2])) if b else []
        na, nb = _anotaciones(a[2]) if a else [], _anotaciones(b[2]) if b else []
        mas = [x for x in nb if x not in na]
        menos = [x for x in na if x not in nb]
        frases = _diferencias(fa, fb)
        cambiada = any(s in "+-" for s, _ in frases) or mas or menos or (a and b and a[1] != b[1])
        estado = "nueva" if not a else "quitada" if not b else "cambiada" if cambiada else "igual"
        e = {"id": ref[0], "titulo": ref[1], "estado": estado,
             "mas": sum(s == "+" and f != "¶" for s, f in frases), "menos": sum(s == "-" and f != "¶" for s, f in frases),
             "anotaciones": {"mas": mas, "menos": menos}}
        if a and b and a[1] != b[1]:
            e["antes"] = a[1]
        if estado != "igual":
            e["frases"] = [list(x) for x in frases if x[1] != "¶" or x[0] != "="]
        escenas.append(e)
    fichas = []
    for s_, f in _diferencias(ga.splitlines(), gb.splitlines(), 0):
        if s_ == "…" or s_ == "=" or re.match(r"\s*escena\s", f):  # las escenas ya salen arriba
            if fichas and fichas[-1][0] != "…":
                fichas.append(["…", ""])
        else:
            fichas.append([s_, f])
    while fichas and fichas[-1][0] == "…":
        fichas.pop()
    otros = sorted(r for r in set(viejo) | set(nuevo)
                   if viejo.get(r) != nuevo.get(r) and r != nombre and not r.endswith(".md"))
    cuenta = {k: sum(e["estado"] == k for e in escenas) for k in ("cambiada", "nueva", "quitada")}
    partes = [f"{n} {k if n == 1 else k + 's'}" for k, n in cuenta.items() if n]
    if fichas:
        partes.append("cambios en fichas y reglas")
    return {"escenas": escenas, "fichas": fichas, "otros": otros,
            "resumen": (", ".join(partes) or "Sin cambios").capitalize()}


# -- versiones


class Versiones:
    """Versiones, borradores y copias de las historias de una carpeta."""

    def __init__(self, carpeta, reloj=time.time):
        self.carpeta = Path(carpeta).resolve()
        self.reloj = reloj
        self.cerrojo = threading.RLock()
        self.copiando = set()

    # rutas y archivos

    def _dir(self, nombre):
        return self.carpeta / ".ghostwriter" / "versiones" / (_codificar(nombre) + ".git")

    def _git(self, nombre, crear=True):
        if sin_git():
            raise ErrorVersiones(sin_git())
        d = self._dir(nombre)
        git = Git(d)
        if not (d / "HEAD").is_file():
            if not crear:
                return None
            d.mkdir(parents=True, exist_ok=True)
            git("init", "--bare", "-q")
            git("symbolic-ref", "HEAD", f"refs/heads/{PRINCIPAL}")
        return git

    def _dentro(self, ruta):
        """La ruta relativa (con /) si `ruta` está dentro de la carpeta; si no, None."""
        try:
            return Path(ruta).resolve().relative_to(self.carpeta).as_posix()
        except ValueError:
            return None

    def archivos(self, nombre):
        """Lo que forma la historia: el .ghost, su texto, el Word del que sale y las imágenes que usa."""
        ruta = self.carpeta / nombre
        if not ruta.is_file():
            raise ErrorVersiones(f"no encuentro {nombre}")
        ghost = ruta.read_text(encoding="utf-8")
        salida = [nombre]
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"(?:\s+desde\s+"([^"]+)")?', ghost)
        if m:
            for x in m.groups():
                r = self._dentro(ruta.parent / x) if x else None
                if r and (self.carpeta / r).is_file() and r not in salida:
                    salida.append(r)
            md = self.carpeta / salida[1] if len(salida) > 1 and salida[1].endswith(".md") else None
            if md:
                for img in re.findall(r"!\[[^\]]*\]\(\s*<?(imagenes/[^)\s>]+)", md.read_text(encoding="utf-8")):
                    r = f"imagenes/{Path(img).name}"
                    if (self.carpeta / r).is_file() and r not in salida:
                        salida.append(r)
        return salida

    def _foto(self, nombre):
        return {r: (self.carpeta / r).read_bytes() for r in self.archivos(nombre)}

    # lectura de git

    def _rama(self, git):
        return git.texto("symbolic-ref", "--short", "HEAD")

    def _punta(self, git, rama=None):
        """El último commit de la rama (la actual si no se dice). Una rama vacía o rara no es la actual: None."""
        rama = self._rama(git) if rama is None else str(rama)
        if not rama or rama.startswith("-"):
            return None
        try:
            git("check-ref-format", f"refs/heads/{rama}")  # nada de «principal~1» ni «HEAD^»: solo nombres de borrador
            return git.texto("rev-parse", "--verify", "-q", f"refs/heads/{rama}^{{commit}}")
        except ErrorVersiones:
            return None

    def _arbol(self, git, rev):
        """{ruta: sha} de una versión."""
        salida = {}
        for linea in git("ls-tree", "-r", "-z", rev).split(b"\0"):
            if linea:
                info, ruta = linea.split(b"\t", 1)
                salida[ruta.decode("utf-8")] = info.split()[2].decode()
        return salida

    def _contenido(self, git, rev):
        return {r: git("cat-file", "blob", sha) for r, sha in self._arbol(git, rev).items()}

    def _hash(self, git, datos):
        algoritmo = getattr(self, "_formato", None)
        if not algoritmo:
            try:
                algoritmo = git.texto("rev-parse", "--show-object-format")
            except ErrorVersiones:  # un git anterior a 2.29 solo conoce sha1
                algoritmo = "sha1"
            self._formato = algoritmo
        return hashlib.new(algoritmo, b"blob %d\0" % len(datos) + datos).hexdigest()

    def _hay_cambios(self, git, nombre):
        punta = self._punta(git)
        if not punta:
            return True
        arbol = self._arbol(git, punta)
        foto = self._foto(nombre)
        return set(foto) != set(arbol) or any(self._hash(git, d) != arbol[r] for r, d in foto.items())

    # escritura en git

    def _guardar(self, git, nombre, mensaje, automatica=False, siempre=False, padres=(), rama=None, foto=None):
        """Una versión con los archivos de ahora en la rama (la actual si no se dice). None si no hay cambios."""
        rama = rama or self._rama(git)
        punta = self._punta(git, rama)
        foto = self._foto(nombre) if foto is None else foto
        indice = git.dir / "ghostwriter-indice"
        indice.unlink(missing_ok=True)
        try:
            lineas = []
            for r, datos in sorted(foto.items()):
                sha = git.texto("hash-object", "-w", "--stdin", entrada=datos)
                lineas.append(f"100644 {sha}\t{r}")
            git("update-index", "--index-info", entrada=("\n".join(lineas) + "\n").encode("utf-8"), indice=indice)
            arbol = git.texto("write-tree", indice=indice)
        finally:
            indice.unlink(missing_ok=True)
        if punta and not siempre and git.texto("rev-parse", f"{punta}^{{tree}}") == arbol:
            return None
        cuerpo = mensaje + (f"\n\n{AUTOMATICA}" if automatica else "")
        args = ["commit-tree", arbol, "-F", "-"]
        for p in ([punta] if punta else []) + list(padres):
            args += ["-p", p]
        nuevo = git.texto(*args, entrada=cuerpo.encode("utf-8"))
        git("update-ref", f"refs/heads/{rama}", nuevo, punta or CERO)
        return nuevo

    def _escribir(self, contenido):
        """Pone en la carpeta los archivos de una versión. Las imágenes son de todas las historias: solo se
        escriben si faltan."""
        escritos = []
        for r, datos in contenido.items():
            destino = (self.carpeta / r).resolve()
            if self._dentro(destino) != r or r.startswith(".ghostwriter/"):
                raise ErrorVersiones(f"la versión trae una ruta que no es de la carpeta: {r}")
            if r.startswith("imagenes/") and destino.exists():
                continue
            if destino.is_file() and destino.read_bytes() == datos:
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            provisional = destino.with_name(f".{destino.name}.tmp")
            provisional.write_bytes(datos)
            provisional.replace(destino)
            escritos.append(r)
        return escritos

    # lo que usa la app

    def lista(self, nombre, rama=None):
        """Las versiones del borrador, de la más nueva a la más vieja; las automáticas que repiten lo mismo que
        la siguiente no salen."""
        git = self._git(nombre, crear=False)
        if not git or not self._punta(git, rama):
            return []
        salida = git("log", "--first-parent", "-z", "--format=%H%x1f%ct%x1f%T%x1f%B",
                     f"refs/heads/{rama or self._rama(git)}").decode("utf-8")
        versiones = []
        for registro in salida.split("\0"):
            if not registro.strip():
                continue
            sha, ct, arbol, mensaje = registro.split("\x1f", 3)
            auto = AUTOMATICA in mensaje
            titulo = mensaje.replace(AUTOMATICA, "").strip().splitlines()[0] if mensaje.strip() else ""
            versiones.append({"id": sha, "titulo": titulo or "Versión", "cuando": _hora(int(ct)),
                              "ts": int(ct), "automatica": auto, "arbol": arbol})
        visibles = []
        for i, v in enumerate(versiones):
            mas_nueva = versiones[i - 1] if i else None
            if v["automatica"] and mas_nueva and mas_nueva["arbol"] == v["arbol"]:
                continue
            visibles.append(v)
        return visibles

    def estado(self, nombre):
        motivo = sin_git()
        if motivo:
            return {"git": motivo, "versiones": [], "borradores": [], "borrador": PRINCIPAL, "cambios": False}
        with self.cerrojo:
            git = self._git(nombre, crear=False)
            if not git:
                return {"git": None, "versiones": [], "borradores": [{"id": PRINCIPAL, "titulo": "Principal"}],
                        "borrador": PRINCIPAL, "titulo_borrador": "Principal", "cambios": True}
            rama = self._rama(git)
            ramas = git.texto("for-each-ref", "--format=%(refname:short)", "refs/heads/").splitlines()
            orden = [PRINCIPAL] + sorted(r for r in ramas if r != PRINCIPAL)
            return {"git": None, "versiones": self.lista(nombre),
                    "borradores": [{"id": r, "titulo": titulo_rama(r)} for r in orden if r in ramas or r == rama],
                    "borrador": rama, "titulo_borrador": titulo_rama(rama), "cambios": self._hay_cambios(git, nombre)}

    def borrador_actual(self, nombre):
        """El borrador en el que estás, leído sin llamar a git (va en cada respuesta de la app)."""
        try:
            cabeza = (self._dir(nombre) / "HEAD").read_text(encoding="utf-8").strip()
        except OSError:
            return PRINCIPAL
        return cabeza[len("ref: refs/heads/"):] if cabeza.startswith("ref: refs/heads/") else PRINCIPAL

    def guardar_version(self, nombre, titulo):
        titulo = " ".join(str(titulo or "").split())
        if not titulo:
            raise ErrorVersiones("la versión necesita un nombre")
        if len(titulo) > 80:
            raise ErrorVersiones("el nombre de la versión es demasiado largo (80 letras como mucho)")
        with self.cerrojo:
            git = self._git(nombre)
            return self._guardar(git, nombre, titulo, siempre=True)

    def automatica(self, nombre):
        """Tras guardar: una versión automática si la última tiene más de media hora. Devuelve el sha o None."""
        if sin_git():
            return None
        with self.cerrojo:
            git = self._git(nombre)
            punta = self._punta(git)
            if punta and self.reloj() - int(git.texto("log", "-1", "--format=%ct", punta)) < CADA:
                return None
            return self._guardar(git, nombre, "Automática", automatica=True)

    def contenido(self, nombre, rev):
        """{ruta: bytes} de una versión, o de lo que hay ahora («ahora»)."""
        if rev == "ahora":
            return self._foto(nombre)
        with self.cerrojo:
            git = self._git(nombre, crear=False)
            if not git or not re.fullmatch(r"[0-9a-f]{40,64}", rev or ""):
                raise ErrorVersiones("no encuentro esa versión")
            return self._contenido(git, rev)

    def comparar(self, nombre, viejo, nuevo="ahora"):
        return comparar_contenidos(self.contenido(nombre, viejo), self.contenido(nombre, nuevo), nombre)

    def _titulo(self, git, rev):
        return git.texto("log", "-1", "--format=%s", rev)

    def volver(self, nombre, rev):
        """Pone los archivos como estaban en esa versión. Antes guarda lo de ahora como versión."""
        with self.cerrojo:
            git = self._git(nombre)
            viejo = self.contenido(nombre, rev)
            titulo = self._titulo(git, rev)
            if viejo == {r: d for r, d in self._foto(nombre).items() if r in viejo}:
                raise ErrorVersiones("lo que tienes ahora ya es igual que esa versión")
            self._guardar(git, nombre, f"Antes de volver a «{titulo}»", automatica=True)
            escritos = self._escribir(viejo)
            self._guardar(git, nombre, f"Vuelta a «{titulo}»", siempre=True)
            return escritos

    # borradores

    def crear_borrador(self, nombre, titulo):
        rama = nombre_rama(titulo)
        with self.cerrojo:
            git = self._git(nombre)
            if self._punta(git, rama):
                raise ErrorVersiones(f"ya hay un borrador «{titulo_rama(rama)}»")
            actual = self._rama(git)
            self._guardar(git, nombre, f"Antes de abrir el borrador «{titulo_rama(rama)}»", automatica=True)
            git("update-ref", f"refs/heads/{rama}", self._punta(git, actual), CERO)
            git("symbolic-ref", "HEAD", f"refs/heads/{rama}")
            return rama

    def cambiar_borrador(self, nombre, rama):
        with self.cerrojo:
            git = self._git(nombre)
            actual = self._rama(git)
            if rama == actual:
                return []
            punta = self._punta(git, rama)
            if not punta:
                raise ErrorVersiones("no encuentro ese borrador")
            self._guardar(git, nombre, f"Antes de pasar a «{titulo_rama(rama)}»", automatica=True)
            escritos = self._escribir(self._contenido(git, punta))
            git("symbolic-ref", "HEAD", f"refs/heads/{rama}")
            return escritos

    def quedarse(self, nombre):
        """El borrador en el que estás pasa a ser el principal; el principal de antes queda en su historia."""
        with self.cerrojo:
            git = self._git(nombre)
            rama = self._rama(git)
            if rama == PRINCIPAL:
                raise ErrorVersiones("ya estás en el principal")
            self._guardar(git, nombre, "Antes de quedarse con este borrador", automatica=True)
            punta = self._punta(git, rama)
            foto = self._contenido(git, punta)
            self._guardar(git, nombre, f"Se queda el borrador «{titulo_rama(rama)}»", siempre=True,
                          padres=[punta], rama=PRINCIPAL, foto=foto)
            git("symbolic-ref", "HEAD", f"refs/heads/{PRINCIPAL}")
            git("update-ref", "-d", f"refs/heads/{rama}", punta)
            return rama

    def borrar_borrador(self, nombre, rama):
        with self.cerrojo:
            git = self._git(nombre)
            if rama == PRINCIPAL:
                raise ErrorVersiones("el principal no se puede borrar")
            if rama == self._rama(git):
                raise ErrorVersiones("estás en ese borrador: pasa antes a otro")
            punta = self._punta(git, rama)
            if not punta:
                raise ErrorVersiones("no encuentro ese borrador")
            git("update-ref", "-d", f"refs/heads/{rama}", punta)

    # copia fuera de la máquina

    def _config_ruta(self):
        return self.carpeta / ".ghostwriter" / "copia.json"

    def config(self):
        try:
            c = json.loads(self._config_ruta().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            c = {}
        return {"carpeta": c.get("carpeta"), "remoto": c.get("remoto"), "ultima": c.get("ultima") or {}}

    def _guardar_config(self, c):
        ruta = self._config_ruta()
        ruta.parent.mkdir(parents=True, exist_ok=True)
        provisional = ruta.with_name(".copia.json.tmp")
        provisional.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
        provisional.replace(ruta)

    def configurar(self, carpeta=None, remoto=None):
        """Elige dónde se copian las versiones: una carpeta (fuera de la de las historias) y/o un repositorio."""
        with self.cerrojo:
            c = self.config()
            if carpeta is not None:
                carpeta = str(carpeta).strip()
                if carpeta:
                    p = Path(os.path.expanduser(carpeta)).resolve()
                    if not p.is_dir():
                        raise ErrorVersiones(f"no encuentro la carpeta {carpeta}")
                    base = p / CARPETA_COPIA
                    if any(x == self.carpeta or self.carpeta in x.parents for x in (p, base.resolve())):
                        raise ErrorVersiones("elige una carpeta fuera de la de tus historias")
                    if not os.access(p, os.W_OK):
                        raise ErrorVersiones(f"no puedo escribir en {carpeta}")
                    c["carpeta"] = str(p)
                else:
                    c["carpeta"] = None
            if remoto is not None:
                remoto = str(remoto).strip()
                if remoto and (remoto.startswith("-") or any(ch.isspace() for ch in remoto)):
                    raise ErrorVersiones("esa dirección de repositorio no es válida")
                c["remoto"] = remoto or None
            self._guardar_config(c)
            return c

    def copiar(self, nombre):
        """Copia todas las versiones y borradores de la historia a los destinos elegidos. La copia en sí va sin el
        cerrojo: git admite leer mientras se guarda otra versión, y así subir a internet no hace esperar al guardar."""
        with self.cerrojo:
            c = self.config()
            if not c["carpeta"] and not c["remoto"]:
                raise ErrorVersiones("aún no has elegido dónde copiar")
            git = self._git(nombre)
            if not self._punta(git) or self._hay_cambios(git, nombre):
                self._guardar(git, nombre, "Automática", automatica=True)
        errores = []
        if c["carpeta"]:
            try:
                self._copiar_a_carpeta(git, nombre, Path(c["carpeta"]))
            except (OSError, ErrorVersiones) as e:
                errores.append(f"en la carpeta: {e}")
        if c["remoto"]:
            try:
                git("push", "--prune", "-q", c["remoto"], f"refs/heads/*:refs/heads/{_codificar(nombre)}/*",
                    red=True, tiempo=120)
            except ErrorVersiones as e:
                errores.append(f"en el repositorio: {_explicar_push(str(e))}")
        with self.cerrojo:
            c = self.config()
            previa = c["ultima"].get(nombre, {})
            c["ultima"][nombre] = {"cuando": previa.get("cuando") if errores else _hora(self.reloj()),
                                   "ts": previa.get("ts") if errores else int(self.reloj()),
                                   "error": "; ".join(errores) or None}
            self._guardar_config(c)
        if errores:
            raise ErrorVersiones("No se pudo copiar " + "; ".join(errores))
        return c["ultima"][nombre]

    def _copiar_a_carpeta(self, git, nombre, destino):
        if not destino.is_dir():
            raise ErrorVersiones(f"no encuentro {destino} (¿está conectado el disco?)")
        base = destino / CARPETA_COPIA
        base.mkdir(exist_ok=True)
        cod = _codificar(nombre)
        provisional = base / f".{cod}.bundle.tmp"
        provisional.unlink(missing_ok=True)
        git("bundle", "create", "-q", str(provisional), "--branches", tiempo=300)
        provisional.replace(base / f"{cod}.versiones.bundle")
        for r, datos in self._contenido(git, self._punta(git)).items():
            sitio = base / "textos" / r
            sitio.parent.mkdir(parents=True, exist_ok=True)
            p = sitio.with_name(f".{sitio.name}.tmp")
            p.write_bytes(datos)
            p.replace(sitio)
        (base / "LEEME.txt").write_text(LEEME, encoding="utf-8")

    def copiar_luego(self, nombre, al_acabar=None):
        """Copia en segundo plano, si hay dónde; nunca hace esperar a quien escribe."""
        c = self.config()
        if (not c["carpeta"] and not c["remoto"]) or nombre in self.copiando or sin_git():
            return False
        self.copiando.add(nombre)

        def trabajar():
            try:
                self.copiar(nombre)
            except (OSError, ErrorVersiones):
                pass  # queda anotado en copia.json y la app lo avisa
            finally:
                self.copiando.discard(nombre)
                if al_acabar:
                    al_acabar()
        threading.Thread(target=trabajar, daemon=True).start()
        return True

    def aviso(self, nombre):
        """None si la copia va bien; si no, {"nivel", "texto"} para la cabecera de la app."""
        if sin_git():
            return None
        c = self.config()
        u = c["ultima"].get(nombre) or {}
        if not c["carpeta"] and not c["remoto"]:
            return {"nivel": "sin", "texto": "Sin copia: tus versiones solo están en este equipo"}
        if u.get("error"):
            return {"nivel": "error", "texto": f"La última copia falló: {u['error']}"}
        if not u.get("ts"):
            return {"nivel": "sin", "texto": "Aún no se ha hecho ninguna copia de esta historia"}
        dias = (self.reloj() - u["ts"]) / 86400
        if dias > AVISO_DIAS:
            git = self._git(nombre, crear=False)
            punta = self._punta(git) if git else None
            if punta and int(git.texto("log", "-1", "--format=%ct", punta)) > u["ts"]:
                return {"nivel": "vieja", "texto": f"La última copia es de hace {int(dias)} días"}
        return None

    def estado_copia(self, nombre):
        c = self.config()
        u = c["ultima"].get(nombre) or {}
        return {"carpeta": c["carpeta"], "remoto": c["remoto"], "cuando": u.get("cuando"), "error": u.get("error"),
                "copiando": nombre in self.copiando, "aviso": self.aviso(nombre), "lugares": lugares()}

    # recuperar

    def recuperables(self, origen):
        """Las historias que hay en una copia: una carpeta con .versiones.bundle o un repositorio."""
        origen = str(origen or "").strip()
        if not origen:
            raise ErrorVersiones("di de dónde recuperar")
        if sin_git():
            raise ErrorVersiones(sin_git())
        p = Path(os.path.expanduser(origen))
        if not p.is_dir() and (origen.startswith(("/", "~", ".")) or ":" not in origen):
            raise ErrorVersiones(f"no encuentro la carpeta {origen} (¿está conectado el disco?)")
        if p.is_dir() and not _es_repositorio(p):
            sitios = [p / CARPETA_COPIA, p]
            cods = sorted({b.name[:-len(".versiones.bundle")] for s in sitios if s.is_dir()
                           for b in s.glob("*.versiones.bundle")})
        else:
            if origen.startswith("-") or any(ch.isspace() for ch in origen):
                raise ErrorVersiones("esa dirección no es válida")
            with tempfile.TemporaryDirectory() as t:
                Git(t)("init", "--bare", "-q")
                salida = Git(t).texto("ls-remote", "--heads", origen, red=True, tiempo=60)
            cods = sorted({linea.split("\t")[1][len("refs/heads/"):].split("/")[0]
                           for linea in salida.splitlines() if "/" in linea.split("\t")[1][len("refs/heads/"):]})
        return [{"historia": _decodificar(c), "existe": (self.carpeta / _decodificar(c)).exists()} for c in cods]

    def recuperar(self, origen, nombre):
        """Trae una historia de una copia, con todas sus versiones y borradores. No pisa nada que ya exista."""
        origen = str(origen or "").strip()
        if (self.carpeta / nombre).exists():
            raise ErrorVersiones(f"ya tienes {nombre}: cámbiale el nombre o muévela antes de recuperar la copia")
        if self._dentro(self.carpeta / nombre) != nombre or not nombre.endswith(".ghost"):
            raise ErrorVersiones("ese nombre de historia no es válido")
        with self.cerrojo:
            d = self._dir(nombre)
            if (d / "HEAD").is_file():
                raise ErrorVersiones(f"ya hay versiones de {nombre} en este equipo")
            git = self._git(nombre)
            try:
                cod = _codificar(nombre)
                p = Path(os.path.expanduser(origen))
                bundle = next((s / f"{cod}.versiones.bundle" for s in (p / CARPETA_COPIA, p)
                               if (s / f"{cod}.versiones.bundle").is_file()), None) \
                    if p.is_dir() and not _es_repositorio(p) else None
                if bundle:
                    git("fetch", "-q", str(bundle), "refs/heads/*:refs/heads/*", tiempo=300)
                else:
                    git("fetch", "-q", origen, f"refs/heads/{cod}/*:refs/heads/*", red=True, tiempo=300)
                if not self._punta(git, PRINCIPAL):
                    otra = git.texto("for-each-ref", "--count=1", "--format=%(refname:short)", "refs/heads/")
                    if not otra:
                        raise ErrorVersiones("la copia no tiene versiones de esa historia")
                    git("symbolic-ref", "HEAD", f"refs/heads/{otra}")
                contenido = self._contenido(git, self._punta(git))
                for r in contenido:
                    if self._dentro(self.carpeta / r) != r or r.startswith(".ghostwriter/"):
                        raise ErrorVersiones(f"la copia trae una ruta que no es de la carpeta: {r}")
                    if (self.carpeta / r).exists() and not r.startswith("imagenes/"):
                        raise ErrorVersiones(f"ya tienes {r}: cámbiale el nombre o muévelo antes de recuperar la copia")
                if nombre not in contenido:
                    raise ErrorVersiones("la copia no tiene el .ghost de esa historia")
                return self._escribir(contenido)
            except Exception:
                shutil.rmtree(d, ignore_errors=True)
                raise


def _es_repositorio(p):
    """¿Es esta carpeta un repositorio git (desnudo o no), en vez de una carpeta de copia?"""
    return (p / "HEAD").is_file() and (p / "objects").is_dir() or (p / ".git").exists()


def _explicar_push(error):
    e = error.lower()
    if "rejected" in e or "non-fast-forward" in e or "fetch first" in e:
        return "el repositorio tiene versiones que no están aquí (¿de otro equipo?)"
    if "could not read username" in e or "authentication" in e or "permission denied" in e or "403" in e:
        return "el repositorio no me deja entrar: comprueba que tienes acceso desde este equipo"
    if "not found" in e or "does not appear to be a git repository" in e:
        return "no encuentro ese repositorio"
    if "could not resolve host" in e or "timed out" in e or "unable to access" in e:
        return "no hay conexión con el repositorio"
    return error.splitlines()[-1] if error else "error desconocido"


def lugares():
    """Sitios probables para la copia: iCloud Drive, Dropbox, Google Drive, OneDrive y discos externos."""
    casa = Path.home()
    salida = []
    icloud = casa / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    if icloud.is_dir():
        salida.append({"nombre": "iCloud Drive", "ruta": str(icloud)})
    nube = casa / "Library" / "CloudStorage"
    if nube.is_dir():
        for d in sorted(nube.iterdir()):
            if d.is_dir() and not d.name.startswith("."):
                n = d.name.split("-")[0]
                salida.append({"nombre": {"GoogleDrive": "Google Drive"}.get(n, n), "ruta": str(d)})
    if (casa / "Dropbox").is_dir() and not any(s["nombre"] == "Dropbox" for s in salida):
        salida.append({"nombre": "Dropbox", "ruta": str(casa / "Dropbox")})
    volumenes = Path("/Volumes")
    if sys.platform == "darwin" and volumenes.is_dir():
        for v in sorted(volumenes.iterdir()):
            try:
                if v.is_dir() and os.path.ismount(v) and v.resolve() != Path("/") and os.access(v, os.W_OK):
                    salida.append({"nombre": f"Disco «{v.name}»", "ruta": str(v)})
            except OSError:
                pass
    return salida


LEEME = """Copia de seguridad de Ghostwriter
=================================

- textos/: la última versión de cada historia (.ghost y su texto .md). Se abren con cualquier editor de texto.
- *.versiones.bundle: todas las versiones y borradores de cada historia.

Para recuperar una historia en otro equipo: en Ghostwriter, Archivo → Recuperar una copia, y elige esta carpeta.

Sin Ghostwriter, con git:  git clone <historia>.versiones.bundle <carpeta>
"""
