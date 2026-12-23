"""Lo que la pregunta deja ver antes de consultar nada: se le da al modelo ya mirado, porque no siempre mira lo que toca."""

from __future__ import annotations

import re

from ghostwriter.grafo import para_ia
from ghostwriter.ia.asistente import menciones, reconocer, saber, textos
from ghostwriter.ia.asistente.textos import TOPE_ENTRADA
from ghostwriter.lenguaje import sintaxis

# De qué tipo es la pregunta. Se busca en la pregunta en minúsculas y sin tildes.
MENTIRAS = re.compile(r"\b(mient|minti|menti|engan|verdad|fals|version|cree\b|creen\b|creia|creyo)")
MUERTE = re.compile(r"\b(muer|muri|mata|fallec)")
CAMBIO = re.compile(r"\b(releer|cambi|si no|si nunca|hubiera|hubiese|muriera|muriese)")
SE_LLAMA = re.compile(r"\b(llama|llamaba|nombre|nombra)")
LIBROS = re.compile(r"\blibros?\b")
ORDEN_LIBROS = re.compile(r"\b(antes|despues|primer\w*|orden|epoca|cuando|ano|anos|cuantos)\b")
QUIEN_SABE = re.compile(r"\bquien(es)?\b.*\b(sab|conoc|enter)")
PORQUE = re.compile(r"\b(por qu[eé]|c[oó]mo|motivo|raz[oó]n)\b", re.I)  # esta, en la pregunta tal cual


