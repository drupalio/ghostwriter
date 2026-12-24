import Ghostwriter.Historia
import Ghostwriter.Tiempo

/-!
# Las reglas

Cada regla es una función que mira los hechos y da sus casos: lo que exige aquí, en esta historia. Las duras son
verdad en cualquier historia (nadie está en dos sitios a la vez). Las blandas se pueden romper adrede: el que narra
suele estar en la escena, pero no siempre. Lo que es cuestión de gusto no está aquí: no se puede demostrar.
-/

namespace Ghostwriter

inductive Condicion where
  /-- Depende solo del tiempo. Se puede llegar a demostrar que ninguna cronología la cumple. -/
  | tiempo (alternativas : Alternativas)
  /-- Vale o no vale, sea cual sea la cronología. -/
  | fija (vale : Bool)
  /-- Depende de en qué orden pasa todo lo demás. -/
  | segun (vale : Cronologia → Bool)

def Condicion.cumple (c : Cronologia) : Condicion → Bool
  | .tiempo k => decide (Alternativas.vale c k)
  | .fija vale => vale
  | .segun vale => vale c

/-- Lo que una regla exige en un punto de la historia. -/
structure Caso where
  regla : String
  dura : Bool := true
  entidad : Option String := none
  dice : String
  hechos : List Origen
  escenas : List String
  condicion : Condicion

/-! ## Piezas para decir cuándo -/

def dia : Int := 1440

/-- Una escena empieza al menos `min` minutos después que otra. -/
def despues (una otra : String) (min : Int := 0) : Dif := { de := .escena una, a := .escena otra, min }

def noAntesDe (v : Var) (minuto : Int) : Dif := { de := .cero, a := v, min := minuto }

def noDespuesDe (v : Var) (minuto : Int) : Dif := { de := v, a := .cero, min := -minuto }

/-- Cuándo pasa algo que puede no llevar escena: lo de la ficha vale desde el principio. -/
def cuando : Option String → Var
  | some id => .escena id
  | none => .cero

def pares (xs : List α) : List (α × α) :=
  match xs with
  | [] => []
  | x :: resto => resto.map (x, ·) ++ pares resto

namespace Reglas

variable (h : Historia)

/-! ## Reglas duras: el tiempo -/

def fechas : List Caso :=
  (h.facts.date.filter fun f => !h.exenta "tiempo" f.scene).map fun f =>
    { regla := "chronology.date", hechos := [f.toOrigen], escenas := [f.scene]
      dice := s!"La fecha de la escena {f.scene} no encaja con el orden de la historia"
      condicion := .tiempo (f.windows.map fun (desde, hasta) =>
        [noAntesDe (.escena f.scene) desde, noDespuesDe (.escena f.scene) hasta]) }

/-- Los días de una ventana que caen en ese día de la semana, cada uno como una alternativa. -/
def caen (en : Var) (semana : Int) : Int × Int → Alternativas := fun (desde, hasta) =>
  let primero := desde / dia
  ((List.range (hasta / dia - primero + 1).toNat).map fun (n : Nat) => primero + (n : Int)).filterMap fun d =>
    if (d - 1) % 7 == semana then
      some [noAntesDe en (max desde (d * dia)), noDespuesDe en (min hasta (d * dia + dia - 1))]
    else none

/-- Si la fecha se sabe con pocos días de duda, se puede demostrar que no cae en ese día. -/
def diasDeLaSemana : List Caso :=
  (h.facts.weekday.filter fun f => !h.exenta "tiempo" f.scene).map fun f =>
    let ventanas := (h.facts.date.filter (·.scene == f.scene)).flatMap (·.windows)
    let pocos := !ventanas.isEmpty && ventanas.all fun (desde, hasta) => hasta - desde ≤ 31 * dia
    { regla := "chronology.weekday", hechos := [f.toOrigen], escenas := [f.scene]
      dice := s!"El día de la semana de la escena {f.scene} no es el de su fecha"
      condicion := if pocos then .tiempo (ventanas.flatMap (caen (.escena f.scene) f.weekday))
        else .segun fun c => (valor c (.escena f.scene) / dia - 1) % 7 == f.weekday }

