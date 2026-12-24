import Ghostwriter.Tiempo
import Std.Data.HashMap

/-!
# Buscar una cronología, o la prueba de que no la hay

Nada de lo que hay aquí hace falta creérselo: si encuentra una cronología, se comprueba; y si dice que no la hay, da un
certificado que se comprueba con `refuta`. Un fallo en la búsqueda puede dejar algo sin decidir, no decidirlo mal.
-/

namespace Ghostwriter

inductive Hallazgo where
  /-- Con las exigencias en las que se apoya la prueba. -/
  | imposible (prueba : Prueba) (usa : List Formula)
  | posible (c : Cronologia)
  | sinDecidir
  deriving Inhabited

/-- Cuántas veces se prueba antes de rendirse. -/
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

/-- Lo que hay dentro de una exigencia si se quitan los «y»: diferencias sueltas y cosas con alternativas. -/
def piezas : Formula → List Dif × List Formula
  | .si => ([], [])
  | .dif d => ([d], [])
  | .ambas a b => let (da, fa) := piezas a; let (db, fb) := piezas b; (da ++ db, fa ++ fb)
  | f => ([], [f])

/-- Una prueba que usa las piezas de `f`, puesta de forma que use `f`. -/
def cierra : Formula → Prueba × List Formula → Prueba × List Formula
  | .ambas a b, r =>
    let (p, usa) := cierra a (cierra b r)
    if usa.contains a || usa.contains b then (.parte a b p, .ambas a b :: usa.filter fun f => f != a && f != b)
    else (p, usa)
  | _, r => r

/-- Dos días de la semana que no pueden estar tan separados (o tan juntos) como los pone una cronología: cuál es el otro
y cuántas semanas median. -/
def malSeparados (c : Cronologia) (quedan : List Formula) (v : Var) (cual : Int) : Option (Var × Int × Int) :=
  quedan.findSome? fun
    | .semana u suyo true =>
      let semanas := ((valor c v - valor c u) / dia - cual + suyo) / 7
      if (comoMucho u v suyo cual semanas).vale c ∨ (alMenos u v suyo cual semanas).vale c then none
      else some (u, suyo, semanas)
    | _ => none

/-- Dos salidas para algo que la cronología de ahora no cumple: por lo que dice `por`, tiene que ser `a` o `b`. -/
structure Reparto where
  por : List Formula
  a : Formula
  b : Formula
  junta : Prueba → Prueba → Prueba

/-- Cómo repartir una exigencia que no se cumple. -/
def reparto (c : Cronologia) (quedan : List Formula) : Formula → Option Reparto
  | .alguna a b => some { por := [.alguna a b], a, b, junta := .casos a b }
  | .semana v cual true =>
    match malSeparados c quedan v cual with
    | some (u, suyo, semanas) => some {
        por := [.semana u suyo true, .semana v cual true], a := comoMucho u v suyo cual semanas
        b := alMenos u v suyo cual semanas, junta := .entreDias u v suyo cual semanas }
    | none =>
      let semana := (valor c v / dia - 1 - cual) / 7
      some { por := [.semana v cual true], a := hastaEseDia v cual semana, b := desdeElSiguiente v cual semana
             junta := .corte v cual semana }
  | _ => none

/-- ¿Se ve ya, sin repartir nada más, que `f` no cabe? -/
def noCabe (sup : Array Dif) (f : Formula) : Bool :=
  let (ds, fs) := piezas f
  fs.contains .no || !ds.isEmpty && (resolver (sup ++ ds)).isOk == false

/-- Los repartos que se miran antes de elegir uno: mirarlos todos, en un libro largo, tarda más que equivocarse. -/
def aLaVista : Nat := 12

/-- El que cierra antes: sin ninguna salida, con una o, si no, el primero. Así no se van probando semanas de una escena
que no tiene que ver con el choque. -/
def elMejor (sup : Array Dif) (repartos : List Reparto) : Option Reparto :=
  let mirados := (repartos.take aLaVista).map fun r => (r, noCabe sup r.a, noCabe sup r.b)
  let elegido := (mirados.find? fun (_, a, b) => a && b) <|> (mirados.find? fun (_, a, b) => a || b)
  (elegido.map (·.1)) <|> repartos.head?

mutual

/-- Mira si todo lo supuesto cabe. `sup`: las diferencias; `quedan`: lo que se puede cumplir de más de una manera. -/
partial def ramificar (sup : Array Dif) (quedan : List Formula) : StateM Nat Hallazgo := do
  if quedan.contains .no then return .imposible .nada [.no]
  if (← get) == 0 then return .sinDecidir
  modify (· - 1)
  match resolver sup with
  | .error (v, ds) => return .imposible (.vuelta v ds) (ds.map .dif)
  | .ok minuto =>
    let c := aCronologia minuto
    match quedan.filter fun f => !decide (f.vale c) with
    | [] => return .posible c
    | fallan =>
      match elMejor sup (fallan.filterMap (reparto c quedan)) with
      | some r => entre r sup quedan
      | none => return .sinDecidir

/-- Se prueba con las dos salidas de un reparto. -/
partial def entre (r : Reparto) (sup : Array Dif) (quedan : List Formula) : StateM Nat Hallazgo := do
  let { por, a, b, junta } := r
  match ← suponer a sup quedan with
  | .imposible p usa =>
    -- si la prueba no usa lo que se ha supuesto, vale para los dos casos
    unless usa.contains a do return .imposible p usa
    match ← suponer b sup quedan with
    | .imposible q usa' =>
      unless usa'.contains b do return .imposible q usa'
      return .imposible (junta p q) (por ++ usa.filter (· != a) ++ usa'.filter (· != b)).eraseDups
    | otro => return otro
  | otro => return otro

partial def suponer (f : Formula) (sup : Array Dif) (quedan : List Formula) : StateM Nat Hallazgo := do
  let (ds, fs) := piezas f
  match ← ramificar (sup ++ ds) (fs ++ quedan) with
  | .imposible p usa => let (p, usa) := cierra f (p, usa); return .imposible p usa
  | otro => return otro

end

end Buscar

/-- Una cronología para todo lo que se exige, o un certificado de que no la hay. -/
def buscar (exige : List Formula) : Hallazgo :=
  let (ds, fs) := exige.foldr (init := (#[], [])) fun f (ds, fs) =>
    let (suyas, otras) := Buscar.piezas f
    (ds ++ suyas, otras ++ fs)
  match (Buscar.ramificar ds fs).run' presupuesto with
  | .imposible p usa => let (p, usa) := exige.foldr Buscar.cierra (p, usa); .imposible p usa
  | otro => otro

end Ghostwriter
