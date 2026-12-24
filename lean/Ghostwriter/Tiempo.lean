/-!
# El tiempo: exigencias, cronologías y pruebas de que no hay ninguna

Casi todo lo que una historia exige del tiempo son diferencias: «esta escena empieza al menos tantos minutos después
que esa». Si una serie de exigencias da la vuelta y vuelve a la primera sumando más de cero, no hay cronología que las
cumpla. Buscar esa vuelta puede hacerlo cualquiera (`Buscar.lean`); aquí se demuestra que, si la hay, es definitiva.
-/

namespace Ghostwriter

/-- Lo que tiene un momento: el origen del tiempo, el principio de una escena o un nacimiento. -/
inductive Var where
  | cero
  | escena (id : String)
  | nace (quien : String)
  deriving DecidableEq, Hashable, Repr, Inhabited

/-- En qué minuto pasa cada cosa. -/
abbrev Cronologia := Var → Int

def valor (c : Cronologia) : Var → Int
  | .cero => 0
  | v => c v

def dia : Int := 1440

/-- 0, lunes; 6, domingo. -/
def diaDeLaSemana (minuto : Int) : Int := (minuto / dia - 1) % 7

/-- `a` pasa al menos `min` minutos después que `de`. -/
structure Dif where
  de : Var
  a : Var
  min : Int
  deriving DecidableEq, Repr, Inhabited

def Dif.vale (c : Cronologia) (d : Dif) : Prop := valor c d.de + d.min ≤ valor c d.a

instance (c : Cronologia) (d : Dif) : Decidable (d.vale c) := inferInstanceAs (Decidable (_ ≤ _))

def noAntesDe (v : Var) (minuto : Int) : Dif := { de := .cero, a := v, min := minuto }

def noDespuesDe (v : Var) (minuto : Int) : Dif := { de := v, a := .cero, min := -minuto }

/-! ## Exigencias que se combinan -/

/-- Lo que se le puede exigir al tiempo: diferencias y días de la semana, unidos con «y» y con «o». -/
inductive Formula where
  | si
  | no
  | dif (d : Dif)
  /-- `v` cae, o no, en ese día de la semana. -/
  | semana (v : Var) (cual : Int) (cae : Bool)
  | ambas (a b : Formula)
  | alguna (a b : Formula)
  deriving DecidableEq, Repr, Inhabited

instance : Coe Dif Formula := ⟨.dif⟩

namespace Formula

def vale (c : Cronologia) : Formula → Prop
  | si => True
  | no => False
  | dif d => d.vale c
  | semana v cual cae => decide (diaDeLaSemana (valor c v) = cual) = cae
  | ambas a b => a.vale c ∧ b.vale c
  | alguna a b => a.vale c ∨ b.vale c

def seSabe (c : Cronologia) : (f : Formula) → Decidable (f.vale c)
  | si => isTrue trivial
  | no => isFalse id
  | dif d => inferInstanceAs (Decidable (d.vale c))
  | semana v cual cae => inferInstanceAs (Decidable (decide (diaDeLaSemana (valor c v) = cual) = cae))
  | ambas a b => @instDecidableAnd _ _ (a.seSabe c) (b.seSabe c)
  | alguna a b => @instDecidableOr _ _ (a.seSabe c) (b.seSabe c)

instance (c : Cronologia) (f : Formula) : Decidable (f.vale c) := f.seSabe c

/-- «y», sin guardar lo que ya se sabe. -/
def y : Formula → Formula → Formula
  | no, _ | _, no => no
  | si, b => b
  | a, si => a
  | a, b => ambas a b

/-- «o», sin guardar lo que ya se sabe. -/
def o : Formula → Formula → Formula
  | si, _ | _, si => si
  | no, b => b
  | a, no => a
  | a, b => alguna a b

def todas (fs : List Formula) : Formula := fs.foldr y si

def algunas (fs : List Formula) : Formula := fs.foldr o no

/-- Lo contrario: una escena no va detrás de otra justo cuando va antes. -/
def niega : Formula → Formula
  | si => no
  | no => si
  | dif d => dif { de := d.a, a := d.de, min := 1 - d.min }
  | semana v cual cae => semana v cual !cae
  | ambas a b => o a.niega b.niega
  | alguna a b => y a.niega b.niega

variable {c : Cronologia}

@[simp] theorem vale_si : si.vale c ↔ True := Iff.rfl
@[simp] theorem vale_no : no.vale c ↔ False := Iff.rfl
@[simp] theorem vale_dif {d : Dif} : (dif d).vale c ↔ d.vale c := Iff.rfl
@[simp] theorem vale_ambas {a b : Formula} : (ambas a b).vale c ↔ a.vale c ∧ b.vale c := Iff.rfl
@[simp] theorem vale_alguna {a b : Formula} : (alguna a b).vale c ↔ a.vale c ∨ b.vale c := Iff.rfl

