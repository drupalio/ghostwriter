import Ghostwriter.Garantias
import Ghostwriter.Buscar

/-!
# El dictamen

Compara los casos con la cronología que se le da. Lo que no se cumple con ella puede cumplirse con otra: antes de
llamarlo contradicción se busca una, y si no la hay se enseña el certificado.
-/

namespace Ghostwriter

structure Cronograma where
  /-- [escena, minuto en que empieza] -/
  scenes : List (String × Int)
  /-- [personaje, día en que nace] -/
  births : List (String × Int)
  deriving Inhabited

leible Cronograma [scenes, births]

def Cronograma.leer (t : Cronograma) : Cronologia :=
  let empieza := Std.HashMap.ofList t.scenes
  let nace := Std.HashMap.ofList t.births
  fun
    | .cero => 0
    | .escena id => empieza.getD id 0
    | .nace quien => nace.getD quien 0 * dia

/-- Una historia con una cronología posible. -/
structure Estado extends Historia where
  timeline : Cronograma
  deriving Inhabited

leible Estado [entities, scenes, facts, timeline]

structure Peticion extends Estado where
  operation : String
  context_id : Option String
  /-- Al reescribir: cómo estaba antes. -/
  before : Option Estado

leible Peticion [entities, scenes, facts, timeline, operation, context_id, before]

/-! ## Certezas -/

def certezas : List String := ["CONFIRMED", "INFERRED", "UNCERTAIN", "UNRESOLVED"]

/-- Un razonamiento vale lo que el menos seguro de sus hechos. -/
def peorCerteza (hechos : List Origen) : String :=
  hechos.foldl (init := "CONFIRMED") fun peor o =>
    if certezas.idxOf peor < certezas.idxOf o.certainty then o.certainty else peor

def Caso.confirmado (k : Caso) : Bool := peorCerteza k.hechos == "CONFIRMED"

/-! ## Juzgar -/

structure Falta where
  caso : Caso
  /-- Los hechos que chocan: los del caso y los que usa el certificado. -/
  hechos : List Origen
  /-- Hay una demostración de que no se arregla cambiando el orden ni las fechas que no están escritas. -/
  demostrada : Bool

def Caso.exige (k : Caso) : Option Formula :=
  match k.condicion with
  | .tiempo exige => some exige
  | .segun _ => none

/-- Un caso que no se cumple: ¿hay otra cronología para él y para todo lo ya aceptado? -/
def juzgarUno (aceptados : List Caso) (k : Caso) : Option Falta :=
  let falta := { caso := k, hechos := k.hechos, demostrada := false }
  match k.exige with
  | none => some falta
  | some suya =>
    match buscar (suya :: aceptados.filterMap (·.exige)) with
    | .posible c => if (k :: aceptados).all (·.condicion.cumple c) then none else some falta
    | .sinDecidir => some falta
    | .imposible p usa =>
      let otros := aceptados.filter fun o => (o.exige.map usa.contains).getD false
      some { falta with hechos := k.hechos ++ otros.flatMap (·.hechos), demostrada := refuta usa p }

/-- Los que fallan se miran uno a uno; los que caben con los anteriores pasan a contar para los siguientes. -/
def juzgar (aceptados fallan : List Caso) : List Falta × List Caso :=
  fallan.foldl (init := ([], aceptados)) fun (faltas, aceptados) k =>
    match juzgarUno aceptados k with
    | some falta => (faltas ++ [falta], aceptados)
    | none => (faltas, k :: aceptados)

/-- De los que dicen lo mismo, solo el primero. -/
def unaVez (faltas : List Falta) : List Falta :=
  faltas.foldl (init := []) (fun ya f => if ya.any (·.caso.aviso == f.caso.aviso) then ya else f :: ya) |>.reverse

/-- Primero lo confirmado, sin contar con lo dudoso: una duda no puede acusar a lo que se sabe. -/
def Estado.faltas (e : Estado) : List Falta :=
  let c := e.timeline.leer
  let (duros, blandos) := e.casos.partition (·.dura)
  let (seguros, dudosos) := duros.partition (·.confirmado)
  let separar := fun (ks : List Caso) => ks.partition (·.condicion.cumple c)
  let (bien, mal) := separar seguros
  let (unas, aceptados) := juzgar bien mal
  let (bien, mal) := separar dudosos
  let (otras, aceptados) := juzgar (bien ++ aceptados) mal
  unaVez (unas ++ otras ++ (blandos.filter fun k => !k.condicion.cumple c).filterMap (juzgarUno aceptados))

