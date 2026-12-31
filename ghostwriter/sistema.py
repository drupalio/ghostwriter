"""Lo que cambia de un sistema a otro: Mac, Windows y Linux. Nadie más pregunta en cuál estamos para estas cosas."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

MAC, WINDOWS = sys.platform == "darwin", os.name == "nt"
# La app instalada lleva dentro su Python y sus archivos (empaquetar/ghostwriter.spec).
INSTALADA = getattr(sys, "frozen", False)
RAIZ = Path(__file__).resolve().parents[1]  # donde están las guías, el ejemplo y el validador, instalada o no

# Para `subprocess`: en Windows, cada programa que llama una app sin terminal abre una ventana negra. Git se llama mucho.
SIN_VENTANA = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


def documentos():
    """La carpeta Documentos de quien escribe, aunque la haya movido (OneDrive lo hace) o se llame de otra manera."""
    if WINDOWS:
        return _documentos_de_windows()
    if not MAC:
        return _documentos_de_linux()
    return Path.home() / "Documents"


def _documentos_de_windows():
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        ) as carpetas:
            return Path(os.path.expandvars(winreg.QueryValueEx(carpetas, "Personal")[0]))
    except OSError:
        return Path.home() / "Documents"


def _documentos_de_linux():
    """La que dice ~/.config/user-dirs.dirs: XDG_DOCUMENTS_DIR="$HOME/Documentos"."""
    ajustes = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "user-dirs.dirs"
    lineas = ajustes.read_text(encoding="utf-8").splitlines() if ajustes.is_file() else []
    for linea in lineas:
        nombre, _, valor = linea.partition("=")
        if nombre.strip() == "XDG_DOCUMENTS_DIR":
            return Path(valor.strip().strip('"').replace("$HOME", str(Path.home())))
    return Path.home() / "Documents"


def memoria():
    """Los GB de memoria del equipo, o None si no se sabe. De ellos depende qué modelo de IA cabe."""
    if WINDOWS:
        import ctypes

        class Estado(ctypes.Structure):
            _fields_ = [("largo", ctypes.c_ulong), ("carga", ctypes.c_ulong)]
            _fields_ += [(nombre, ctypes.c_ulonglong) for nombre in ("total", "libre", *"abcde")]

        estado = Estado(largo=ctypes.sizeof(Estado))
        return estado.total / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)) else None
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30
    except (ValueError, OSError):
        return None


def registro():
    """El archivo donde la app instalada apunta sus errores, que no tiene terminal en la que decirlos."""
    if MAC:
        return Path.home() / "Library" / "Logs" / "Ghostwriter.log"
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Ghostwriter" / "Ghostwriter.log"
    estado = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(estado) / "ghostwriter" / "ghostwriter.log"


def abrir(que):
    """Abre un archivo con el programa que tenga puesto el equipo."""
    if WINDOWS:
        os.startfile(que)
    else:
        subprocess.Popen(["open" if MAC else "xdg-open", str(que)])


def avisar(texto):
    """Una ventana con un error, para cuando todavía no hay página donde decirlo."""
    if MAC:
        dicho = texto.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.run(["osascript", "-e", f'display alert "Ghostwriter" message "{dicho}" as critical'], check=False)
    elif WINDOWS:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, texto, "Ghostwriter", 0x10)  # con el icono de error
    elif shutil.which("zenity"):
        subprocess.run(["zenity", "--error", "--title=Ghostwriter", f"--text={texto}"], check=False)
    else:
        print(texto, file=sys.stderr)


def sin_lo_del_paquete():
    """Que los programas del equipo usen sus propias bibliotecas. La app instalada en Linux pone delante las suyas, y con
    ellas git o el navegador pueden no arrancar."""
    antes = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if INSTALADA:
        os.environ.pop("LD_LIBRARY_PATH", None)
    if antes:
        os.environ["LD_LIBRARY_PATH"] = antes
