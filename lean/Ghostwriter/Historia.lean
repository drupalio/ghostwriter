import Lean.Data.Json

/-!
# Lo que se afirma de una historia

Los nombres de los campos son los del contrato «estado-formal»: así se lee el JSON sin traducir nada. Aquí solo hay
hechos sueltos; qué se puede deducir de ellos está en `Reglas.lean`.
-/

namespace Ghostwriter

open Lean (FromJson)

/-- De dónde sale un hecho y cuánto fiarse de él. -/
structure Origen where
  id : String
  certainty : String
  line : Int
  deriving FromJson, Inhabited

structure Escena where
  id : String
  /-- Su puesto en la cronología: decide entre dos escenas que empiezan a la vez. -/
  order : Int
  duration : Int
  chapter : Option String := none
  /-- Las reglas que el escritor se salta adrede en ella («intencional»). -/
  exempt : List String
  deriving FromJson, Inhabited

structure Lugar where
  name : String
  inside : Option String := none
  deriving FromJson

structure Viaje where
  a : String
  b : String
  minutes : Int
  deriving FromJson

/-- Alguien está en una escena. -/
structure Presencia extends Origen where
  who : String
  scene : String
  deriving FromJson

/-- Una escena pasa en un lugar. -/
structure Sitio extends Origen where
  scene : String
  place : String
  deriving FromJson

/-- La escena empieza dentro de alguna de estas ventanas, en minutos. -/
structure Fecha extends Origen where
  scene : String
  windows : List (Int × Int)
  deriving FromJson

structure DiaDeLaSemana extends Origen where
  scene : String
  /-- 0, lunes; 6, domingo. -/
  weekday : Int
  deriving FromJson

/-- La escena va detrás de otra, con un plazo mínimo y, si se dice, uno máximo. -/
structure Tras extends Origen where
  scene : String
  other : String
  min : Int
  max : Option Int := none
  deriving FromJson

/-- La escena empieza mientras pasa otra. -/
structure Durante extends Origen where
  scene : String
  other : String
  deriving FromJson

/-- Nace entre estos dos días. -/
structure Nacimiento extends Origen where
  who : String
  «from» : Int
  to : Int
  deriving FromJson

/-- Tiene esos años en la escena. `born_after` y `born_by`: lo que dice el calendario, si la escena tiene fecha. -/
structure Edad extends Origen where
  who : String
  years : Int
  scene : String
  born_after : Option Int := none
  born_by : Option Int := none
  deriving FromJson

structure Parentesco extends Origen where
  parent : String
  child : String
  deriving FromJson

/-- Dos nombres de una misma persona. -/
structure Identidad extends Origen where
  a : String
  b : String
  scene : Option String := none
  deriving FromJson

structure Muerte extends Origen where
  who : String
  scene : String
  deriving FromJson

/-- `mode`: «learns» (se entera), «uses» (habla de ello), «hears» (se lo cuentan) o «always» (lo sabe de siempre).
`position` es el puesto dentro de la escena; `since`, desde cuál se lo pueden haber contado en ella. -/
structure Saber extends Origen where
  who : String
  secret : String
  mode : String
  scene : String
  position : Int
  since : Int
  deriving FromJson

/-- Un dato de alguien o de algo; con `change`, la historia cuenta que pasa a valer eso. -/
structure Dato extends Origen where
  subject : String
  property : String
  value : String
  scene : Option String := none
  change : Bool
  deriving FromJson

/-- `action`: «take», «use», «give», «drop», «destroy» o «show». Queda en manos de `holder` o en `place`. -/
structure DeObjeto extends Origen where
  action : String
  object : String
  scene : String
  position : Int
  who : Option String := none
  holder : Option String := none
  place : Option String := none
  explained : Bool
  deriving FromJson

structure DondeEmpieza extends Origen where
  object : String
  holder : Option String := none
  place : Option String := none
  deriving FromJson

