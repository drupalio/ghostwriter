import Ghostwriter.Casos
import Ghostwriter.Calendario

/-!
# Las leyes que el escritor pone a su mundo

Una ley se prueba con todos los nombres que pueden ocupar sus variables, y lo que pregunta se convierte en una exigencia
al tiempo: «tiene Leo la llave» en una escena es que se la dieran antes y nadie se la quitara entre medias. Así, si una
ley no se puede cumplir, hay un certificado, como con cualquier otra regla.
-/

namespace Ghostwriter

/-- Lo que se contesta a una pregunta de la ley. Puede que no se sepa: entonces no es ni cierto ni falso. -/
structure Respuesta where
  cierto : Formula
  falso : Formula
  /-- Si sale cierto, o falso, solo porque nadie cuenta otra cosa. -/
  callaCierto : Bool := false
  callaFalso : Bool := false
  /-- Las líneas en las que se apoya. -/
  hechos : List Origen := []

def Respuesta.negada (r : Respuesta) : Respuesta :=
  { r with cierto := r.falso, falso := r.cierto, callaCierto := r.callaFalso, callaFalso := r.callaCierto }

/-- Pasa si está escrito; si nadie lo cuenta, no pasa. -/
def Respuesta.escrito : Option Origen → Respuesta
  | some hecho => { cierto := .si, falso := .no, hechos := [hecho] }
  | none => { cierto := .no, falso := .si, callaFalso := true }

/-- Algo que se dice de alguien o de algo a partir de una escena, o desde el principio. -/
structure Dicho where
  escena : Option String
  sirve : Bool
  hecho : Origen

namespace Leyes

variable (h : Historia)

/-! ## Antes y después -/

/-- Una escena va antes que otra; las del mismo minuto, en el orden del libro. -/
def antes (una otra : String) : Formula :=
  if una == otra then .no
  else despues una otra (if (h.escena una).order < (h.escena otra).order then 0 else 1)

/-- Lo que va en la ficha, sin escena, vale desde el principio. -/
def antesDe (una : Option String) (otra : String) : Formula := (una.map (antes h · otra)).getD .si

def hasta (una : Option String) (otra : String) : Formula := if una == some otra then .si else antesDe h una otra

/-- Lo último que se dijo, de lo que `cuenta`, sirve. -/
def ultimoSirve (dichos : List Dicho) (cuenta : Option String → Formula) : Formula :=
  let puestos := dichos.zipIdx
  .algunas (puestos.filter (·.1.sirve) |>.map fun (d, i) =>
    let quita (otro : Dicho) (j : Nat) : Formula := .o (cuenta otro.escena).niega
      (if otro.escena == d.escena then (if j > i then .no else .si)
        else (d.escena.map (antesDe h otro.escena)).getD .no)
    .y (cuenta d.escena) (.todas ((puestos.filter (!·.1.sirve)).map fun (otro, j) => quita otro j)))

/-- La línea que lo dice, si se lee en el orden del libro. -/
def loDice (dichos : List Dicho) (en : String) : List Origen :=
  let puesto (d : Dicho) := (d.escena.map fun e => (h.escena e).order).getD (-1)
  let previos := dichos.filter fun d => puesto d ≤ (h.escena en).order
  let ultimo := previos.foldl (init := none) fun mejor d => match mejor with
    | some m => if puesto d < puesto m then some m else some d
    | none => some d
  (ultimo.map (·.hecho)).toList

/-! ## Lo que se puede preguntar -/

def losMismos (unos otros : List String) : Bool :=
  unos.length == otros.length && (unos.zip otros).all fun (a, b) => a == b || h.esLaMisma a b

def pasa (en nombre : String) (args : List String) : Option Origen :=
  (h.facts.happens.find? fun p => p.scene == en && p.name == nombre && losMismos h p.args args).map (·.toOrigen)

/-- «ocurre»: con quien se diga, si se dice alguien. -/
def ocurre (en suceso : String) (args : List String) : Option Origen :=
  (h.facts.happens.find? fun p => p.scene == en && p.name == "ocurre" && p.args.head? == some suceso
    && (args.isEmpty || p.args.length == 1 || losMismos h p.args.tail args)).map (·.toOrigen)

def presente (en quien : String) : Option Origen :=
  (h.facts.present.find? fun p => p.scene == en && h.esLaMisma p.who quien).map (·.toOrigen)