def sucesiones : List Caso :=
  (h.facts.after.filter fun f => !h.exenta "tiempo" f.scene).map fun f =>
    let acaba := h.dura f.other
    let aLaVez := f.max == some (0 : Int)
    { regla := "chronology.order", hechos := [f.toOrigen], escenas := [f.scene, f.other]
      dice := s!"La escena {f.scene} no puede ir donde dice respecto a la {f.other}"
      condicion := .tiempo [
        despues f.other f.scene (acaba + f.min)
          :: (if aLaVez then [] else [despues f.other f.scene 1])
          ++ (match f.max with | some m => [despues f.scene f.other (-(acaba + m))] | none => [])] }

def simultaneas : List Caso :=
  (h.facts.during.filter fun f => !h.exenta "tiempo" f.scene).map fun f =>
    { regla := "chronology.during", hechos := [f.toOrigen], escenas := [f.scene, f.other]
      dice := s!"La escena {f.scene} no puede pasar durante la {f.other}"
      condicion := .tiempo [[despues f.other f.scene, despues f.scene f.other (-(h.dura f.other))]] }

/-! ## Reglas duras: las personas -/

def nacimientos : List Caso :=
  h.facts.born.map fun f =>
    { regla := "age.birth", entidad := f.who, hechos := [f.toOrigen], escenas := []
      dice := s!"La fecha de nacimiento de {f.who} no encaja con lo demás"
      condicion := .tiempo [[noAntesDe (.nace f.who) (f.from * dia), noDespuesDe (.nace f.who) (f.to * dia)]] }

/-- Tener unos años en una escena acota el nacimiento por los dos lados, con unos días de margen por los bisiestos. -/
def edades : List Caso :=
  (h.facts.age.filter fun f => !h.exenta "edad" f.scene).map fun f =>
    let segunFecha (limite : Option Int) := if h.exenta "tiempo" f.scene then none else limite
    let cumplidos (anios : Int) (margen : Int) := (365 * anios + anios / 4 + margen) * dia
    { regla := "age.in_scene", entidad := f.who, hechos := [f.toOrigen], escenas := [f.scene]
      dice := s!"{f.who} no puede tener {f.years} años en la escena {f.scene}"
      condicion := .tiempo [
        [{ de := .nace f.who, a := .escena f.scene, min := cumplidos f.years (-2) - dia + 1 },
          { de := .escena f.scene, a := .nace f.who, min := 1 - cumplidos (f.years + 1) 2 }]
        ++ (match segunFecha f.born_by with | some d => [noDespuesDe (.nace f.who) (d * dia)] | none => [])
        ++ (match segunFecha f.born_after with | some d => [noAntesDe (.nace f.who) ((d + 1) * dia)] | none => [])] }

def parentescos : List Caso :=
  h.facts.parent.map fun f =>
    { regla := "kinship.generation", entidad := f.child, hechos := [f.toOrigen], escenas := []
      dice := s!"Por sus edades, {f.parent} no puede ser padre o madre de {f.child}"
      condicion := .tiempo [[{ de := .nace f.parent, a := .nace f.child, min := 3650 * dia }]] }

def muertes : List Caso :=
  (h.facts.death.filter fun m => !h.exenta "vida" m.scene).flatMap fun m =>
    (h.facts.present.filter fun p =>
        h.esLaMisma m.who p.who && p.scene != m.scene && !h.exenta "vida" p.scene).map fun p =>
      { regla := "life.after_death", entidad := p.who, hechos := [m.toOrigen, p.toOrigen]
        escenas := [p.scene, m.scene]
        dice := s!"{p.who} está en la escena {p.scene}, pero ya ha muerto en la {m.scene}"
        condicion := .tiempo [[despues p.scene m.scene]] }

def unaSolaMuerte : List Caso :=
  ((pares h.facts.death).filter fun (a, b) =>
      h.esLaMisma a.who b.who && a.scene != b.scene && !h.exenta "vida" a.scene && !h.exenta "vida" b.scene).map fun (a, b) =>
    { regla := "life.single_death", entidad := b.who, hechos := [a.toOrigen, b.toOrigen], escenas := [b.scene, a.scene]
      dice := s!"{b.who} muere en la escena {b.scene}, pero ya muere en la {a.scene}"
      condicion := .fija false }