/-- Alguien sufre un mal, o sana de él. -/
structure DeCuerpo extends Origen where
  who : String
  wound : String
  scene : String
  position : Int
  heals : Bool
  deriving FromJson

structure Narrador extends Origen where
  who : String
  scene : String
  deriving FromJson

/-- Pasa (o se evita) uno de los sucesos que el escritor ha declarado. -/
structure Suceso extends Origen where
  event : String
  scene : String
  who : Option String := none
  avoided : Bool
  explained : Bool
  deriving FromJson

/-- «causes» trae (o puede traer, o impide) `result`. `effect`: «causes», «allows» o «prevents». -/
structure DelMundo extends Origen where
  causes : List String
  effect : String
  result : String
  deriving FromJson

structure Hechos where
  present : List Presencia
  place : List Sitio
  date : List Fecha
  weekday : List DiaDeLaSemana
  after : List Tras
  during : List Durante
  born : List Nacimiento
  age : List Edad
  parent : List Parentesco
  same : List Identidad
  death : List Muerte
  knowledge : List Saber
  value : List Dato
  object : List DeObjeto
  object_start : List DondeEmpieza
  body : List DeCuerpo
  narrator : List Narrador
  event : List Suceso
  world_rule : List DelMundo
  deriving FromJson, Inhabited

structure Entidades where
  characters : List String
  places : List Lugar
  objects : List String
  trips : List Viaje
  deriving FromJson, Inhabited

structure Historia where
  entities : Entidades
  scenes : List Escena
  facts : Hechos
  deriving FromJson, Inhabited

namespace Historia

def escena (h : Historia) (id : String) : Escena :=
  (h.scenes.find? (·.id == id)).getD { id, order := 0, duration := 0, exempt := [] }

def sitio (h : Historia) (id : String) : Option Sitio := h.facts.place.find? (·.scene == id)

def dura (h : Historia) (id : String) : Int := (h.escena id).duration

/-- ¿Se salta el escritor esta regla en la escena, adrede? -/
def exenta (h : Historia) (regla : String) (id : String) : Bool := (h.escena id).exempt.contains regla

/-- Un nombre por persona: los que son la misma acaban en el mismo. -/
def persona (h : Historia) : String → String :=
  h.facts.same.foldl (fun quien i x => let suyo := quien x; if suyo == quien i.b then quien i.a else suyo) id

def esLaMisma (h : Historia) (a b : String) : Bool := h.persona a == h.persona b

/-- El lugar y los que lo contienen. -/
def rodean (h : Historia) (lugar : String) : List String :=
  go h.entities.places.length lugar
where
  go : Nat → String → List String
    | 0, l => [l]
    | n + 1, l => l :: match (h.entities.places.find? (·.name == l)).bind (·.inside) with
      | some fuera => go n fuera
      | none => []

/-- Uno está dentro del otro, o son el mismo. -/
def anidados (h : Historia) (a b : String) : Bool := (h.rodean a).contains b || (h.rodean b).contains a

/-- Los minutos del viaje más corto entre dos lugares (0 si no se sabe): se relajan los tramos hasta que no mejoran. -/
def viaje (h : Historia) (a b : String) : Int :=
  let dentro := h.entities.places.filterMap fun l => l.inside.map fun f => (l.name, f, (0 : Int))
  let ida := h.entities.trips.map fun v => (v.a, v.b, v.minutes)
  let tramos := (ida ++ dentro).flatMap fun (x, y, m) => [(x, y, m), (y, x, m)]
  let mejora := fun (sabidos : List (String × Int)) => tramos.foldl (init := sabidos) fun s (x, y, m) =>
    match s.lookup x, s.lookup y with
    | some hastaX, none => (y, hastaX + m) :: s
    | some hastaX, some hastaY =>
      if hastaX + m < hastaY then (y, hastaX + m) :: s.filter (·.1 != y) else s
    | none, _ => s
  let alFinal := (List.range h.entities.places.length).foldl (fun s _ => mejora s) [(a, 0)]
  (alFinal.lookup b).getD 0

end Historia
end Ghostwriter
