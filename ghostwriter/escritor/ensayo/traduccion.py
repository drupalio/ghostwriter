"""El plan de un ensayo (un JSON), llevado al lenguaje .ghost."""

from __future__ import annotations

from ghostwriter.fuentes import cifras, notas
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.argumentos import TESIS
from ghostwriter.lenguaje.sintaxis import llano

MINIMO = 2  # notas por sección, si hay para todas


def _linea(texto, tope=400):
    return sintaxis.limpio(str(texto or ""))[:tope]


class Traduccion:
    """El plan en lenguaje .ghost, con lo que está mal en él dicho de forma que el modelo lo pueda corregir. Lo que el
    autor ya había declarado (fuentes, notas, tesis, ideas) se queda como estaba."""

    MARGEN = 0  # cuántas secciones puede haber de más o de menos sobre las que se piden

    def __init__(self, plan, idea, modelo, pedidas=None):
        """`pedidas`: cuántas secciones se pidieron, si se pidió un número."""
        self.plan = plan if isinstance(plan, dict) else {}
        self.suyo = lectura.leer(idea.ghost)  # lo que el autor ya tiene
        self.lista = (idea.material or {}).get("notas", [])
        self.errores = []
        self.dudas = []  # lo que estaría mejor de otra manera, pero no estropea el plan: lo decide el autor
        self.notas = dict.fromkeys(self.suyo.notas)  # las que tienen nombre
        self.nombres = {}  # puesto en la lista -> nombre de la nota
        self.ideas = {llano(suya.texto): nombre for nombre, suya in self.suyo.ideas.items()}
        self.puestas = set()  # las ideas que ya están en una sección
        self.apoyos = {}  # idea -> (los puestos de sus notas, su sección)
        self.de_notas, self.de_ideas, self.de_objeciones, self.de_secciones = [], [], [], []
        self.titulo = _linea(self.plan.get("titulo")) or self.suyo.titulo
        self.contestan = self._quien_contesta()  # {puesto de la sección: las objeciones que contesta}
        self._secciones(pedidas)
        self._objeciones()
        self._comprobar_ideas()
        self.cabecera = [
            f"# Plan del escritor local ({modelo}). Es tuyo: cámbialo cuando quieras y el escritor seguirá.",
            f"# idea: {_linea(idea.texto, 1000)}",
            f'historia "{self.titulo}"',
            *([f'tesis "{self._tesis()}"'] if self.suyo.genero.defiende else []),
            "",
        ]
        self.del_autor = [
            linea.strip()
            for linea in idea.ghost.splitlines()
            if linea.split()[:1] and linea.split()[0] in ("fuente", "nota", "idea", "objecion")
        ]

    @property
    def ghost(self):
        # las ideas van detrás de las notas, y todo delante de las secciones
        fichas = [*self.del_autor, *self.de_notas, "", *self.de_ideas, "", *self.de_objeciones]
        return "\n".join([*self.cabecera, *fichas, *self.de_secciones]).rstrip() + "\n"

    def _tesis(self):
        tesis = self.suyo.tesis or _linea(self.plan.get("tesis"))
        if len(tesis.split()) < 4:
            self.errores.append("Falta la tesis: una frase entera con lo que el texto defiende.")
        self._exigir_cifras(tesis, range(1, len(self.lista) + 1), "La tesis")
        return tesis or "?"

    def por_capitulos(self):
        """[(el título de su capítulo, la sección)]. Un ensayo no los tiene."""
        return [(None, seccion) for seccion in self.plan.get("secciones") or []]

    def _secciones(self, pedidas):
        secciones = self.por_capitulos()
        if not secciones:
            self.errores.append("El plan no tiene secciones.")
        if pedidas and secciones and abs(len(secciones) - pedidas) > self.MARGEN:
            self.errores.append(f"El plan tiene {len(secciones)} secciones y tienen que ser {pedidas}.")
        self.hay_de_sobra = len(self.lista) >= MINIMO * len(secciones)
        previo = None
        for n, (capitulo, seccion) in enumerate(secciones, 1):
            titulo = _linea(seccion.get("titulo"), 120) or f"Sección {n}"
            abre = [f'capitulo "{capitulo}"'] if capitulo and capitulo != previo else []
            self.de_secciones += ["", *abre, f'escena {n} "{titulo}"']
            previo = capitulo
            que_cuenta = _linea(seccion.get("que_cuenta"), 600)
            if que_cuenta:
                self.de_secciones.append(f"  # qué pasa: {que_cuenta}")
            ideas = [idea for idea in seccion.get("ideas") or [] if _linea(idea.get("idea"))]
            if not ideas:
                self.errores.append(f"La sección «{titulo}» no tiene ninguna idea.")
            usadas = [numero for idea in ideas for numero in self._numeros(idea, titulo)]
            self._exigir_cifras(que_cuenta, usadas, f"Lo que cuenta la sección «{titulo}»")
            if ideas and self.hay_de_sobra:
                self._exigir_notas(titulo, len(set(usadas)))
            for idea in ideas:
                self.de_secciones.append(f"  debe sostiene {self._idea(idea, titulo)}")
            self.de_secciones += [f"  debe contesta {nombre}" for nombre in self.contestan.get(n, ())]

    # Lo que le van a objetar, y qué sección lo contesta

    def _quien_contesta(self):
        """Las del autor van a la sección que más se les parece; las de la IA, a la que diga el plan."""
        cuantas, salida = len(self.por_capitulos()), {}
        for nombre, suya in self.suyo.objeciones.items() if cuantas else ():
            salida.setdefault(self._la_que_mas_se_parece(suya.texto), []).append(nombre)
        self.elegidas, nombres = {}, {*self.suyo.objeciones, TESIS}
        for una in self.plan.get("objeciones") or []:
            if una.get("contestar") and _linea(una.get("objecion")) and cuantas:
                nombre = notas.clave(una["objecion"], nombres, "objecion")
                nombres.add(nombre)
                self.elegidas[nombre] = una
                puesto = una.get("seccion")
                if not isinstance(puesto, int) or not 1 <= puesto <= cuantas:
                    puesto = self._la_que_mas_se_parece(una["objecion"])
                salida.setdefault(puesto, []).append(nombre)
        return salida

    def _la_que_mas_se_parece(self, texto):
        dichas = [" ".join([seccion.get("titulo") or "", seccion.get("que_cuenta") or "",
                            *(idea.get("idea") or "" for idea in seccion.get("ideas") or [])])
                  for _, seccion in self.por_capitulos()]  # fmt: skip
        suyas = citas.palabras(texto)
        return max(range(len(dichas)), key=lambda n: len(suyas & citas.palabras(dichas[n]))) + 1

    def _objeciones(self):
        for nombre, una in self.elegidas.items():
            contra = self.ideas.get(llano(_linea(una.get("contra")).rstrip(".")), TESIS)
            suyas = [self._nota(n) for n in una.get("notas") or [] if isinstance(n, int) and 1 <= n <= len(self.lista)]
            con = f" con {' '.join(suyas)}" if suyas else ""
            self.de_objeciones.append(f'objecion {nombre} a {contra} "{_linea(una["objecion"], 600)}"{con}')

    # Las ideas y sus notas

    def _exigir_notas(self, titulo, cuantas):
        """Sin ninguna, la sección se queda en palabras. Con pocas solo sale corta: que lo decida el autor."""
        if cuantas == 0:
            self.errores.append(f"La sección «{titulo}» no tiene ninguna nota: apoya sus ideas en las que te he dado.")
        elif cuantas < MINIMO:
            self.dudas.append(
                f"La sección «{titulo}» solo tiene una nota, y saldrá corta. Dale otra, aunque sea con otra idea, o júntala "
                "con la de al lado."
            )

    def _idea(self, idea, titulo):
        """El nombre de la idea. Si es nueva, se declara."""
        texto, numeros = _linea(idea["idea"]).rstrip("."), self._numeros(idea, titulo)
        if len(texto.split()) < 4:
            self.errores.append(f"La idea «{texto}» es un tema, no una afirmación: di qué pasa con eso.")
        self._exigir_cifras(texto, numeros, f"La idea «{texto}»")
        nombre = self.ideas.get(llano(texto))
        if nombre in self.puestas:
            self.errores.append(f"La idea «{texto}» está en dos secciones: déjala en una.")
        elif numeros and nombre not in self.suyo.ideas:
            self._exigir_que_no_repita(texto, set(numeros), titulo)
        if nombre is None:
            nombre = self.ideas[llano(texto)] = notas.clave(texto, {*self.ideas.values(), *self.notas}, "idea")
            apoyo = f"con {' '.join(map(self._nota, numeros))}" if numeros else "propia"
            self.de_ideas.append(f'idea {nombre} "{texto}" {apoyo}')
        self.puestas.add(nombre)
        return nombre

    def _exigir_que_no_repita(self, texto, numeros, titulo):
        """Dos secciones con las mismas pruebas acaban diciendo lo mismo. Si no hay notas para todas, qué remedio."""
        for otra, (suyos, donde) in self.apoyos.items():
            if donde != titulo and numeros <= suyos and self.hay_de_sobra:
                self.dudas.append(
                    f"La idea «{texto}» se apoya en lo mismo que «{otra}», de otra sección: dirán lo mismo. Dale otras "
                    "notas o cámbiala por otra idea."
                )
                break
        self.apoyos[texto] = (numeros, titulo)

    def _numeros(self, idea, titulo):
        numeros = [n for n in dict.fromkeys(idea.get("notas") or []) if isinstance(n, int)]
        buenos = [n for n in numeros if 1 <= n <= len(self.lista)]
        for n in numeros:
            error = f"La nota {n}, de la sección «{titulo}», no existe: van de la 1 a la {len(self.lista)}."
            if n not in buenos and error not in self.errores:
                self.errores.append(error)
        return buenos

    def _nota(self, numero):
        """El nombre de una nota de la lista. Si aún no lo tiene, se declara."""
        nota = self.lista[numero - 1]
        if numero not in self.nombres:
            del_autor = (n for n, suya in self.suyo.notas.items() if suya.texto == nota["texto"])
            nombre = next(del_autor, None)
            if nombre is None:
                nombre = notas.nombre(nota["fuente"], self.notas)
                self.de_notas.append(notas.linea(nombre, nota))
                self.notas[nombre] = None
            self.nombres[numero] = nombre
        return self.nombres[numero]

    def _exigir_cifras(self, texto, numeros, que):
        """Una cifra del plan que no está en sus notas se la ha inventado el modelo."""
        hay = frozenset().union(*(cifras.valores_de(self.lista[n - 1]["texto"]) for n in numeros))
        for cifra in cifras.en(texto):
            if (cifra.es_dato or cifra.es_fecha) and not cifra.valores & hay:
                self.errores.append(f"{que} dice «{cifra.escrita}», y no está en sus notas: quítalo o pon la nota.")

    def _comprobar_ideas(self):
        for nombre, suya in self.suyo.ideas.items():
            if nombre not in self.puestas:
                self.errores.append(f"Falta una idea del autor, con sus mismas palabras: «{suya.texto}».")
        sin_notas = sum(linea.endswith(" propia") for linea in self.de_ideas)
        if self.lista and sin_notas > max(1, len(self.de_ideas) // 2):
            self.errores.append(
                f"{sin_notas} de {len(self.de_ideas)} ideas no tienen notas: apoya más ideas en las notas que te he dado."
            )