/-- Dos nombres de una persona nacieron a la vez y no coinciden en una escena, salvo en la que se descubre. -/
def identidades : List Caso :=
  (h.facts.same.map fun f =>
    { regla := "identity.birth", entidad := f.a, hechos := [f.toOrigen], escenas := f.scene.toList
      dice := s!"{f.a} y {f.b} no pueden ser la misma persona: no nacieron a la vez"
      condicion := .tiempo [[{ de := .nace f.a, a := .nace f.b, min := 0 }, { de := .nace f.b, a := .nace f.a, min := 0 }]] })
  ++ ((pares h.facts.present).filter fun (a, b) =>
      a.scene == b.scene && a.who != b.who && h.esLaMisma a.who b.who && !h.exenta "identidad" a.scene
        && !(h.facts.same.any (·.scene == some a.scene))).map fun (a, b) =>
    { regla := "identity.together", entidad := a.who, hechos := [a.toOrigen, b.toOrigen], escenas := [a.scene]
      dice := s!"{a.who} y {b.who} están a la vez en la escena {a.scene}, y son la misma persona"
      condicion := .fija false }

/-! ## Reglas duras: los lugares -/

/-- Dos escenas en sitios distintos con alguien en común: hay que acabar una, y viajar, antes de empezar la otra. -/
def viajes : List Caso :=
  (pares h.scenes).filterMap fun (a, b) =>
    match h.sitio a.id, h.sitio b.id with
    | some enA, some enB =>
      let de (id : String) := h.facts.present.filter (·.scene == id)
      let comun := (de a.id).findSome? fun p =>
        ((de b.id).find? fun q => h.esLaMisma p.who q.who).map fun q => (p, q)
      if h.anidados enA.place enB.place || h.exenta "lugar" a.id || h.exenta "lugar" b.id then none
      else comun.map fun (p, q) =>
        let tarda := h.viaje enA.place enB.place
        { regla := "location.travel", entidad := p.who, escenas := [b.id, a.id]
          hechos := [enA.toOrigen, p.toOrigen, enB.toOrigen, q.toOrigen]
          dice := s!"{p.who} no puede estar en {enA.place} (escena {a.id}) y en {enB.place} (escena {b.id})"
            ++ (if tarda > 0 then s!"; el viaje dura al menos {tarda} minutos" else "")
          condicion := .tiempo [[despues a.id b.id (a.duration + tarda)], [despues b.id a.id (b.duration + tarda)]] }
    | _, _ => none

/-! ## Reglas duras: lo que sabe cada uno -/

/-- Lo primero pasa antes que lo segundo; en la misma escena decide el puesto. `aLaVez`: si también vale a la vez. -/
def antesEnSuPuesto (a b : String) (puestoA puestoB : Int) (aLaVez : Bool) : Dif :=
  despues a b (if puestoA < puestoB || (aLaVez && puestoA == puestoB) then 0 else 1)

/-- Descubrir algo es enterarse por primera vez: todo lo demás que haga con ello va después. -/
def descubrimientos : List Caso :=
  let saberes := h.facts.knowledge.filter fun s => s.mode == "always" || !h.exenta "conocimiento" s.scene
  (saberes.filter (·.mode == "learns")).flatMap fun d =>
    let otroSaber (s : Saber) := s.id != d.id && (s.mode != "learns" || d.id < s.id)
    (saberes.filter fun s => otroSaber s && s.secret == d.secret && h.esLaMisma s.who d.who).map fun s =>
      if s.mode == "always" then
        { regla := "knowledge.first_time", entidad := d.who, hechos := [s.toOrigen, d.toOrigen], escenas := [d.scene]
          dice := s!"{d.who} descubre «{d.secret}» en la escena {d.scene}, pero lo sabía desde el principio"
          condicion := .fija false }
      else
        { regla := "knowledge.first_time", entidad := d.who, hechos := [s.toOrigen, d.toOrigen]
          escenas := [s.scene, d.scene]
          dice := s!"{s.who} ya sabe «{d.secret}» en la escena {s.scene}, pero no lo descubre hasta la {d.scene}"
          condicion := .tiempo [
            antesEnSuPuesto d.scene s.scene d.since s.position (s.mode != "uses")
              :: (if s.mode == "learns" then [antesEnSuPuesto s.scene d.scene s.since d.position true] else [])] }

/-! ## Reglas duras: lo que se dice de alguien no cambia solo -/

/-- `b` puede venir después de `a`: es un cambio que se cuenta, o algún cambio entre los dos lo explica. -/
def explicado (cambios : List Dato) (a b : Dato) : Alternativas :=
  let orden (x y : Dato) : Dif := { de := cuando x.scene, a := cuando y.scene, min := 0 }
  if b.change then [[orden a b]]
  else (cambios.filter (·.value == b.value)).map fun k => [orden a b, orden a k, orden k b]