def dentro (en quien lugar : String) : Respuesta :=
  match presente h en quien, h.sitio en with
  | some esta, some sitio =>
    let vale := (h.rodean sitio.place).contains lugar
    { cierto := if vale then .si else .no, falso := if vale then .no else .si, hechos := [esta, sitio.toOrigen] }
  | _, _ => .escrito none

def tiene (en quien objeto : String) : Respuesta :=
  let ahora := pasa h en "coge" [quien, objeto] <|> pasa h en "usa" [quien, objeto]
    <|> (h.facts.happens.find? fun p => p.scene == en && p.name == "da" && losMismos h (p.args.drop 1) [objeto, quien]).map
      (·.toOrigen)
  if ahora.isSome then .escrito ahora else
  let suyo (holder : Option String) := (holder.map (h.esLaMisma · quien)).getD false
  let manos : List Dicho :=
    (h.facts.object_start.filter (·.object == objeto)).map
      (fun o => { escena := none, sirve := suyo o.holder, hecho := o.toOrigen })
    ++ (h.facts.object.filter fun o => o.object == objeto && o.action != "show").map
      (fun o => { escena := some o.scene, sirve := suyo o.holder, hecho := o.toOrigen })
  let loTiene := ultimoSirve h manos (antesDe h · en)
  { cierto := loTiene, falso := loTiene.niega, callaFalso := manos.isEmpty, hechos := loDice h manos en }

def muerto (en quien : String) : Respuesta :=
  let muertes := h.facts.death.filter fun m => h.esLaMisma m.who quien
  let loEsta := .algunas (muertes.map fun m => hasta h (some m.scene) en)
  { cierto := loEsta, falso := loEsta.niega, callaFalso := true, hechos := muertes.map (·.toOrigen) }

/-- Estar vivo no hay que contarlo. -/
def vivo (en quien : String) : Respuesta := { (muerto h en quien).negada with callaCierto := false }

/-- Si nada cuenta cómo lo supo, no lo sabe. -/
def sabe (en quien secreto : String) : Respuesta :=
  let formas := h.facts.knowledge.filter fun s =>
    s.mode != "uses" && s.secret == secreto && h.esLaMisma s.who quien
  let loSabe := .algunas (formas.map fun s => if s.mode == "always" then .si else despues s.scene en)
  { cierto := loSabe, falso := loSabe.niega, callaFalso := true, hechos := formas.map (·.toOrigen) }

/-- Si ya ha cumplido unos años: exacto si la escena tiene fecha y, si no, con unos días de margen. -/
def cumplidos (en quien : String) (anios : Int) : Respuesta :=
  let empieza := Var.escena en
  let nace := Var.nace quien
  let cumple := 365 * anios + anios / 4
  let ya : Formula := .dif { de := nace, a := empieza, min := (cumple + 2) * dia + 1 }
  let aunNo : Formula := .dif { de := empieza, a := nace, min := dia + 1 - (cumple - 2) * dia }
  match h.facts.date.find? (·.scene == en) with
  | some { windows := [(desde, hasta)], toOrigen, .. } =>
    let enFecha : Formula := .y (noAntesDe empieza desde) (noDespuesDe empieza hasta)
    let nacio (minuto : Int) := Calendario.haceAnios (minuto / dia) anios
    { cierto := .o ya (.y enFecha (noDespuesDe nace (nacio desde * dia)))
      falso := .o aunNo (.y enFecha (noAntesDe nace ((nacio hasta + 1) * dia)))
      hechos := toOrigen :: nacimiento }
  | _ => { cierto := ya, falso := aunNo, hechos := nacimiento }
where
  nacimiento := (h.facts.born.filter fun b => h.esLaMisma b.who quien).map (·.toOrigen)

/-- Todas las comparaciones se reducen a si ha cumplido ya unos años. -/
def edad (en quien : String) (op : String) (n : Decimal) : Respuesta :=
  let desde := cumplidos h en quien n.techo
  let pasados := cumplidos h en quien (n.suelo + 1)
  let igual := { desde with cierto := .y desde.cierto pasados.falso, falso := .o desde.falso pasados.cierto }
  match op with
  | "≥" => desde
  | "<" => desde.negada
  | ">" => pasados
  | "≤" => pasados.negada
  | "=" => igual
  | _ => igual.negada

def compara (op : String) (orden : Int) : Bool :=
  match op with
  | "≥" => orden ≥ 0
  | "<" => orden < 0
  | ">" => orden > 0
  | "≤" => orden ≤ 0
  | "=" => orden == 0
  | _ => orden != 0

