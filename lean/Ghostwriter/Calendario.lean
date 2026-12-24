/-!
# El calendario

Los días se cuentan desde el 1 de enero del año 1, que es el día 1.
-/

namespace Ghostwriter.Calendario

def bisiesto (anio : Int) : Bool := anio % 4 == 0 && (anio % 100 != 0 || anio % 400 == 0)

/-- Los días que hay antes de que empiece un año. -/
def antesDe (anio : Int) : Int := let n := anio - 1; 365 * n + n / 4 - n / 100 + n / 400

/-- En qué año cae un día. -/
def anioDe (dia : Int) : Int :=
  let cerca := dia * 400 / 146097 + 1
  if dia ≤ antesDe cerca then cerca - 1 else if antesDe (cerca + 1) < dia then cerca + 1 else cerca

/-- El mismo día, unos años antes. Lo que cae en 29 de febrero pasa al 28 si ese año no lo hay. -/
def haceAnios (dia anios : Int) : Int :=
  let anio := anioDe dia
  let otro := anio - anios
  if otro < 1 then 1 else
  let puesto := dia - antesDe anio
  if puesto ≤ 59 then antesDe otro + puesto
  else antesDe otro + puesto - (if bisiesto anio then 1 else 0) + (if bisiesto otro then 1 else 0)

-- 1 de enero de 1970, 29 de febrero de 2024 y 31 de diciembre de 2000
example : antesDe 1970 + 1 = 719163 := by decide
example : haceAnios 738945 1 = 738579 := by decide
example : haceAnios 738945 4 = 737484 := by decide
example : anioDe 730485 = 2000 ∧ anioDe 730486 = 2001 := by decide

end Ghostwriter.Calendario
