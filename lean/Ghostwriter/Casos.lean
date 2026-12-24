import Ghostwriter.Historia
import Ghostwriter.Tiempo

/-!
# Los casos

Una regla o una ley mira los hechos y da sus casos: lo que exige aquí, en esta historia, y con qué líneas.
-/

namespace Ghostwriter

inductive Condicion where
  /-- Una exigencia al tiempo. Se puede llegar a demostrar que ninguna cronología la cumple. -/
  | tiempo (exige : Formula)
  /-- Depende de en qué orden pasa todo lo demás. -/
  | segun (vale : Cronologia → Bool)

/-- Vale o no vale, sea cual sea la cronología. -/
def Condicion.fija (vale : Bool) : Condicion := .tiempo (if vale then .si else .no)

def Condicion.cumple (c : Cronologia) : Condicion → Bool
  | .tiempo exige => decide (exige.vale c)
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
  /-- Los casos que dicen lo mismo de otra manera: si fallan varios, se avisa del primero. -/
  aviso : String := dice

/-! ## Piezas para decir cuándo -/

/-- Una escena empieza al menos `min` minutos después que otra. -/
def despues (una otra : String) (min : Int := 0) : Dif := { de := .escena una, a := .escena otra, min }

/-- Cuándo pasa algo que puede no llevar escena: lo de la ficha vale desde el principio. -/
def cuando : Option String → Var
  | some id => .escena id
  | none => .cero

def pares (xs : List α) : List (α × α) :=
  match xs with
  | [] => []
  | x :: resto => resto.map (x, ·) ++ pares resto

end Ghostwriter
