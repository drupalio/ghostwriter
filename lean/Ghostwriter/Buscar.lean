import Ghostwriter.Tiempo
import Std.Data.HashMap

/-!
# Buscar una cronología, o la prueba de que no la hay

Nada de lo que hay aquí hace falta creérselo: si encuentra una cronología, se comprueba; y si dice que no la hay, da un
certificado que se comprueba con `refuta`. Un fallo en la búsqueda puede dejar algo sin decidir, no decidirlo mal.
-/

namespace Ghostwriter

inductive Hallazgo where
  | imposible (prueba : Prueba)
  | posible (c : Cronologia)
  | sinDecidir
  deriving Inhabited

/-- Cuántas alternativas se prueban antes de rendirse. -/
def presupuesto : Nat := 4000

namespace Buscar

/-- O una cronología en la que valen todas, o una vuelta que suma más de cero (Bellman-Ford). -/
def resolver (ds : Array Dif) : Except (Var × List Dif) (Std.HashMap Var Int) := Id.run do
  let mut minuto : Std.HashMap Var Int := {}
  for d in ds do minuto := (minuto.insert d.de 0).insert d.a 0
  let mut por : Std.HashMap Var Dif := {}
  let mut empujada : Option Var := none
  for _ in [0:minuto.size + 1] do
    empujada := none
    for d in ds do
      let nuevo := minuto.getD d.de 0 + d.min
      if nuevo > minuto.getD d.a 0 then
        minuto := minuto.insert d.a nuevo
        por := por.insert d.a d
        empujada := some d.a
    if empujada.isNone then return .ok minuto
  -- sigue subiendo: hacia atrás se acaba entrando en la vuelta
  let mut v := empujada.getD .cero
  for _ in [0:minuto.size] do v := (por.getD v default).de
  let mut vuelta := []
  let mut aqui := v
  for _ in [0:minuto.size + 1] do
    let d := por.getD aqui default
    vuelta := d :: vuelta
    aqui := d.de
    if aqui == v then break
  return .error (v, vuelta)

def aCronologia (minuto : Std.HashMap Var Int) : Cronologia :=
  let cero := minuto.getD .cero 0
  fun v => minuto.getD v cero - cero

/-- Las exigencias que usa una prueba. -/
def usa : Prueba → List Dif
  | .vuelta _ ds => ds
  | .segun _ ramas => usa ramas
  | .rama esta demas => usa esta ++ usa demas
  | .fin => []

/-- Va probando las alternativas de lo que aún no se cumple. `sup`: lo que ya se ha supuesto. -/
partial def ramificar (varias : List Alternativas) (sup : Array Dif) : StateM Nat Hallazgo := do
  if (← get) == 0 then return .sinDecidir
  modify (· - 1)
  match resolver sup with
  | .error (v, ds) => return .imposible (.vuelta v ds)
  | .ok minuto =>
    let c := aCronologia minuto
    match varias.find? fun k => !decide (Alternativas.vale c k) with
    | none => return .posible c
    | some k =>
      let mut pruebas := []
      for r in k do
        match ← ramificar varias (sup ++ r) with
        | .imposible p =>
          -- si la prueba no usa nada de esta alternativa, vale para todas
          if (usa p).all fun d => sup.contains d then return .imposible p
          pruebas := p :: pruebas
        | otro => return otro
      return .imposible (.segun k (pruebas.foldl (fun demas p => .rama p demas) .fin))

end Buscar

/-- Una cronología para todo lo que se exige, o un certificado de que no la hay. -/
def buscar (exige : List Alternativas) : Hallazgo :=
  if exige.any (·.isEmpty) then .imposible (.segun [] .fin) else
  let (unicas, varias) := exige.partition (·.length == 1)
  match (Buscar.ramificar varias (unicas.flatMap (·.flatten)).toArray).run' presupuesto with
  | .imposible p =>
    let usadas := Buscar.usa p
    let hacenFalta := unicas.filter fun k => k.flatten.any usadas.contains
    .imposible (hacenFalta.foldl (fun p k => .segun k (.rama p .fin)) p)
  | otro => otro

/-- Las exigencias en las que se apoya un certificado. -/
def Prueba.exigencias : Prueba → List Alternativas
  | .vuelta _ _ => []
  | .segun k ramas => k :: ramas.exigencias
  | .rama esta demas => esta.exigencias ++ demas.exigencias
  | .fin => []

end Ghostwriter
