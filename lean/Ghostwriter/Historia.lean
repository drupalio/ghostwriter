import Ghostwriter.Json

/-!
# Lo que se afirma de una historia

Los nombres de los campos son los del contrato «estado-formal»: así se lee el JSON sin traducir nada. Aquí solo hay
hechos sueltos; qué se puede deducir de ellos está en `Reglas.lean` y, de las leyes del escritor, en `Leyes.lean`.
-/

namespace Ghostwriter

/-- De dónde sale un hecho y cuánto fiarse de él. -/
structure Origen where
  id : String
  certainty : String
  line : Int
  deriving Inhabited

structure Escena where
  id : String
  /-- Su puesto en la cronología: decide entre dos escenas que empiezan a la vez. -/
  order : Int
  duration : Int
  chapter : Option String
  /-- Las reglas que el escritor se salta adrede en ella («intencional»). -/
  exempt : List String
  deriving Inhabited

leible Escena [id, order, duration, chapter, exempt]

structure Lugar where
  name : String
  inside : Option String

leible Lugar [name, inside]

structure Viaje where
  a : String
  b : String
  minutes : Int

leible Viaje [a, b, minutes]

/-- Alguien está en una escena. -/
structure Presencia extends Origen where
  who : String
  scene : String

leible Presencia [id, certainty, line, who, scene]

/-- Una escena pasa en un lugar. -/
structure Sitio extends Origen where
  scene : String
  place : String

leible Sitio [id, certainty, line, scene, place]

/-- La escena empieza dentro de alguna de estas ventanas, en minutos. -/
structure Fecha extends Origen where
  scene : String
  windows : List (Int × Int)

leible Fecha [id, certainty, line, scene, windows]

structure DiaDeLaSemana extends Origen where
  scene : String
  /-- 0, lunes; 6, domingo. -/
  weekday : Int

leible DiaDeLaSemana [id, certainty, line, scene, weekday]

/-- La escena va detrás de otra, con un plazo mínimo y, si se dice, uno máximo. -/
structure Tras extends Origen where
  scene : String
  other : String
  min : Int
  max : Option Int

leible Tras [id, certainty, line, scene, other, min, max]

/-- La escena empieza mientras pasa otra. -/
structure Durante extends Origen where
  scene : String
  other : String

leible Durante [id, certainty, line, scene, other]

/-- Nace entre estos dos días. -/
structure Nacimiento extends Origen where
  who : String
  «from» : Int
  to : Int

leible Nacimiento [id, certainty, line, who, «from», to]

/-- Tiene esos años en la escena. `born_after` y `born_by`: lo que dice el calendario, si la escena tiene fecha. -/
structure Edad extends Origen where
  who : String
  years : Int
  scene : String
  born_after : Option Int
  born_by : Option Int

leible Edad [id, certainty, line, who, years, scene, born_after, born_by]

structure Parentesco extends Origen where
  parent : String
  child : String

leible Parentesco [id, certainty, line, parent, child]

/-- Dos nombres de una misma persona. -/
structure Identidad extends Origen where
  a : String
  b : String
  scene : Option String

leible Identidad [id, certainty, line, a, b, scene]

structure Muerte extends Origen where
  who : String
  scene : String

leible Muerte [id, certainty, line, who, scene]

/-- `mode`: «learns» (se entera), «uses» (habla de ello), «hears» (se lo cuentan) o «always» (lo sabe de siempre).
`position` es el puesto dentro de la escena; `since`, desde cuál se lo pueden haber contado en ella. -/
structure Saber extends Origen where
  who : String
  secret : String
  mode : String
  scene : String
  position : Int
  since : Int

leible Saber [id, certainty, line, who, secret, mode, scene, position, since]

/-- Un dato de alguien o de algo; con `change`, la historia cuenta que pasa a valer eso. -/
structure Dato extends Origen where
  subject : String
  property : String
  value : String
  scene : Option String
  change : Bool