/-! ## Reescribir -/

/-- Sin `happens` ni `property`, que repiten para las leyes lo que ya está en los demás. -/
def Hechos.todos (f : Hechos) : List Origen :=
  f.present.map (·.toOrigen) ++ f.place.map (·.toOrigen) ++ f.date.map (·.toOrigen) ++ f.weekday.map (·.toOrigen) ++ f.after.map (·.toOrigen)
  ++ f.during.map (·.toOrigen) ++ f.born.map (·.toOrigen) ++ f.age.map (·.toOrigen) ++ f.parent.map (·.toOrigen)
  ++ f.same.map (·.toOrigen) ++ f.death.map (·.toOrigen) ++ f.knowledge.map (·.toOrigen) ++ f.value.map (·.toOrigen)
  ++ f.object.map (·.toOrigen) ++ f.object_start.map (·.toOrigen) ++ f.body.map (·.toOrigen)
  ++ f.narrator.map (·.toOrigen) ++ f.event.map (·.toOrigen) ++ f.world_rule.map (·.toOrigen)
  ++ f.law.map (·.toOrigen)

/-- Lo que la reescritura ha dejado de decir. -/
def perdidos (antes despues : Estado) : List Falta :=
  let quedan := Std.HashSet.ofList (despues.facts.todos.map (·.id))
  (antes.facts.todos.filter fun o => o.certainty == "CONFIRMED" && !quedan.contains o.id).map fun o =>
    let caso := { regla := "rewrite.facts_kept", dura := false, entidad := none, hechos := [o], escenas := []
                  dice := "La reescritura ya no dice algo que se decía antes", condicion := .fija false }
    { caso, hechos := [o], demostrada := true }

/-! ## Escribir la respuesta -/

def Falta.json (f : Falta) (nueva : Option Bool) : Json :=
  let lineas := (f.hechos.map fun o => (o.id, o.line)).eraseDups
  let campos : List (String × Json) := [
    ("rule", f.caso.regla), ("kind", if f.caso.dura then "hard" else "soft"), ("entity", .quiza f.caso.entidad),
    ("description", f.caso.dice), ("certainty", peorCerteza f.hechos),
    ("scenes", .lista (f.caso.escenas.eraseDups.map .texto)),
    ("sources", .lista (lineas.map fun (id, linea) => .objeto [("id", id), ("line", linea)])),
    ("certified", f.demostrada)]
  .objeto (campos ++ (nueva.map fun n => ("introduced", Json.si_no n)).toList)

/-- Cuántas veces se ha mirado cada regla y cuántas ha fallado. -/
def resumen (casos : List Caso) (faltas : List Falta) : List Json :=
  let cuenta := casos.foldl (init := (∅ : Std.HashMap (String × Bool) Nat)) fun m k =>
    m.alter (k.regla, k.dura) fun ya => some (ya.getD 0 + 1)
  (casos.map fun k => (k.regla, k.dura)).eraseDups.map fun (regla, dura) => .objeto [
    ("rule", regla), ("kind", if dura then "hard" else "soft"), ("instances", cuenta.getD (regla, dura) 0),
    ("failed", (faltas.filter fun f => f.caso.regla == regla && f.caso.dura == dura).length)]

def responder (p : Peticion) : Json :=
  let faltas := p.toEstado.faltas
  let (nuevas, conocidas) : List Falta × Option (List (String × String)) := match p.before with
    | none => ([], none)
    | some antes => (perdidos antes p.toEstado, some (antes.faltas.map fun f => (f.caso.regla, f.caso.dice)))
  let esNueva (f : Falta) := conocidas.map fun ya => !ya.contains (f.caso.regla, f.caso.dice)
  let todas : List Falta := faltas ++ nuevas
  let grave := todas.any fun f => f.caso.dura && peorCerteza f.hechos == "CONFIRMED"
  .objeto [
    ("contract", "dictamen-formal"), ("version", "1.1"), ("engine", "lean"), ("operation", p.operation),
    ("context_id", .quiza p.context_id),
    ("status", if grave then "failed" else if todas.isEmpty then "verified" else "warnings"),
    ("lean_version", Lean.versionString),
    ("checked", .lista (resumen p.casos faltas)),
    ("violations", .lista (todas.map fun f => f.json (esNueva f)))]

end Ghostwriter
