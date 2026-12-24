import Ghostwriter.Garantias
import Ghostwriter.Buscar

/-!
# El dictamen

Compara los casos con la cronología que se le da. Lo que no se cumple con ella puede cumplirse con otra: antes de
llamarlo contradicción se busca una, y si no la hay se enseña el certificado.
-/

namespace Ghostwriter

open Lean (Json FromJson)

structure Cronograma where
  /-- [escena, minuto en que empieza] -/
  scenes : List (String × Int)
  /-- [personaje, día en que nace] -/
  births : List (String × Int)
  deriving FromJson, Inhabited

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
  deriving FromJson, Inhabited

structure Peticion extends Estado where
  operation : String
  context_id : Option String := none
  /-- Al reescribir: cómo estaba antes. -/
  before : Option Estado := none
  deriving FromJson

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

def Caso.alternativas? (k : Caso) : Option Alternativas :=
  match k.condicion with
  | .tiempo a => some a
  | _ => none

/-- Un caso duro que no se cumple: ¿hay otra cronología para él y para todo lo ya aceptado? -/
def juzgarUno (aceptados : List Caso) (k : Caso) : Option Falta :=
  match k.alternativas? with
  | none => some { caso := k, hechos := k.hechos, demostrada := k.condicion matches .fija _ }
  | some a =>
    let exige := a :: aceptados.filterMap (·.alternativas?)
    match buscar exige with
    | .posible c => if (k :: aceptados).all (·.condicion.cumple c) then none
      else some { caso := k, hechos := k.hechos, demostrada := false }
    | .sinDecidir => some { caso := k, hechos := k.hechos, demostrada := false }
    | .imposible p =>
      let usadas := p.exigencias
      let otros := aceptados.filter fun o => (o.alternativas?.map usadas.contains).getD false
      some { caso := k, hechos := k.hechos ++ otros.flatMap (·.hechos), demostrada := refuta exige none [] p }

/-- Los que fallan se miran uno a uno; los que caben con los anteriores pasan a contar para los siguientes. -/
def juzgar (aceptados fallan : List Caso) : List Falta × List Caso :=
  fallan.foldl (init := ([], aceptados)) fun (faltas, aceptados) k =>
    match juzgarUno aceptados k with
    | some falta => (faltas ++ [falta], aceptados)
    | none => (faltas, k :: aceptados)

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
  unas ++ otras ++ (blandos.filter fun k => !k.condicion.cumple c).filterMap (juzgarUno aceptados)

/-! ## Reescribir -/

def Hechos.todos (f : Hechos) : List Origen :=
  f.present.map (·.toOrigen) ++ f.place.map (·.toOrigen) ++ f.date.map (·.toOrigen) ++ f.weekday.map (·.toOrigen) ++ f.after.map (·.toOrigen)
  ++ f.during.map (·.toOrigen) ++ f.born.map (·.toOrigen) ++ f.age.map (·.toOrigen) ++ f.parent.map (·.toOrigen)
  ++ f.same.map (·.toOrigen) ++ f.death.map (·.toOrigen) ++ f.knowledge.map (·.toOrigen) ++ f.value.map (·.toOrigen)
  ++ f.object.map (·.toOrigen) ++ f.object_start.map (·.toOrigen) ++ f.body.map (·.toOrigen)
  ++ f.narrator.map (·.toOrigen) ++ f.event.map (·.toOrigen) ++ f.world_rule.map (·.toOrigen)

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
    ("rule", f.caso.regla), ("kind", if f.caso.dura then "hard" else "soft"),
    ("entity", (f.caso.entidad.map Json.str).getD .null), ("description", f.caso.dice),
    ("certainty", peorCerteza f.hechos), ("scenes", .arr (f.caso.escenas.eraseDups.map Json.str).toArray),
    ("sources", .arr (lineas.map fun (id, n) => Json.mkObj [("id", id), ("line", .num (.fromInt n))]).toArray),
    ("certified", f.demostrada)]
  Json.mkObj (campos ++ (nueva.map fun n => ("introduced", Json.bool n)).toList)

def resumen (casos : List Caso) (faltas : List Falta) : List Json :=
  (casos.map fun k => (k.regla, k.dura)).eraseDups.map fun (regla, dura) =>
    Json.mkObj [
      ("rule", regla), ("kind", if dura then "hard" else "soft"),
      ("instances", (casos.filter (·.regla == regla)).length),
      ("failed", (faltas.filter (·.caso.regla == regla)).length)]

def responder (p : Peticion) : Json :=
  let faltas := p.toEstado.faltas
  let (nuevas, conocidas) : List Falta × Option (List (String × String)) := match p.before with
    | none => ([], none)
    | some antes => (perdidos antes p.toEstado, some (antes.faltas.map fun f => (f.caso.regla, f.caso.dice)))
  let esNueva (f : Falta) := conocidas.map fun ya => !ya.contains (f.caso.regla, f.caso.dice)
  let todas : List Falta := faltas ++ nuevas
  let grave := todas.any fun f => f.caso.dura && peorCerteza f.hechos == "CONFIRMED"
  Json.mkObj [
    ("contract", "dictamen-formal"), ("version", "1.0"), ("engine", "lean"), ("operation", p.operation),
    ("context_id", (p.context_id.map Json.str).getD .null),
    ("status", if grave then "failed" else if todas.isEmpty then "verified" else "warnings"),
    ("lean_version", Lean.versionString),
    ("checked", .arr (resumen p.casos faltas).toArray),
    ("violations", .arr (todas.map fun f => f.json (esNueva f)).toArray)]

end Ghostwriter