leible Dato [id, certainty, line, subject, property, value, scene, change]

/-- `action`: «take», «use», «give», «drop», «destroy» o «show». Queda en manos de `holder` o en `place`. -/
structure DeObjeto extends Origen where
  action : String
  object : String
  scene : String
  position : Int
  who : Option String
  holder : Option String
  place : Option String
  explained : Bool

leible DeObjeto [id, certainty, line, action, object, scene, position, who, holder, place, explained]

structure DondeEmpieza extends Origen where
  object : String
  holder : Option String
  place : Option String

leible DondeEmpieza [id, certainty, line, object, holder, place]

/-- Alguien sufre un mal, o sana de él. -/
structure DeCuerpo extends Origen where
  who : String
  wound : String
  scene : String
  position : Int
  heals : Bool

leible DeCuerpo [id, certainty, line, who, wound, scene, position, heals]

structure Narrador extends Origen where
  who : String
  scene : String

leible Narrador [id, certainty, line, who, scene]

/-- Pasa (o se evita) uno de los sucesos que el escritor ha declarado. -/
structure Suceso extends Origen where
  event : String
  scene : String
  who : Option String
  avoided : Bool
  explained : Bool

leible Suceso [id, certainty, line, event, scene, who, avoided, explained]

/-- «causes» trae (o puede traer, o impide) `result`. `effect`: «causes», «allows» o «prevents». -/
structure DelMundo extends Origen where
  causes : List String
  effect : String
  result : String

leible DelMundo [id, certainty, line, causes, effect, result]

/-- Algo que pasa en una escena, tal como lo puede preguntar una ley: «usa» con `args` «Leo» y «filtro». -/
structure Pasa extends Origen where
  name : String
  args : List String
  scene : String

leible Pasa [id, certainty, line, name, args, scene]

/-- Una propiedad de las que declara el escritor. `number`: su valor, si es un número. -/
structure Propiedad extends Origen where
  name : String
  subject : String
  value : String
  number : Option Decimal
  scene : Option String

leible Propiedad [id, certainty, line, name, subject, value, number, scene]

structure Variable where
  name : String
  /-- «character», «object», «place» o «secret». -/
  kind : String

leible Variable [name, kind]

/-- Algo que una ley pregunta de una escena. `kind`: «happens», «occurs», «present», «in», «has», «alive», «dead»,
«knows», «age» o «property»; `name`, la palabra con que se escribe. -/
structure Literal where
  negated : Bool
  kind : String
  name : String
  args : List String
  op : Option String
  value : Option String
  number : Option Decimal

leible Literal [negated, kind, name, args, op, value, number]

/-- Una ley del escritor. Para todos los nombres que quepan en `variables`, de `condition` se sigue `conclusion`.
`before` y `during`: el plazo, en minutos. -/
structure Ley extends Origen where
  name : String
  explanation : Option String
  variables : List Variable
  condition : List Literal
  conclusion : Literal
  before : Option Int
  during : Option Int

leible Ley [id, certainty, line, name, explanation, variables, condition, conclusion, before, during]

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
  law : List Ley
  happens : List Pasa
  property : List Propiedad
  deriving Inhabited

leible Hechos [present, place, date, weekday, after, during, born, age, parent, same, death, knowledge, value, object,
  object_start, body, narrator, event, world_rule, law, happens, property]

structure Entidades where
  characters : List String
  places : List Lugar
  objects : List String
  secrets : List String
  trips : List Viaje
  deriving Inhabited

leible Entidades [characters, places, objects, secrets, trips]

structure Historia where
  entities : Entidades
  scenes : List Escena
  facts : Hechos
  deriving Inhabited

leible Historia [entities, scenes, facts]

namespace Historia

def escena (h : Historia) (id : String) : Escena :=
  (h.scenes.find? (·.id == id)).getD { id, order := 0, duration := 0, chapter := none, exempt := [] }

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