def datos : List Caso :=
  let mismo (a b : Dato) := a.property == b.property && (a.subject == b.subject || h.esLaMisma a.subject b.subject)
  ((pares h.facts.value).filter fun (a, b) =>
      mismo a b && a.value != b.value && !(a.change && b.change)
        && !([a, b].any fun d => (d.scene.map (h.exenta "dato")).getD false)).map fun (a, b) =>
    let cambios := h.facts.value.filter fun d => d.change && mismo a d
    let sitio (d : Dato) := match d.scene with | some id => s!"en la escena {id}" | none => "en su ficha"
    { regla := "state.unexplained_change", entidad := a.subject, hechos := [a.toOrigen, b.toOrigen]
      escenas := b.scene.toList ++ a.scene.toList
      dice := s!"{a.property} de {a.subject}: «{a.value}» {sitio a}, pero «{b.value}» {sitio b}"
      condicion := .tiempo (explicado cambios a b ++ explicado cambios b a) }

/-! ## Reglas duras: la estructura -/

def estructura : List Caso :=
  let declarados := h.entities.characters
  let repetidas := (pares h.scenes).filter fun (a, b) => a.id == b.id
  let partidos := (h.scenes.zip (h.scenes.drop 1)).foldl (init := (([] : List String), ([] : List String)))
    fun (cerrados, mal) (a, b) =>
      if a.chapter == b.chapter then (cerrados, mal)
      else (a.chapter.toList ++ cerrados, (b.chapter.toList.filter (a.chapter.toList ++ cerrados).contains) ++ mal)
  (h.facts.present.filter fun p => !(declarados.contains p.who && h.scenes.any (·.id == p.scene))).map (fun p =>
    { regla := "structure.references", entidad := p.who, hechos := [p.toOrigen], escenas := [p.scene]
      dice := s!"La escena {p.scene} o el personaje {p.who} no existen", condicion := .fija false })
  ++ repetidas.map (fun (a, _) =>
    { regla := "structure.unique_scene", hechos := [], escenas := [a.id]
      dice := s!"Hay dos escenas {a.id}", condicion := .fija false })
  ++ partidos.2.map (fun capitulo =>
    { regla := "structure.chapters", entidad := capitulo, hechos := [], escenas := []
      dice := s!"Las escenas del capítulo «{capitulo}» no van seguidas", condicion := .fija false })

/-! ## Reglas blandas -/

/-- Quien usa un secreto tiene que haberse enterado alguna vez. -/
def origenDelSaber : List Caso :=
  let saberes := h.facts.knowledge
  (saberes.filter fun s => s.mode == "uses" && !h.exenta "conocimiento" s.scene).filterMap fun s =>
    let suyos := saberes.filter fun o => o.mode != "uses" && o.secret == s.secret && h.esLaMisma o.who s.who
    if suyos.any (·.mode == "always") then none
    else some
      { regla := "knowledge.source", dura := false, entidad := s.who
        hechos := s.toOrigen :: suyos.map (·.toOrigen), escenas := [s.scene]
        dice := s!"{s.who} habla de «{s.secret}» en la escena {s.scene}, pero no consta cómo lo supo"
        condicion := .tiempo (suyos.map fun o => [antesEnSuPuesto o.scene s.scene o.position s.position false]) }

def narradores : List Caso :=
  (h.facts.narrator.filter fun n => !h.exenta "narrador" n.scene).map fun n =>
    let presentes := h.facts.present.filter (·.scene == n.scene)
    { regla := "perspective.present", dura := false, entidad := n.who, hechos := [n.toOrigen], escenas := [n.scene]
      dice := s!"{n.who} cuenta la escena {n.scene} y no está en ella"
      condicion := .fija (presentes.isEmpty || presentes.any fun p => h.esLaMisma p.who n.who) }

/-- Lo último que pasó, de una lista, antes de un punto; en el mismo minuto deciden el orden de escenas y el puesto. -/
def ultimo (c : Cronologia) (xs : List α) (donde : α → String × Int) (escena : String) (puesto : Int) : Option α :=
  let clave (id : String) (p : Int) := (valor c (.escena id), (h.escena id).order, p)
  let antes (a b : Int × Int × Int) :=
    a.1 < b.1 || (a.1 == b.1 && (a.2.1 < b.2.1 || (a.2.1 == b.2.1 && a.2.2 < b.2.2)))
  let suya (x : α) := clave (donde x).1 (donde x).2
  (xs.filter fun x => antes (suya x) (clave escena puesto)).foldl (init := none) fun mejor x =>
    match mejor with
    | some m => if antes (suya m) (suya x) then some x else some m
    | none => some x

