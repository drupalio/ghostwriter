"""Las herramientas con las que el modelo mira la novela."""

from __future__ import annotations

import json

from ghostwriter.grafo import para_ia
from ghostwriter.grafo.elementos import CAPAS, ErrorGrafo
from ghostwriter.ia.asistente import menciones, textos
from ghostwriter.ia.asistente.textos import CLASES, FRASES, HERRAMIENTAS, PRUEBAN, SOLO_HISTORIA, TOPE_RESULTADO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.saga import referencias

DE_CADA_UNO = {"lleva": "lleva", "sufre": "sufre", "sabe": "sabe", "cree": "no sabe la verdad y cree"}


class Consultas:
    """Cada herramienta es un método con su mismo nombre, y devuelve texto. Ninguna cambia nada."""

    def __init__(self, novela):
        self.novela, self.taller = novela, novela.taller
        self.miradas = set()  # las escenas que ya se han mirado: de esas, el modelo puede hablar
        self.campos, self.herramientas = {}, []
        for nombre, descripcion, campos, obligados in HERRAMIENTAS:
            if novela.es_saga and nombre in SOLO_HISTORIA:
                continue
            self.campos[nombre] = campos, obligados
            parametros = {"type": "object", "properties": campos, "required": obligados}
            funcion = {"name": nombre, "description": descripcion, "parameters": parametros}
            self.herramientas.append({"type": "function", "function": funcion})

    def consultar(self, nombre, args):
        """Una consulta del modelo. Los errores vuelven como texto: que los lea y corrija."""
        if nombre not in self.campos:
            return f"No existe la herramienta «{nombre}». Las que hay: {', '.join(self.campos)}."
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except ValueError:
                return "Error: los argumentos no son JSON."
        campos, obligados = self.campos[nombre]
        dados = args.items() if isinstance(args, dict) else ()
        args = {campo: _limpio(valor) for campo, valor in dados if campo in campos and valor not in (None, "")}
        faltan = [campo for campo in obligados if not args.get(campo)]
        if faltan:
            return f"Error: a «{nombre}» le falta «{faltan[0]}»."
        try:
            with self.taller.turno:
                texto = getattr(self, nombre)(**args)
        except (ErrorGhost, ErrorGrafo, KeyError, ValueError, TypeError, OSError) as e:
            return f"Error: {e}"
        if nombre in PRUEBAN:
            self.miradas |= set(menciones.citadas(self.novela, texto))
        return textos.recortar(texto, TOPE_RESULTADO)

    def contar(self, nombre, args):
        """Lo que consulta el modelo, dicho para el escritor."""
        que = next((_limpio(valor) for valor in args.values() if valor), "") if isinstance(args, dict) else ""
        cosa = self._llamar(nombre, que)
        return {
            "ver": f"Mira {cosa}",
            "leer": f"Lee {cosa}",
            "buscar": f"Busca «{que}»",
            "impacto": f"Mira qué depende de {cosa}",
            "avisos": "Mira los avisos",
            "estado": f"Mira cómo está todo al empezar {cosa}",
            "cambios": "Mira qué ha cambiado desde la última versión",
        }.get(nombre, nombre)[:120]

    def _llamar(self, herramienta, que):
        if herramienta in ("leer", "estado"):
            ident = f"escena:{menciones.como_escena(self.novela, que)}"
        else:
            ident = menciones.identificador(self.novela, que)
        tipo, _, clave = ident.partition(":")
        if clave in self.novela.escenas:
            return menciones.decir_escenas(self.novela, [clave])
        if tipo == "capa" and clave in CAPAS:
            return f"la capa «{CAPAS[clave]}»"
        if ident in self.novela.nodos and tipo != "historia":
            es_ficha = tipo not in FRASES and herramienta != "impacto"
            return ("la ficha de " if es_ficha else "") + menciones.llamar(self.novela, ident)
        return f"«{que}»" if que and que != "historia" else "la historia entera"

    # Lo que usa también el programa, para dar las cosas ya miradas

    def vista(self, vista, args=None):
        """Una vista del grafo, en datos."""
        pedido = {"archivo": self.novela.archivo, "vista": vista, "args": args, "mundo": self.novela.mundo}
        with self.taller.turno:
            datos = self.taller.grafos.ver(pedido)
        if vista == "escena":
            self.miradas.add(args)
        return datos

    def resumen(self, escena):
        """Lo que pasa en una escena y su texto."""
        with self.taller.turno:
            datos = self.vista("escena", escena)
            bloques = [bloque for bloque in datos["bloques"] if bloque["h"] in ("La escena", "Qué pasa", "Avisos")]
            vista = para_ia.a_ia({**datos, "enlaces": [], "bloques": bloques})
            try:
                return vista + "\nTexto:\n" + textos.recortar(self.leer(escena), 1800)
            except ErrorGhost:  # aún no está escrita
                return vista

    # Las herramientas

    def ver(self, que):
        return para_ia.a_ia(self.vista(*para_ia.destino(menciones.identificador(self.novela, que))))

    def buscar(self, nombre):
        hallados = self.taller.grafos.buscar({"archivo": self.novela.archivo, "q": nombre, "mundo": self.novela.mundo})
        lineas = [f"{self.novela.nombre(nodo['id'])} ({nodo['tipo']}) [{nodo['id']}]" for nodo in hallados]
        return "\n".join(lineas) or "Nada con ese nombre."

    def impacto(self, que):
        ident = menciones.identificador(self.novela, que).removeprefix("impacto:")
        return para_ia.a_ia(self.vista("impacto", ident))

    def cambios(self):
        return para_ia.a_ia(self.vista("revisar"))

    def leer(self, escena):
        escena = menciones.como_escena(self.novela, escena)
        sintaxis.conocido(escena, self.novela.escenas, "escena")
        archivo, en_su_libro = self.novela.archivo, escena
        if self.novela.es_saga:
            libro, en_su_libro = referencias.de_escena(escena)
            archivo = self.novela.libros[libro]["archivo"]
        manuscrito = self.taller.biblioteca.todo(self.taller.carpeta.ruta(archivo))[2]
        prosa = dict(partes.partir(anotaciones.limpiar(manuscrito))).get(en_su_libro) or ""
        if not prosa.strip():
            raise ErrorGhost("esa escena todavía no tiene texto")
        self.miradas.add(escena)
        return prosa.strip()

    def estado(self, escena):
        escena = menciones.como_escena(self.novela, escena)
        ghost = self.taller.carpeta.ruta(self.novela.archivo).read_text(encoding="utf-8")
        estado = self.taller.editor.estado_en({"archivo": self.novela.archivo, "ghost": ghost, "escena": escena})
        self.miradas.add(escena)
        lector = estado["lector"]
        lineas = [
            f"Al empezar la escena {escena}, «{estado['titulo']}» ({estado['cuando'] or 'sin fecha'}, "
            f"{estado['lugar'] or 'sin lugar'}). En escena: {', '.join(estado['presentes']) or 'nadie'}."
        ]
        for uno in estado["gente"]:
            nombres = " / ".join([uno["personaje"], *uno.get("tambien", [])])
            tiene = [f"; {dicho}: {'; '.join(uno[campo])}" for campo, dicho in DE_CADA_UNO.items() if uno.get(campo)]
            lineas.append(f"{nombres} [personaje:{uno['personaje']}]: {uno['edad']}; {uno['donde']}" + "".join(tiene))
        lineas.append(f"El lector sabe: {'; '.join(lector['sabe'] + lector.get('mismos', [])) or 'nada todavía'}")
        if lector.get("cree"):
            lineas.append(f"Al lector le han contado otra cosa, y no sabe la verdad: {'; '.join(lector['cree'])}")
        lineas.append(f"Hilos abiertos: {'; '.join(lector['hilos']) or 'ninguno'}")
        return "\n".join(lineas)

    def avisos(self):
        if self.novela.es_saga:
            pantalla = self.taller.pantalla_saga.ver(self.novela.archivo)
            de_fuera = _de_los_libros(pantalla["saga"])
        else:
            pantalla = self.taller.historias.ver(self.novela.archivo)
            de_fuera = _de_las_senales(pantalla["senales"]["recibidas"])
        lineas = [_aviso(aviso) for aviso in pantalla["avisos"] if aviso["clase"] in CLASES]
        a_proposito = sum(aviso["clase"] == "intencional" for aviso in pantalla["avisos"])
        if a_proposito:  # sin contarlas: el modelo mezclaría sus motivos con los avisos de verdad
            lineas.append(f"(Otras {a_proposito} cosas que chocan son a propósito: el escritor lo ha dejado dicho.)")
        lineas += de_fuera
        if not any(linea.startswith("- ") for linea in lineas):
            entre = " entre los libros" if self.novela.es_saga else ""
            lineas.insert(0, f"No hay ninguna contradicción ni nada pendiente{entre}.")
        return "\n".join(lineas)