/-- Lo último que se dijo, contando esta escena. -/
def propiedad (en cual deQuien op valor : String) (n : Option Decimal) : Respuesta :=
  let cumple (p : Propiedad) : Bool := match p.number, n with
    | some suyo, some otro => compara op (suyo.compara otro)
    | _, _ => compara op (if p.value == valor then 0 else 1)
  let dichos (sirve : Propiedad → Bool) : List Dicho :=
    (h.facts.property.filter fun p => p.name == cual && (p.subject == deQuien || h.esLaMisma p.subject deQuien)).map
      fun p => { escena := p.scene, sirve := sirve p, hecho := p.toOrigen }
  { cierto := ultimoSirve h (dichos cumple) (hasta h · en)
    falso := ultimoSirve h (dichos (!cumple ·)) (hasta h · en), hechos := loDice h (dichos cumple) en }

/-! ## Una ley con sus nombres puestos -/

abbrev Nombres := List (String × String)

def pon (n : Nombres) (x : String) : String := (n.lookup x).getD x

def responde (n : Nombres) (en : String) (l : Literal) : Respuesta :=
  let args := l.args.map (pon n)
  let valor := (l.value.map (pon n)).getD ""
  let r : Respuesta := match l.kind, args with
    | "happens", _ => .escrito (pasa h en l.name args)
    | "occurs", _ => .escrito (ocurre h en l.name args)
    | "present", [quien] => .escrito (presente h en quien)
    | "in", [quien, lugar] => dentro h en quien lugar
    | "has", [quien, objeto] => tiene h en quien objeto
    | "alive", [quien] => vivo h en quien
    | "dead", [quien] => muerto h en quien
    | "knows", [quien, secreto] => sabe h en quien secreto
    | "age", [quien] => edad h en quien (l.op.getD "=") (l.number.getD default)
    | "property", [deQuien] => propiedad h en l.name deQuien (l.op.getD "=") valor l.number
    | _, _ => { cierto := .no, falso := .no }
  if l.negated then r.negada else r

/-- Cómo se escribe, con los nombres puestos. -/
def seEscribe (n : Nombres) (l : Literal) : String :=
  " ".intercalate ((if l.negated then ["¬"] else []) ++ l.name :: l.args.map (pon n) ++ l.op.toList
    ++ (l.value.map (pon n)).toList)

def deLaClase (clase : String) : List String :=
  match clase with
  | "character" => h.entities.characters.filter fun p => h.entities.characters.find? (h.esLaMisma p) == some p
  | "object" => h.entities.objects
  | "place" => h.entities.places.map (·.name)
  | _ => h.entities.secrets

/-- Todas las formas de rellenar la ley; cada persona, con uno solo de sus nombres. -/
def rellenos (l : Ley) : List Nombres :=
  l.variables.foldl (init := [[]]) fun hechas v =>
    hechas.flatMap fun n => (deLaClase h v.kind).map fun nombre => n ++ [(v.name, nombre)]

/-- Las escenas en las que la ley cuenta. -/
def escenas : List String := (h.scenes.map (·.id)).filter fun id => !h.exenta "ley" id

variable (l : Ley) (n : Nombres)

def condiciones (en : String) : List Respuesta := l.condition.map (responde h n en)

def seDa (en : String) : Formula := .todas ((condiciones h l n en).map (·.cierto))

def conclusion (en : String) : Respuesta := responde h n en l.conclusion

/-- El plazo que empieza en una escena ha terminado cuando empieza la otra. -/
def fueraDePlazo (desde en : String) (plazo : Int) : Dif := despues desde en (h.dura desde + plazo + 1)

/-- Lo que empezó en una escena alcanza a la otra. -/
def sigue (desde en : String) : Formula :=
  if desde == en then .si
  else .y (antes h desde en) ((l.during.map fun plazo => (Formula.dif (fueraDePlazo h desde en plazo)).niega).getD .si)

/-- La conclusión llega a pasar, en la misma escena o después, y a tiempo. -/
def llegaAPasar (desde : String) (plazo : Int) : Formula :=
  .algunas ((h.scenes.map (·.id)).map fun en =>
    .y (conclusion h l n en).cierto (.y (hasta h (some desde) en) (Formula.dif (fueraDePlazo h desde en plazo)).niega))

/-! ## Las tres maneras de leer una ley -/

