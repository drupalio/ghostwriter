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

/-- `a` pasa al menos `min` minutos después que `de`. -/
structure Dif where
  de : Var
  a : Var
  min : Int
  deriving DecidableEq, Repr, Inhabited

def Dif.vale (c : Cronologia) (d : Dif) : Prop := valor c d.de + d.min ≤ valor c d.a

instance (c : Cronologia) (d : Dif) : Decidable (d.vale c) := inferInstanceAs (Decidable (_ ≤ _))

/-- Una exigencia con alternativas: basta con que una se cumpla entera. -/
abbrev Alternativas := List (List Dif)

def Alternativas.vale (c : Cronologia) (k : Alternativas) : Prop := ∃ r ∈ k, ∀ d ∈ r, d.vale c

instance (c : Cronologia) (k : Alternativas) : Decidable (Alternativas.vale c k) :=
  inferInstanceAs (Decidable (∃ r ∈ k, ∀ d ∈ r, d.vale c))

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

/-! ## Un certificado: vueltas imposibles, alternativa por alternativa -/

/-- Lo que hay que enseñar para que no quede duda. `segun k ramas` va mirando las alternativas de `k`: en cada una
(`rama`) tiene que haber otra prueba, y `fin` dice que ya no quedan. -/
inductive Prueba where
  | vuelta (v : Var) (ds : List Dif)
  | segun (k : Alternativas) (ramas : Prueba)
  | rama (esta : Prueba) (demas : Prueba)
  | fin
  deriving Inhabited

/-- Comprueba un certificado. `quedan`: las alternativas que faltan por descartar, si se están mirando. -/
def refuta (exige : List Alternativas) : Option Alternativas → List Dif → Prueba → Bool
  | none, sup, .vuelta v ds => ds.all (sup.contains ·) && encadena v ds v && decide (0 < suma ds)
  | none, sup, .segun k ramas => exige.contains k && refuta exige (some k) sup ramas
  | some (r :: rs), sup, .rama esta demas => refuta exige none (r ++ sup) esta && refuta exige (some rs) sup demas
  | some [], _, .fin => true
  | _, _, _ => false

theorem refuta_bien (exige : List Alternativas) (c : Cronologia) (cumple : ∀ k ∈ exige, Alternativas.vale c k) :
    ∀ (p : Prueba) (quedan : Option Alternativas) (sup : List Dif), refuta exige quedan sup p →
      (∀ d ∈ sup, d.vale c) → match quedan with
        | none => False
        | some rs => ¬ Alternativas.vale c rs := by
  intro p
  induction p with
  | vuelta v ds =>
    intro quedan sup ok valen
    cases quedan with
    | none =>
      simp only [refuta, Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq] at ok
      exact vuelta_imposible c v ds ok.1.2 ok.2 (fun d hd => valen d (List.contains_iff_mem.mp (ok.1.1 d hd)))
    | some rs => cases rs <;> simp [refuta] at ok
  | segun k ramas ih =>
    intro quedan sup ok valen
    cases quedan with
    | none =>
      simp only [refuta, Bool.and_eq_true] at ok
      exact ih (some k) sup ok.2 valen (cumple k (List.contains_iff_mem.mp ok.1))
    | some rs => cases rs <;> simp [refuta] at ok
  | rama esta demas ihEsta ihDemas =>
    intro quedan sup ok valen
    cases quedan with
    | none => simp [refuta] at ok
    | some rs =>
      cases rs with
      | nil => simp [refuta] at ok
      | cons r rs =>
        simp only [refuta, Bool.and_eq_true] at ok
        rintro ⟨s, hs, valeS⟩
        rcases List.mem_cons.mp hs with rfl | hs
        · refine ihEsta none _ ok.1 (fun d hd => ?_)
          rcases List.mem_append.mp hd with hd | hd
          · exact valeS d hd
          · exact valen d hd
        · exact ihDemas (some rs) sup ok.2 valen ⟨s, hs, valeS⟩
  | fin =>
    intro quedan sup ok _
    cases quedan with
    | none => simp [refuta] at ok
    | some rs =>
      cases rs with
      | nil => rintro ⟨_, hr, _⟩; cases hr
      | cons => simp [refuta] at ok

/-- **Si el certificado pasa la comprobación, no hay ninguna cronología que cumpla todo lo que se exige.** -/
theorem no_hay_cronologia (exige : List Alternativas) (p : Prueba) (ok : refuta exige none [] p) :
    ¬ ∃ c : Cronologia, ∀ k ∈ exige, Alternativas.vale c k := by
  rintro ⟨c, cumple⟩
  exact refuta_bien exige c cumple p none [] ok (by simp)

end Ghostwriter
