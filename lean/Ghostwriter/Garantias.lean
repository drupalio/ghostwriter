import Ghostwriter.Reglas

/-!
# Qué se gana cuando el comprobador no encuentra nada

`Historia.fallos` es un programa. Estos teoremas dicen, sin nombrar el programa por dentro, qué es verdad de la
historia cuando no devuelve nada: son la razón de que esto se haga en Lean y no en otro lenguaje.
-/

namespace Ghostwriter

variable {h : Historia} {c : Cronologia}

/-- No quedan fallos justo cuando se cumple todo lo que exigen las reglas. -/
theorem sin_fallos : h.fallos c = [] ↔ ∀ k ∈ h.casos, k.condicion.cumple c = true := by
  simp [Historia.fallos, List.filter_eq_nil_iff]

theorem cumple_caso (ok : h.fallos c = []) {regla : Historia → List Caso} (de : regla ∈ Reglas.todas) {k : Caso}
    (hk : k ∈ regla h) : k.condicion.cumple c = true :=
  sin_fallos.mp ok k (List.mem_flatMap.mpr ⟨regla, de, hk⟩)

/-- **Nadie está en una escena que empieza después de aquella en la que muere.** -/
theorem nadie_vuelve_de_la_muerte (ok : h.fallos c = []) {m : Muerte} (hm : m ∈ h.facts.death) {p : Presencia}
    (hp : p ∈ h.facts.present) (misma : h.persona m.who = h.persona p.who) (otra : p.scene ≠ m.scene)
    (de_verdad : h.exenta "vida" m.scene = false) (sin_permiso : h.exenta "vida" p.scene = false) : c (.escena p.scene) ≤ c (.escena m.scene) := by
  have := cumple_caso ok (regla := Reglas.muertes) (by simp [Reglas.todas])
    (List.mem_flatMap.mpr ⟨m, List.mem_filter.mpr ⟨hm, by simp [de_verdad]⟩, List.mem_map.mpr
      ⟨p, List.mem_filter.mpr ⟨hp, by simp [Historia.esLaMisma, misma, otra, sin_permiso]⟩, rfl⟩⟩)
  simpa [Condicion.cumple, Alternativas.vale, despues, Dif.vale, valor] using this

/-- **Nadie muere en dos escenas distintas**: el comprobador no deja pasar ni un caso. -/
theorem una_sola_muerte (ok : h.fallos c = []) : Reglas.unaSolaMuerte h = [] := by
  rcases hs : Reglas.unaSolaMuerte h with _ | ⟨k, ks⟩
  · rfl
  · have hk : k ∈ Reglas.unaSolaMuerte h := by simp [hs]
    have cumple := cumple_caso ok (by simp [Reglas.todas]) hk
    obtain ⟨_, _, rfl⟩ := List.mem_map.mp hk
    simp [Condicion.cumple] at cumple

/-- **Los padres nacen al menos diez años antes que sus hijos.** -/
theorem los_padres_son_mayores (ok : h.fallos c = []) {f : Parentesco} (hf : f ∈ h.facts.parent) :
    c (.nace f.parent) + 3650 * dia ≤ c (.nace f.child) := by
  have := cumple_caso ok (regla := Reglas.parentescos) (by simp [Reglas.todas]) (List.mem_map.mpr ⟨f, hf, rfl⟩)
  simpa [Condicion.cumple, Alternativas.vale, Dif.vale, valor] using this

/-- **Nadie es su propio abuelo**, ni a la vez padre e hijo de otro: con dos pasos no se vuelve al principio. -/
theorem nadie_es_su_abuelo (ok : h.fallos c = []) {a b : Parentesco} (ha : a ∈ h.facts.parent) (hb : b ∈ h.facts.parent)
    (sigue : a.child = b.parent) : b.child ≠ a.parent := by
  intro vuelve
  have uno := los_padres_son_mayores ok ha
  have dos := los_padres_son_mayores ok hb
  rw [← sigue, vuelve] at dos
  simp only [dia] at uno dos
  omega

/-- **Una escena «tras» otra empieza cuando la otra ha acabado y ha pasado el plazo.** -/
theorem las_escenas_van_en_orden (ok : h.fallos c = []) {f : Tras} (hf : f ∈ h.facts.after)
    (sin_permiso : h.exenta "tiempo" f.scene = false) :
    c (.escena f.other) + (h.dura f.other + f.min) ≤ c (.escena f.scene) := by
  have := cumple_caso ok (regla := Reglas.sucesiones) (by simp [Reglas.todas])
    (List.mem_map.mpr ⟨f, List.mem_filter.mpr ⟨hf, by simp [sin_permiso]⟩, rfl⟩)
  simp only [Condicion.cumple, decide_eq_true_eq, Alternativas.vale, List.mem_singleton, exists_eq_left] at this
  simpa [despues, Dif.vale, valor] using
    this (despues f.other f.scene (h.dura f.other + f.min)) (by simp)

/-- Cambiar una historia sin añadir fallos no puede estropear una que estaba bien. -/
theorem reescribir_sin_romper {antes despues : Historia} {c c' : Cronologia} (bien : antes.fallos c = [])
    (nada_nuevo : ∀ k ∈ despues.fallos c', ∃ k' ∈ antes.fallos c, k'.dice = k.dice) : despues.fallos c' = [] := by
  rcases hs : despues.fallos c' with _ | ⟨k, ks⟩
  · rfl
  · obtain ⟨k', hk', _⟩ := nada_nuevo k (by simp [hs])
    simp [bien] at hk'

end Ghostwriter
