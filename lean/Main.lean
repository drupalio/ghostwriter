import Ghostwriter

/-! Lee un «estado-formal» por la entrada y escribe un «dictamen-formal» por la salida. -/

open Lean Ghostwriter in
def main : IO UInt32 := do
  let entrada ← (← IO.getStdin).readToEnd
  match Json.parse entrada >>= fromJson? (α := Peticion) with
  | .ok peticion =>
    IO.println (responder peticion).compress
    return 0
  | .error motivo =>
    IO.eprintln s!"no entiendo la petición: {motivo}"
    return 2