inductive Forma where
  /-- En cada escena en que vale la condición, vale la conclusión. -/
  | siempre
  /-- Desde que se da la condición, algo no puede pasar. -/
  | prohibe
  /-- Desde que se da la condición, algo tiene que pasar. -/
  | obliga
  deriving DecidableEq

def Literal.esSuceso (l : Literal) : Bool := l.kind == "happens" || l.kind == "occurs"

def forma (l : Ley) : Forma :=
  let alMomento := l.before.isNone && l.during.isNone && !Literal.esSuceso l.conclusion
  if alMomento || !l.condition.any Literal.esSuceso then .siempre
  else if l.conclusion.negated then .prohibe
  else .obliga

/-- El caso de que la ley no se rompa así; ninguno, si no hay manera de que se rompa. -/
def noSeRompe (rota : Formula) (k : Caso) : List Caso :=
  if rota = .no then [] else [{ k with condicion := .tiempo rota.niega }]

/-- `escrita`: si choca con algo escrito; si no, es que nadie lo cuenta, y se avisa sin acusar. -/
def caso (en : String) (otra : Option String) (escrita : Bool) (texto : String) (hechos : List Origen) : Caso :=
  let motivo := (l.explanation.map fun e => s!" ({e})").getD ""
  { regla := "law." ++ l.name, dura := escrita, entidad := n.head?.map (·.2), dice := s!"Por la ley «{l.name}»{motivo}: {texto}"
    hechos := l.toOrigen :: hechos, escenas := en :: otra.toList, condicion := .fija true
    aviso := " ".intercalate (l.id :: en :: n.map (·.2)) }

def siSeDa : String := " y ".intercalate (l.condition.map (seEscribe n))

def laCosa : String := seEscribe n { l.conclusion with negated := false }

/-- Ni la condición se da, ni la conclusión falla, solo porque nadie lo cuente. -/
def escrita (desde en : String) : Bool :=
  !((condiciones h l n desde).any (·.callaCierto)) && !(conclusion h l n en).callaFalso

def apoyos (desde en : String) : List Origen :=
  (conclusion h l n en).hechos ++ (condiciones h l n desde).flatMap (·.hechos)

def siempre (en : String) : List Caso :=
  if seDa h l n en = .no then [] else
  let debia := if l.conclusion.negated then s!"no puede ser «{laCosa l n}», y lo es"
    else s!"tendría que ser «{laCosa l n}», y no lo es"
  noSeRompe (.y (seDa h l n en) (conclusion h l n en).falso)
    (caso l n en none (escrita h l n en en) s!"en la escena {en} se cumple «{siSeDa l n}», así que {debia}" (apoyos h l n en en))

def prohibe (desde en : String) : List Caso :=
  if seDa h l n desde = .no then [] else
  let plazo := (l.during.map fun m => s!" durante {m} minutos").getD ""
  noSeRompe (.y (seDa h l n desde) (.y (sigue h l desde en) (conclusion h l n en).falso))
    (caso l n en (some desde) (escrita h l n desde en) (s!"desde «{siSeDa l n}» en la escena {desde} no puede pasar "
      ++ s!"«{laCosa l n}»{plazo}, y pasa en la escena {en}") (apoyos h l n desde en))

/-- Solo si hay plazo y se acaba: mientras no se acabe, todavía puede pasar. -/
def obliga (desde : String) : List Caso :=
  match l.before with
  | none => []
  | some plazo =>
    if seDa h l n desde = .no then [] else
    let seAcaba := .algunas ((h.scenes.map (·.id)).map fun en => fueraDePlazo h desde en plazo)
    noSeRompe (.y (seDa h l n desde) (.y seAcaba (llegaAPasar h l n desde plazo).niega))
      (caso l n desde none false (s!"tras «{siSeDa l n}» en la escena {desde} tenía que pasar «{laCosa l n}» antes de "
        ++ s!"{plazo} minutos, y no pasa a tiempo") ((condiciones h l n desde).flatMap (·.hechos)))

def deLaLey : List Caso :=
  (rellenos h l).flatMap fun n => match forma l with
    | .siempre => (escenas h).flatMap (siempre h l n)
    | .prohibe => (escenas h).flatMap fun en => (h.scenes.map (·.id)).flatMap fun desde => prohibe h l n desde en
    | .obliga => (escenas h).flatMap (obliga h l n)

def casos : List Caso := h.facts.law.flatMap (deLaLey h)

end Leyes
end Ghostwriter
