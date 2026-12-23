"""Quién lleva qué, quién está herido y quién ha muerto al empezar cada escena."""

from __future__ import annotations

from ghostwriter.lenguaje.vocabulario import DE_OBJETO
from ghostwriter.nucleo import lugares


def seguir(nucleo):
    """Objetos y cuerpos en orden cronológico. Lo que no encaja se pregunta."""
    mundo = _Mundo(nucleo)
    por_escena = {}
    for suceso in nucleo.historia.sucesos:
        por_escena.setdefault(suceso[3].escena, []).append(suceso)
    for ident in nucleo.cronologia:
        mundo.apuntar_situacion(ident)
        for verbo, args, porque, hecho in por_escena.get(ident, []):
            if verbo in DE_OBJETO:
                mundo.objeto(ident, verbo, args, porque, hecho)
            elif verbo in ("muere", "sufre", "sana"):
                mundo.cuerpo(ident, verbo, args, hecho)


class _Mundo:
    """Dónde está cada objeto y cómo está cada cuerpo, según avanza la historia."""

    def __init__(self, nucleo):
        self.nucleo, self.historia = nucleo, nucleo.historia
        # objeto -> ("persona" | "lugar" | "destruido", quién o dónde, desde qué escena) o None si no se sabe
        self.donde_esta = {objeto: (*de, None) if de else None for objeto, de in self.historia.objetos.items()}
        self.sufre = {personaje: {} for personaje in self.historia.personajes}  # por persona, no por nombre
        self.muerto = {}
        self.estreno = self._primera_vez()

    def _primera_vez(self):
        """objeto -> el hecho en el que sale por primera vez en el libro."""
        estreno = {}
        for verbo, args, _, hecho in self.historia.sucesos:
            if verbo in DE_OBJETO:
                estreno.setdefault(_quien_y_que(verbo, args)[1], hecho)
        return estreno

    def apuntar_situacion(self, ident):
        for personaje in self.historia.personajes:
            persona = self.nucleo.uno[personaje]
            self.nucleo.situacion[ident][personaje].update(
                {
                    "lleva": [o for o, x in self.donde_esta.items() if x and self._lo_tiene(x, personaje)],
                    "sufre": list(self.sufre[persona]),
                    "muerto": self.muerto.get(persona),
                }
            )

    def _lo_tiene(self, sitio, personaje):
        return sitio[0] == "persona" and self.nucleo.es(sitio[1], personaje)

    def cuerpo(self, ident, verbo, args, hecho):
        personaje = args[0]
        persona = self.nucleo.uno[personaje]
        if verbo == "muere":
            self.muerto.setdefault(persona, ident)
        elif verbo == "sufre":
            self.sufre[persona][args[1]] = ident
        elif self.sufre[persona].pop(args[1], None) is None:
            self.nucleo.preguntar(
                f"{personaje} se recupera de «{args[1]}» en la escena {ident}, pero no consta que lo sufriera", hecho
            )

    def objeto(self, ident, verbo, args, porque, hecho):
        quien, objeto = _quien_y_que(verbo, args)
        falla = self._que_falla(ident, verbo, quien, objeto, hecho)
        if falla and not porque:
            accion = {"muestra": "sale", "destruye": "se destruye"}.get(verbo)
            que_pasa = f"«{objeto}» {accion}" if accion else f"{quien} {verbo} «{objeto}»"
            self.nucleo.preguntar(f"{que_pasa} en la escena {ident}, pero {falla}", hecho)
        self._mover(ident, verbo, args, quien, objeto)

    def _que_falla(self, ident, verbo, quien, objeto, hecho):
        """Por qué no puede ser que el objeto esté aquí, o None."""
        escena = self.historia.escenas[ident]
        clase, donde, desde = self.donde_esta[objeto] or (None, None, None)
        cuando = f" (escena {desde})" if desde else ""
        if clase == "destruido":
            return f"ya no existe{cuando}"
        if quien and clase == "persona" and not self.nucleo.es(donde, quien):
            # Se le puede coger a quien está delante
            if verbo != "coge" or not any(self.nucleo.es(donde, p) for p in escena.presentes):
                return f"lo tiene {donde}{cuando}"
        elif quien and clase == "lugar" and escena.lugar:
            aqui = escena.lugar[0]
            if not (lugares.dentro(self.nucleo, aqui, donde) or lugares.dentro(self.nucleo, donde, aqui)):
                return f"está en {donde}{cuando}"
        if verbo == "usa" and self.estreno[objeto] is hecho:
            return "es la primera vez que sale en el libro"
        return None

    def _mover(self, ident, verbo, args, quien, objeto):
        if verbo in ("coge", "usa"):
            self.donde_esta[objeto] = ("persona", quien, ident)
        elif verbo == "da":
            self.donde_esta[objeto] = ("persona", args[3], ident)
        elif verbo == "deja":
            lugar = self.historia.escenas[ident].lugar
            sitio = args[3] if len(args) > 3 else lugar and lugar[0]
            self.donde_esta[objeto] = ("lugar", sitio, ident) if sitio else None
        elif verbo == "destruye":
            self.donde_esta[objeto] = ("destruido", None, ident)


def _quien_y_que(verbo, args):
    """(personaje o None, objeto) de un suceso con un objeto."""
    return tuple(args[:2]) if DE_OBJETO[verbo] else (None, args[0])