@[simp] theorem vale_y {a b : Formula} : (y a b).vale c ↔ a.vale c ∧ b.vale c := by
  unfold y; split <;> simp

@[simp] theorem vale_o {a b : Formula} : (o a b).vale c ↔ a.vale c ∨ b.vale c := by
  unfold o; split <;> simp

@[simp] theorem vale_todas {fs : List Formula} : (todas fs).vale c ↔ ∀ f ∈ fs, f.vale c := by
  induction fs with
  | nil => simp [todas]
  | cons f fs ih => simp only [todas, List.foldr_cons, vale_y, List.forall_mem_cons] at ih ⊢; rw [ih]

@[simp] theorem vale_algunas {fs : List Formula} : (algunas fs).vale c ↔ ∃ f ∈ fs, f.vale c := by
  induction fs with
  | nil => simp [algunas]
  | cons f fs ih => simp only [algunas, List.foldr_cons, vale_o] at ih ⊢; rw [ih]; simp

@[simp] theorem vale_niega {f : Formula} : f.niega.vale c ↔ ¬ f.vale c := by
  induction f with
  | si => simp [niega]
  | no => simp [niega]
  | dif d => simp only [niega, vale_dif, Dif.vale]; omega
  | semana v cual cae => cases cae <;> simp [niega, vale]
  | ambas a b iha ihb => simp only [niega, vale_o, iha, ihb, vale_ambas, Decidable.not_and_iff_not_or_not]
  | alguna a b iha ihb => simp only [niega, vale_y, iha, ihb, vale_alguna, not_or]

end Formula

/-! ## La vuelta imposible -/

/-- Las exigencias van una detrás de otra, de `v` a `w`. -/
def encadena : Var → List Dif → Var → Bool
  | v, [], w => v == w
  | v, d :: ds, w => d.de == v && encadena d.a ds w

def suma : List Dif → Int
  | [] => 0
  | d :: ds => d.min + suma ds

theorem recorrido (c : Cronologia) (w : Var) :
    ∀ (ds : List Dif) (v : Var), encadena v ds w → (∀ d ∈ ds, d.vale c) → valor c v + suma ds ≤ valor c w := by
  intro ds
  induction ds with
  | nil =>
    intro v enc _
    simp [encadena] at enc
    simp [suma, enc]
  | cons d ds ih =>
    intro v enc valen
    simp [encadena] at enc
    have esta := valen d (by simp)
    have resto := ih d.a enc.2 (fun e he => valen e (by simp [he]))
    simp only [Dif.vale, enc.1] at esta
    simp only [suma]
    omega

theorem vuelta_imposible (c : Cronologia) (v : Var) (ds : List Dif) (enc : encadena v ds v) (pasa : 0 < suma ds) :
    ¬ ∀ d ∈ ds, d.vale c := by
  intro valen
  have := recorrido c v ds v enc valen
  omega

/-! ## Un certificado: vueltas imposibles, caso por caso -/

/-- Lo que hay que enseñar para que no quede duda de que unas exigencias no caben juntas. -/
inductive Prueba where
  /-- Una de ellas ya es imposible. -/
  | nada
  /-- Unas cuantas dan una vuelta imposible. -/
  | vuelta (v : Var) (ds : List Dif)
  /-- Si se exigen dos cosas a la vez, se exige cada una. -/
  | parte (a b : Formula) (p : Prueba)
  /-- Si se exige una cosa u otra, no puede ser ni con la una ni con la otra. -/
  | casos (a b : Formula) (conUna conOtra : Prueba)
  /-- Lo que cae en un día de la semana cae en el de una semana o antes, o en el de la siguiente o después. -/
  | corte (v : Var) (cual semana : Int) (antes despues : Prueba)
  /-- Entre un lunes y un sábado hay cinco días, o doce, o diecinueve… pero no siete. -/
  | entreDias (u v : Var) (suyo cual semanas : Int) (cerca lejos : Prueba)
  deriving Inhabited

/-- Hasta cuándo dura ese día de esa semana. -/
def hastaEseDia (v : Var) (cual semana : Int) : Dif := noDespuesDe v ((7 * semana + cual + 1) * dia + dia - 1)

/-- Desde cuándo es el de la semana siguiente. -/
def desdeElSiguiente (v : Var) (cual semana : Int) : Dif := noAntesDe v ((7 * semana + cual + 8) * dia)

theorem cae_antes_o_despues {c : Cronologia} {v : Var} {cual : Int} (semana : Int)
    (cae : diaDeLaSemana (valor c v) = cual) :
    (hastaEseDia v cual semana).vale c ∨ (desdeElSiguiente v cual semana).vale c := by
  simp only [hastaEseDia, desdeElSiguiente, noAntesDe, noDespuesDe, Dif.vale, diaDeLaSemana, dia] at *
  simp only [valor] at *
  omega