/-- El objeto está donde tiene que estar para lo que se hace con él. -/
def objetos : List Caso :=
  (h.facts.object.filter (!·.explained)).map fun e =>
    let mueven := h.facts.object.filter fun o => o.object == e.object && o.action != "show"
    let empieza := h.facts.object_start.find? (·.object == e.object)
    let presentes := h.facts.present.filter (·.scene == e.scene)
    let enManosDe (quien : String) := match e.who with
      | none => true
      | some yo => h.esLaMisma quien yo || (e.action == "take" && presentes.any fun p => h.esLaMisma p.who quien)
    let enSitio (sitio : String) := match e.who, h.sitio e.scene with
      | some _, some aqui => h.anidados aqui.place sitio
      | _, _ => true
    let encaja (holder place : Option String) := match holder, place with
      | some quien, _ => enManosDe quien
      | none, some sitio => enSitio sitio
      | none, none => true
    { regla := "possession.holder", dura := false, entidad := e.object, hechos := [e.toOrigen], escenas := [e.scene]
      dice := s!"«{e.object}» no está donde hace falta en la escena {e.scene}"
      condicion := .segun fun c =>
        match ultimo h c mueven (fun o => (o.scene, o.position)) e.scene e.position with
        | some o => o.action != "destroy" && encaja o.holder o.place
        | none => encaja (empieza.bind (·.holder)) (empieza.bind (·.place)) }

def cuerpos : List Caso :=
  (h.facts.body.filter (·.heals)).map fun e =>
    let suyos := h.facts.body.filter fun o => o.wound == e.wound && h.esLaMisma o.who e.who
    { regla := "body.wound", dura := false, entidad := e.who, hechos := [e.toOrigen], escenas := [e.scene]
      dice := s!"{e.who} se recupera de «{e.wound}» en la escena {e.scene}, pero no consta que lo sufriera"
      condicion := .segun fun c =>
        match ultimo h c suyos (fun o => (o.scene, o.position)) e.scene e.position with
        | some o => !o.heals
        | none => false }

/-- Lo que pasa sin explicación no puede estar impedido por lo que ya ha pasado, ni salir de la nada si las reglas del
mundo dicen de dónde sale. -/
def sucesos : List Caso :=
  (h.facts.event.filter fun e => !e.avoided && !e.explained).map fun e =>
    let casan (o : Suceso) (nombre : String) (quien : Option String) :=
      o.event == nombre && (o.who == quien || o.who.isNone || quien.isNone)
    let haPasado (c : Cronologia) (nombre : String) :=
      let suyos := h.facts.event.filter fun o => casan o nombre e.who
      match ultimo h c suyos (fun o => (o.scene, 0)) e.scene 1 with
      | some o => !o.avoided
      | none => false
    let reglas := h.facts.world_rule.filter (·.result == e.event)
    let origenes := reglas.filter (·.effect != "prevents")
    { regla := "events.causality", dura := false, entidad := e.who, hechos := [e.toOrigen], escenas := [e.scene]
      dice := s!"En la escena {e.scene} ocurre «{e.event}», pero algo lo impide o no ha pasado lo que lo provoca"
      condicion := .segun fun c =>
        let dadas (r : DelMundo) := r.causes.all (haPasado c)
        !(reglas.any fun r => r.effect == "prevents" && dadas r) && (origenes.isEmpty || origenes.any dadas) }

/-! ## Todas -/

def todas : List (Historia → List Caso) :=
  [fechas, diasDeLaSemana, sucesiones, simultaneas, nacimientos, edades, parentescos, muertes, unaSolaMuerte,
    identidades, viajes, descubrimientos, datos, estructura, origenDelSaber, narradores, objetos, cuerpos, sucesos]

end Reglas

def Historia.casos (h : Historia) : List Caso := Reglas.todas.flatMap (· h)

/-- Los casos que no se cumplen con esta cronología. -/
def Historia.fallos (h : Historia) (c : Cronologia) : List Caso := h.casos.filter fun k => !k.condicion.cumple c

end Ghostwriter