class Pistas:
    """`anotar(texto)` recibe cada cosa que se mira, para contárselo a quien pregunta."""

    def __init__(self, pregunta, novela, consultas, anotar):
        self.pregunta, self.llano = pregunta, sintaxis.llano(pregunta)
        self.novela, self.consultas, self.anotar = novela, consultas, anotar
        self.leidas = []  # las escenas cuyo texto ya va en las pistas
        nombra = [
            trozo["ir"] for fila in menciones.trozos(novela, pregunta) for trozo in fila if isinstance(trozo, dict)
        ]
        nombra = list(dict.fromkeys([*nombra, *reconocer.en_minusculas(novela, pregunta)]))
        gente = [ident for ident in nombra if ident.startswith("personaje:")]
        self.escenas = [ident.partition(":")[2] for ident in nombra if ident.startswith("escena:")]
        self.familia = reconocer.parientes(novela, pregunta, gente)
        self.gente = [*gente, *self.familia][:3]
        self.trata = reconocer.de_que_trata(novela, pregunta, self.familia)
        muerte = saber.su_muerte(novela, self.gente) if MUERTE.search(self.llano) else None
        # «si no muriera»: importa lo que cambia con esa escena, no todo lo que hizo antes
        self.muerte, self.sin_muerte = (None, muerte) if CAMBIO.search(self.llano) else (muerte, None)

    def texto(self):
        """Lo que se le dice al modelo antes de la pregunta; vacío si el grafo no dice nada."""
        partes = []
        for pista in (
            self._familia,
            self._orden_de_los_libros,
            self._vistas,
            self._quien_sabe,
            self._tocayos,
            self._como_se_llaman,
            self._muerte,
            self._mentiras,
            self._porque,
        ):
            partes += pista()
        if not partes:
            return ""
        return (
            "Esto es lo que dice el grafo de lo que nombra la pregunta. Si no basta, consulta más.\n\n"
            + "\n\n".join(partes)
            + "\n\n"
        )

    # Cada pista devuelve los párrafos que añade

    def _familia(self):
        return [
            f"En la pregunta, «{palabra}» es {self.novela.nombre(ident)}." for ident, palabra in self.familia.items()
        ]

    def _orden_de_los_libros(self):
        epocas = self.novela.epocas
        if len(epocas) < 2 or not (LIBROS.search(self.llano) and ORDEN_LIBROS.search(self.llano)):
            return []
        self.anotar("Mira cuándo pasa cada libro")
        libros = [
            f"- Libro {self.novela.nombre(f'libro:{numero}')}: {para_ia.decir_epoca(epocas[numero]).lower()}"
            for numero in self.novela.libros_por_epoca()
        ]
        return [
            f"La saga tiene {len(self.novela.libros)} libros. Por cuándo pasan, del más antiguo al más reciente:\n"
            + "\n".join(libros)
            + "\nSe leen por su número."
        ]

    def _que_ver(self):
        """[(vista, de qué)]: la relación entre los personajes que nombra, o la ficha si solo hay uno; lo que cambia
        sin una muerte; las escenas; los secretos u objetos de los que trata y un pariente."""
        parejas = [f"{uno}|{otro}" for n, uno in enumerate(self.gente) for otro in self.gente[n + 1 :]]
        ver = [("relacion", pareja) for pareja in parejas] or [("ficha", ident) for ident in self.gente]
        if self.sin_muerte:
            tipo = "escena" if self.sin_muerte in self.novela.escenas else "trasfondo"
            ver.append(("impacto", f"{tipo}:{self.sin_muerte}"))
        ver += [("escena", escena) for escena in self.escenas[:3]]
        ver += [("ficha", ident) for ident in self.trata]
        return ver + [("ficha", ident) for ident in self.familia if ("ficha", ident) not in ver][:1]

    def _vistas(self):
        partes = []
        for vista, de in self._que_ver():
            self.anotar(self._decir_vista(vista, de))
            datos = self.consultas.vista(vista, de)
            partes.append(textos.recortar(para_ia.a_ia(datos), TOPE_ENTRADA))
            if vista == "impacto":
                self._dar_por_vistas(partes[-1])
            for bloque in datos["bloques"]:  # ahí ya dice qué cambió en cada escena y por qué
                if bloque["h"] == "Lo que sienten y cómo cambia":
                    self._dar_por_vistas(para_ia.a_ia({"titulo": "", "bloques": [bloque]}))
        return partes

    def _dar_por_vistas(self, texto):
        self.consultas.miradas |= set(menciones.citadas(self.novela, texto))

    def _decir_vista(self, vista, de):
        if vista == "relacion":
            return "Mira la relación entre " + sintaxis.con_y(map(self.novela.nombre, de.split("|")))
        if vista == "impacto":
            return f"Mira qué depende de {menciones.decir_escenas(self.novela, [de.partition(':')[2]])}"
        return self.consultas.contar("ver", {"que": f"escena:{de}" if vista == "escena" else de})

    def _quien_sabe(self):
        secretos = [ident for ident in self.trata if ident.startswith("secreto:")]
        if not secretos or not QUIEN_SABE.search(self.llano):
            return []
        escena = self.escenas[0] if self.escenas else None
        return [saber.quien_sabe(self.novela, secretos[0], escena, "despues de" in self.llano)]

    def _tocayos(self):
        """El modelo mezcla a los que se llaman igual si nadie se lo dice."""
        partes = []
        for ident in self.gente:
            iguales, pila = reconocer.tocayos(self.novela, ident), reconocer.pila(self.novela, ident)
            if len(iguales) > 1:
                self.anotar(f"Distingue a los que se llaman {pila}")
                partes.append(
                    f"Ojo: {pila} es el nombre de {len(iguales)} personas distintas, y no hay que mezclarlas:\n"
                    + "\n".join(self._cual_es(otro, pila) for otro in iguales)
                )
            elif iguales and pila in self.novela.dudosos:
                partes.append(
                    f"No está claro si {pila} es la misma persona en todos los libros, y el escritor no lo ha "
                    f"dicho todavía. {self.novela.dudosos[pila]}."
                )
        return partes

    def _cual_es(self, ident, pila):
        por_nombre = self.novela.nombrados.get(self.novela.nodos[ident]["clave"], {})
        libros = sorted({libro for suyos in por_nombre.values() for libro in suyos})
        escena, frase = reconocer.frase_con(self.novela, ident, pila)
        return (
            f"- {pila}, {'del libro' if len(libros) == 1 else 'de los libros'} {sintaxis.con_y(map(str, libros))}."
            + (f" Así sale por primera vez: «{frase.rstrip('.')}»." if escena else "")
        )

    def _como_se_llaman(self):
        """La primera vez que el texto usa cada uno de sus nombres: quién lo dice se ve en esa escena."""
        if not SE_LLAMA.search(self.llano):
            return []
        partes = []
        for ident in self.gente:
            clave, *otros = self.novela.nombres(ident)
            frases = []
            for nombre in dict.fromkeys([*otros, clave]):
                escena, frase = reconocer.frase_con(self.novela, ident, nombre)
                if escena:
                    donde = menciones.decir_escenas(self.novela, [escena])
                    frases.append(f"- La primera vez que el texto dice «{nombre}» es en {donde}: «{frase}»")
                    self.leidas = self.leidas or [escena]
            if frases:
                self.anotar(f"Busca dónde se dice su nombre: {menciones.decir_escenas(self.novela, self.leidas)}")
                partes.append(
                    f"Cómo se le nombra ({self.novela.nombre(ident)}):\n"
                    + "\n".join(frases)
                    + "\n\n"
                    + self.consultas.resumen(self.leidas[0])
                )
        return partes

    def _muerte(self):
        """La última vez que sale, si nadie cuenta su muerte en una escena, y dónde muere."""
        if not self.muerte:
            return []
        en_escena = self.muerte in self.novela.escenas
        ultima = [] if en_escena else saber.donde_salen(self.novela, self.gente[:1])[-1:]
        return self._leer([*ultima, self.muerte])

    def _mentiras(self):
        suyas = saber.mentiras(self.novela, self.gente) if MENTIRAS.search(self.llano) else []
        if not suyas:
            return []
        self.consultas.miradas |= {
            mentira["escena"] for mentira in suyas if mentira.get("escena")
        } & self.novela.escenas
        self.anotar("Mira quién cuenta algo que no es verdad")
        return [saber.contar_mentiras(self.novela, suyas)]

    def _porque(self):
        if self.muerte or not PORQUE.search(self.pregunta):
            return []
        donde = saber.donde_se_cuenta(self.novela, self.trata, self.gente)
        return self._leer(donde) if donde else []

    def _leer(self, escenas):
        self.leidas = escenas
        self.anotar("Lee " + menciones.decir_escenas(self.novela, escenas))
        return [self.consultas.resumen(escena) for escena in escenas]
