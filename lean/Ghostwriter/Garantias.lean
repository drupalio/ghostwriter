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
  simpa [Condicion.cumple, despues, Dif.vale, valor] using this

/-- **Nadie muere en dos escenas distintas**: el comprobador no deja pasar ni un caso. -/
theorem una_sola_muerte (ok : h.fallos c = []) : Reglas.unaSolaMuerte h = [] := by
  rcases hs : Reglas.unaSolaMuerte h with _ | ⟨k, ks⟩
  · rfl
  · have hk : k ∈ Reglas.unaSolaMuerte h := by simp [hs]
    have cumple := cumple_caso ok (by simp [Reglas.todas]) hk
    obtain ⟨_, _, rfl⟩ := List.mem_map.mp hk
    simp [Condicion.cumple, Condicion.fija] at cumple

/-- **Los padres nacen al menos diez años antes que sus hijos.** -/
theorem los_padres_son_mayores (ok : h.fallos c = []) {f : Parentesco} (hf : f ∈ h.facts.parent) :
    c (.nace f.parent) + 3650 * dia ≤ c (.nace f.child) := by
  have := cumple_caso ok (regla := Reglas.parentescos) (by simp [Reglas.todas]) (List.mem_map.mpr ⟨f, hf, rfl⟩)
  simpa [Condicion.cumple, Dif.vale, valor] using this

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
  simp only [Condicion.cumple, decide_eq_true_eq, Formula.vale_todas] at this
  simpa [despues, Dif.vale, valor] using this (.dif (despues f.other f.scene (h.dura f.other + f.min))) (by simp)

/-! ## Las leyes del escritor -/

theorem no_se_rompe {rota : Formula} {k : Caso} (cumple : ∀ k' ∈ Leyes.noSeRompe rota k, k'.condicion.cumple c = true) :
    ¬ rota.vale c := by
  unfold Leyes.noSeRompe at cumple
  split at cumple
  · next nunca => simp [nunca]
  · simpa [Condicion.cumple] using cumple _ (List.mem_singleton.mpr rfl)

theorem escena_que_cuenta {id : String} (de_aqui : id ∈ h.scenes.map (·.id)) (sin_permiso : h.exenta "ley" id = false) :
    id ∈ Leyes.escenas h := List.mem_filter.mpr ⟨de_aqui, by simp [sin_permiso]⟩

/-- **Una ley que vale siempre se cumple en todas las escenas**: con cualquier nombre, donde se da la condición no falla
la conclusión. -/
theorem la_ley_vale_siempre (ok : h.fallos c = []) {l : Ley} (hl : l ∈ h.facts.law) (es : Leyes.forma l = .siempre)
    {n : Leyes.Nombres} (hn : n ∈ Leyes.rellenos h l) {en : String} (de_aqui : en ∈ h.scenes.map (·.id))
    (sin_permiso : h.exenta "ley" en = false) (se_da : (Leyes.seDa h l n en).vale c) :
    ¬ (Leyes.conclusion h l n en).falso.vale c := by
  have todos : ∀ k ∈ Leyes.siempre h l n en, k.condicion.cumple c = true := fun k hk =>
    cumple_caso ok (regla := Leyes.casos) (by simp [Reglas.todas]) (List.mem_flatMap.mpr ⟨l, hl,
      List.mem_flatMap.mpr ⟨n, hn, by
        simp only [es]; exact List.mem_flatMap.mpr ⟨en, escena_que_cuenta de_aqui sin_permiso, hk⟩⟩⟩)
  unfold Leyes.siempre at todos
  split at todos
  · next nunca => simp [nunca] at se_da
  · have := no_se_rompe todos
    simp only [Formula.vale_y, not_and] at this
    exact this se_da

/-- **Lo que una ley prohíbe no pasa**: ni en la escena que lo prohíbe ni en ninguna a la que alcance. -/
theorem lo_prohibido_no_pasa (ok : h.fallos c = []) {l : Ley} (hl : l ∈ h.facts.law) (es : Leyes.forma l = .prohibe)
    {n : Leyes.Nombres} (hn : n ∈ Leyes.rellenos h l) {desde en : String} (de_aqui : desde ∈ h.scenes.map (·.id))
    (y_aqui : en ∈ h.scenes.map (·.id)) (sin_permiso : h.exenta "ley" en = false)
    (se_da : (Leyes.seDa h l n desde).vale c) (alcanza : (Leyes.sigue h l desde en).vale c) :
    ¬ (Leyes.conclusion h l n en).falso.vale c := by
  have todos : ∀ k ∈ Leyes.prohibe h l n desde en, k.condicion.cumple c = true := fun k hk =>
    cumple_caso ok (regla := Leyes.casos) (by simp [Reglas.todas]) (List.mem_flatMap.mpr ⟨l, hl,
      List.mem_flatMap.mpr ⟨n, hn, by
        simp only [es]
        exact List.mem_flatMap.mpr ⟨en, escena_que_cuenta y_aqui sin_permiso, List.mem_flatMap.mpr ⟨desde, de_aqui, hk⟩⟩⟩⟩)
  unfold Leyes.prohibe at todos
  split at todos
  · next nunca => simp [nunca] at se_da
  · have := no_se_rompe todos
    simp only [Formula.vale_y, not_and] at this
    exact this se_da alcanza

/-- Cambiar una historia sin añadir fallos no puede estropear una que estaba bien. -/
theorem reescribir_sin_romper {antes despues : Historia} {c c' : Cronologia} (bien : antes.fallos c = [])
    (nada_nuevo : ∀ k ∈ despues.fallos c', ∃ k' ∈ antes.fallos c, k'.dice = k.dice) : despues.fallos c' = [] := by
  rcases hs : despues.fallos c' with _ | ⟨k, ks⟩
  · rfl
  · obtain ⟨k', hk', _⟩ := nada_nuevo k (by simp [hs])
    simp [bien] at hk'

end Ghostwriter