/-- Lo más que hay entre dos días de la semana si median, como mucho, tantas semanas. -/
def comoMucho (u v : Var) (suyo cual semanas : Int) : Dif :=
  { de := v, a := u, min := -((7 * semanas + cual - suyo + 1) * dia - 1) }

/-- Lo menos que hay si median más. -/
def alMenos (u v : Var) (suyo cual semanas : Int) : Dif :=
  { de := u, a := v, min := (7 * semanas + cual - suyo + 6) * dia + 1 }

theorem cerca_o_lejos {c : Cronologia} {u v : Var} {suyo cual : Int} (semanas : Int)
    (caeU : diaDeLaSemana (valor c u) = suyo) (caeV : diaDeLaSemana (valor c v) = cual) :
    (comoMucho u v suyo cual semanas).vale c ∨ (alMenos u v suyo cual semanas).vale c := by
  simp only [comoMucho, alMenos, Dif.vale, diaDeLaSemana, dia] at *
  omega

/-- Comprueba un certificado. `sup`: lo que se exige y lo que se ha ido suponiendo. -/
def refuta : List Formula → Prueba → Bool
  | sup, .nada => sup.contains .no
  | sup, .vuelta v ds => ds.all (fun d => sup.contains (.dif d)) && encadena v ds v && decide (0 < suma ds)
  | sup, .parte a b p => sup.contains (.ambas a b) && refuta (a :: b :: sup) p
  | sup, .casos a b p q => sup.contains (.alguna a b) && refuta (a :: sup) p && refuta (b :: sup) q
  | sup, .corte v cual semana p q => sup.contains (.semana v cual true)
    && refuta (.dif (hastaEseDia v cual semana) :: sup) p && refuta (.dif (desdeElSiguiente v cual semana) :: sup) q
  | sup, .entreDias u v suyo cual semanas p q => sup.contains (.semana u suyo true) && sup.contains (.semana v cual true)
    && refuta (.dif (comoMucho u v suyo cual semanas) :: sup) p && refuta (.dif (alMenos u v suyo cual semanas) :: sup) q

/-- **Si el certificado pasa la comprobación, no hay ninguna cronología que cumpla todo lo que se exige.** -/
theorem no_hay_cronologia (p : Prueba) : ∀ exige : List Formula, refuta exige p →
    ¬ ∃ c : Cronologia, ∀ f ∈ exige, f.vale c := by
  induction p with
  | nada =>
    rintro sup ok ⟨c, cumple⟩
    exact cumple _ (List.contains_iff_mem.mp ok)
  | vuelta v ds =>
    rintro sup ok ⟨c, cumple⟩
    simp only [refuta, Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq] at ok
    exact vuelta_imposible c v ds ok.1.2 ok.2 fun d hd => cumple _ (List.contains_iff_mem.mp (ok.1.1 d hd))
  | parte a b p ih =>
    rintro sup ok ⟨c, cumple⟩
    simp only [refuta, Bool.and_eq_true] at ok
    have ab := cumple _ (List.contains_iff_mem.mp ok.1)
    exact ih _ ok.2 ⟨c, by simpa using ⟨ab.1, ab.2, cumple⟩⟩
  | casos a b p q ihp ihq =>
    rintro sup ok ⟨c, cumple⟩
    simp only [refuta, Bool.and_eq_true] at ok
    rcases cumple _ (List.contains_iff_mem.mp ok.1.1) with ha | hb
    · exact ihp _ ok.1.2 ⟨c, by simpa using ⟨ha, cumple⟩⟩
    · exact ihq _ ok.2 ⟨c, by simpa using ⟨hb, cumple⟩⟩
  | corte v cual semana p q ihp ihq =>
    rintro sup ok ⟨c, cumple⟩
    simp only [refuta, Bool.and_eq_true] at ok
    rcases cae_antes_o_despues semana (by simpa [Formula.vale] using cumple _ (List.contains_iff_mem.mp ok.1.1))
      with antes | despues
    · exact ihp _ ok.1.2 ⟨c, by simpa using ⟨antes, cumple⟩⟩
    · exact ihq _ ok.2 ⟨c, by simpa using ⟨despues, cumple⟩⟩
  | entreDias u v suyo cual semanas p q ihp ihq =>
    rintro sup ok ⟨c, cumple⟩
    simp only [refuta, Bool.and_eq_true] at ok
    rcases cerca_o_lejos semanas (by simpa [Formula.vale] using cumple _ (List.contains_iff_mem.mp ok.1.1.1))
      (by simpa [Formula.vale] using cumple _ (List.contains_iff_mem.mp ok.1.1.2)) with cerca | lejos
    · exact ihp _ ok.1.2 ⟨c, by simpa using ⟨cerca, cumple⟩⟩
    · exact ihq _ ok.2 ⟨c, by simpa using ⟨lejos, cumple⟩⟩

end Ghostwriter
