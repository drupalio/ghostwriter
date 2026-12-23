"""Señales entre libros: cuando uno cambia algo, se enteran los que lo usan."""

from __future__ import annotations

import re

from ghostwriter.saga.formato import ESCENA_SAGA


def clave_choque(aviso, rutas, titulos):
    """Un choque, sin los números que cambian al mover escenas o libros: es el mismo aunque cambie de escena.
    `rutas`: {número de libro: su archivo}."""
    ruta = lambda numero: rutas.get(int(numero), numero)
    texto = ESCENA_SAGA.sub(lambda m: ruta(m[1]), aviso.motivo)
    texto = re.sub(r"\blibro (\d+), «[^»]*»", lambda m: ruta(m[1]), texto)
    texto = re.sub(r"\blibro (\d+) y el (\d+)", lambda m: " ".join(sorted(map(ruta, m.groups()))), texto)
    return f"{aviso.clase}|{aviso.tipo}|{texto}"


def pulso(antes, libros, choques, leen, hora):
    """El estado nuevo y lo que hay que avisar.

    antes: el estado anterior (o None la primera vez, que no avisa de nada: es el punto de partida).
    libros: {archivo: huella de sus hechos}. choques: {clave}. leen: {archivo: {clave: valor}}.

    El estado guarda, de cada libro, lo que el escritor ya sabe que usa (`visto`), lo que usa ahora (`ultimo`) y, de lo
    que ha cambiado por culpa de otro y aún no ha mirado, qué libros lo cambiaron y cuándo (`origen`)."""
    if not antes:
        nuevo = _estado(libros, leen)
        nuevo["choques"] = {clave: {"por": [], "desde": None} for clave in choques}
        nuevo["visto"] = {libro: dict(lee) for libro, lee in leen.items()}
        return nuevo, []
    cambiados = [libro for libro in libros if antes["libros"].get(libro) not in (None, libros[libro])]
    nuevo, senales = _estado(libros, leen), []
    for clave in choques:
        nuevo["choques"][clave] = antes["choques"].get(clave) or {"por": cambiados, "desde": hora}
        if clave not in antes["choques"] and cambiados:
            senales.append({"tipo": "choque", "por": cambiados, "clave": clave})
    for libro, lee in leen.items():
        if libro not in antes["visto"]:  # un libro recién llegado empieza al día
            nuevo["visto"][libro] = dict(lee)
            continue
        buzon = _Buzon(libro, antes, cambiados, hora)
        for clave in {**buzon.conocia, **lee}:
            buzon.mirar(clave, lee.get(clave))
        nuevo["visto"][libro] = buzon.visto
        if buzon.origen:
            nuevo["origen"][libro] = buzon.origen
        senales += buzon.senales
    return nuevo, senales


def _estado(libros, leen):
    ultimo = {libro: dict(lee) for libro, lee in leen.items()}
    return {"libros": dict(libros), "choques": {}, "visto": {}, "ultimo": ultimo, "origen": {}}


class _Buzon:
    """Lo que ha cambiado de lo que usa un libro."""

    def __init__(self, libro, antes, cambiados, hora):
        self.libro, self.hora = libro, hora
        self.conocia, self.ultimo = antes["visto"][libro], antes["ultimo"].get(libro, {})
        self.origen = dict(antes["origen"].get(libro, {}))
        self.otros = [otro for otro in cambiados if otro != libro]
        self.el_mismo = libro in cambiados
        self.visto, self.senales = {}, []

    def mirar(self, clave, ahora):
        conocia, pendiente = self.conocia.get(clave), clave in self.origen
        ya_no_lo_usa = pendiente and ahora is None and self.el_mismo
        # si el propio libro empieza o deja de usarlo, no es noticia
        lo_cambia_otro = self.otros and not (self.el_mismo and (ahora is None or conocia is None))
        if ahora == conocia or ya_no_lo_usa:
            self.origen.pop(clave, None)
            conocia = ahora
        elif pendiente:
            if ahora != self.ultimo.get(clave) and self.otros:  # aún no lo ha mirado, y ha vuelto a cambiar
                self._avisar(clave, sorted({*self.origen[clave]["por"], *self.otros}))
        elif lo_cambia_otro:
            self._avisar(clave, self.otros)
        else:  # lo cambió el propio libro, o el escritor en la pantalla de la saga: ya lo sabe
            conocia = ahora
        if conocia is not None or clave in self.origen:
            self.visto[clave] = conocia

    def _avisar(self, clave, por):
        self.origen[clave] = {"por": por, "desde": self.hora}
        self.senales.append({"tipo": "cambio", "para": self.libro, "por": self.otros, "clave": clave})


def dar_por_visto(estado, libro, de=None):
    """El escritor ya lo ha mirado: lo de ahora pasa a ser lo que ese libro conoce. `de`: solo lo que viene de ese libro."""
    origen, visto = estado["origen"].get(libro, {}), estado["visto"].get(libro, {})
    for clave in [clave for clave, x in origen.items() if de is None or de in x["por"]]:
        del origen[clave]
        ahora = estado["ultimo"].get(libro, {}).get(clave)
        if ahora is None:
            visto.pop(clave, None)
        else:
            visto[clave] = ahora
    if not origen:
        estado["origen"].pop(libro, None)
    return estado