def _limpio(valor):
    return str(valor).strip().strip("[]")


def _aviso(aviso):
    donde = f" [escena:{aviso['escena']}]" if aviso.get("escena") else ""
    pista = f" Cómo arreglarlo: {aviso['pista']}." if aviso.get("pista") else ""
    return f"- {CLASES[aviso['clase']]}: {aviso['motivo']}{donde}.{pista}"


def _de_los_libros(saga):
    """Lo que choca dentro de cada libro de la saga, y quién no se sabe si es uno o dos."""
    lineas = [
        f"- Contradicción dentro del libro {libro['numero']}, «{libro['titulo']}»: {motivo}."
        for libro in saga["libros"]
        for motivo in libro["contradicciones"]
    ]
    return lineas + [
        f"(Duda para el escritor, no es un error: {duda['nombre']} podría ser dos personas con el mismo "
        f"nombre. {duda['motivo']}.)"
        for duda in saga["dudas"]
    ]


def _de_las_senales(recibidas):
    """Lo que ha cambiado en otros libros de la saga y este usa. Los choques ya van entre los avisos."""
    lineas = []
    for senal in recibidas:
        if senal["tipo"] != "cambio":
            continue
        libros = " y ".join(f"el libro {libro['numero']}, «{libro['titulo']}»" for libro in senal["de"])
        for cosa in senal["cosas"]:
            relee = f" Relee la escena {sintaxis.con_y(cosa['escenas'])}." if cosa["escenas"] else ""
            lineas.append(f"- Ha cambiado algo en {libros}, que este libro usa: {cosa['texto']}.{relee}")
    return lineas
