/-!
# Leer y escribir JSON

Lean ya trae el suyo, pero va con el compilador entero: con él, el validador ocupa 117 MB y con este, unos 3. Lee JSON
corriente y no pierde ni redondea ningún número.
-/

namespace Ghostwriter

/-- `cifras / 10^decimales`. -/
structure Decimal where
  cifras : Int
  decimales : Nat := 0
  deriving Inhabited

namespace Decimal

/-- Negativo, cero o positivo, según cuál sea mayor. -/
def compara (a b : Decimal) : Int := a.cifras * 10 ^ b.decimales - b.cifras * 10 ^ a.decimales

def suelo (a : Decimal) : Int := a.cifras / 10 ^ a.decimales

def techo (a : Decimal) : Int := -(-a.cifras / 10 ^ a.decimales)

end Decimal

inductive Json where
  | nulo
  | si_no (b : Bool)
  | numero (n : Decimal)
  | texto (s : String)
  | lista (xs : List Json)
  | objeto (campos : List (String × Json))
  deriving Inhabited

namespace Json

instance : Coe String Json := ⟨.texto⟩
instance : Coe Bool Json := ⟨.si_no⟩
instance : Coe Int Json := ⟨fun n => .numero { cifras := n }⟩
instance : Coe Nat Json := ⟨fun n => .numero { cifras := n }⟩

/-- El texto, o null si no hay. -/
def quiza (s : Option String) : Json := (s.map texto).getD nulo

/-! ## Leer -/

abbrev Lector := StateT (List Char) (Except String)

namespace Lector

/-- Salta los espacios y mira qué viene, sin gastarlo. -/
def mira : Lector (Option Char) := do
  modify (·.dropWhile (·.isWhitespace))
  return (← get).head?

def quita (cs : List Char) : Lector Unit := do
  unless cs.isPrefixOf (← get) do throw s!"falta «{String.ofList cs}» en «{String.ofList ((← get).take 20)}»"
  modify (·.drop cs.length)

def signo (c : Char) : Lector Unit := do
  let _ ← mira
  quita [c]

def coge : Lector Char := do
  match ← get with
  | c :: resto => set resto; return c
  | [] => throw "se acaba a medias"

def cifras : Lector (List Char) := do
  let (son, resto) := (← get).span (·.isDigit)
  set resto
  return son

def aNumero (cs : List Char) : Nat := cs.foldl (fun n c => n * 10 + (c.toNat - '0'.toNat)) 0

/-- Si viene ese carácter, lo gasta. -/
def quizas (c : Char) : Lector Bool := do
  if (← get).head? == some c then modify (·.drop 1); return true
  return false

def numero : Lector Decimal := do
  let menos ← quizas '-'
  let enteras ← cifras
  if enteras.isEmpty then throw "un número sin cifras"
  let partes ← if ← quizas '.' then cifras else pure []
  let mut exponente : Int := 0
  if (← quizas 'e') || (← quizas 'E') then
    let atras ← quizas '-'
    let _ ← quizas '+'
    exponente := (if atras then -1 else 1) * (aNumero (← cifras) : Int)
  let valor : Int := (if menos then -1 else 1) * (aNumero (enteras ++ partes) : Int)
  let lugar := exponente - partes.length
  return if lugar ≥ 0 then { cifras := valor * 10 ^ lugar.toNat } else { cifras := valor, decimales := (-lugar).toNat }

def hexadecimal : Lector Nat := do
  let mut n := 0
  for _ in [0:4] do
    let c := (← coge).toLower
    unless c.isDigit || ('a' ≤ c && c ≤ 'f') do throw "un \\u mal escrito"
    n := n * 16 + (if c.isDigit then c.toNat - '0'.toNat else c.toNat - 'a'.toNat + 10)
  return n

/-- Lo que va tras una barra. Los caracteres raros van en dos mitades. -/
def escapado : Lector Char := do
  match ← coge with
  | 'n' => return '\n'
  | 't' => return '\t'
  | 'r' => return '\r'
  | 'b' => return Char.ofNat 8
  | 'f' => return Char.ofNat 12
  | 'u' =>
    let una ← hexadecimal
    if 0xD800 ≤ una && una < 0xDC00 then
      quita ['\\', 'u']
      return Char.ofNat (0x10000 + (una - 0xD800) * 1024 + ((← hexadecimal) - 0xDC00))
    return Char.ofNat una
  | c => return c

/-- El resto de un texto, ya abiertas las comillas. -/
partial def hastaComillas (leido : String) : Lector String := do
  match ← coge with
  | '"' => return leido
  | '\\' => hastaComillas (leido.push (← escapado))
  | c => hastaComillas (leido.push c)

mutual

partial def valor : Lector Json := do
  match ← mira with
  | some '{' => return .objeto (← varios '{' '}' campo)
  | some '[' => return .lista (← varios '[' ']' valor)
  | some '"' => quita ['"']; return .texto (← hastaComillas "")
  | some 't' => quita "true".toList; return .si_no true
  | some 'f' => quita "false".toList; return .si_no false
  | some 'n' => quita "null".toList; return .nulo
  | _ => return .numero (← numero)

partial def campo : Lector (String × Json) := do
  signo '"'
  let nombre ← hastaComillas ""
  signo ':'
  return (nombre, ← valor)

/-- Varias cosas entre dos signos, separadas por comas. -/
partial def varios {α : Type} (abre cierra : Char) (una : Lector α) : Lector (List α) := do
  signo abre
  if (← mira) == some cierra then signo cierra; return []
  let mut leidas := [← una]
  while (← mira) == some ',' do
    signo ','
    leidas := (← una) :: leidas
  signo cierra
  return leidas.reverse

end

end Lector

def leido (texto : String) : Except String Json := do
  let (valor, resto) ← Lector.valor.run texto.toList
  unless resto.all (·.isWhitespace) do throw "sobra algo al final"
  return valor

/-! ## Escribir -/

def entreComillas (s : String) : String :=
  let c4 (n : Nat) := String.ofList ((Nat.toDigits 16 (0x10000 + n)).drop 1)
  let uno (c : Char) : String := match c with
    | '"' => "\\\""
    | '\\' => "\\\\"
    | c => if c.toNat < 32 then "\\u" ++ c4 c.toNat else c.toString
  "\"" ++ s.foldl (fun escrito c => escrito ++ uno c) "" ++ "\""

partial def escrito : Json → String
  | .nulo => "null"
  | .si_no b => toString b
  | .numero n => if n.decimales == 0 then toString n.cifras else s!"{n.cifras}e-{n.decimales}"
  | .texto s => entreComillas s
  | .lista xs => "[" ++ ",".intercalate (xs.map escrito) ++ "]"
  | .objeto campos => "{" ++ ",".intercalate (campos.map fun (k, v) => s!"{entreComillas k}:{escrito v}") ++ "}"

end Json

/-! ## De JSON a los tipos de la historia -/

class Leible (α : Type) where
  leer : Json → Except String α
  /-- Lo que vale un campo que no viene; sin esto, es un error. -/
  ausente : Option α := none

instance : Leible String := { leer := fun | .texto s => .ok s | _ => .error "se esperaba un texto" }
instance : Leible Bool := { leer := fun | .si_no b => .ok b | _ => .error "se esperaba true o false" }
instance : Leible Decimal := { leer := fun | .numero n => .ok n | _ => .error "se esperaba un número" }
instance : Leible Int :=
  { leer := fun | .numero { cifras, decimales := 0 } => .ok cifras | _ => .error "se esperaba un número entero" }

instance {α : Type} [Leible α] : Leible (List α) :=
  { leer := fun | .lista xs => xs.mapM Leible.leer | _ => .error "se esperaba una lista" }

instance {α : Type} [Leible α] : Leible (Option α) :=
  { leer := fun | .nulo => .ok none | j => some <$> Leible.leer j, ausente := some none }

instance {α β : Type} [Leible α] [Leible β] : Leible (α × β) :=
  { leer := fun | .lista [a, b] => return (← Leible.leer a, ← Leible.leer b) | _ => .error "se esperaba una pareja" }

def Json.dame {α : Type} [Leible α] (nombre : String) : Json → Except String α
  | .objeto campos => match campos.lookup nombre, Leible.ausente (α := α) with
    | some j, _ => (Leible.leer j).mapError (s!"{nombre}: " ++ ·)
    | none, some vale => .ok vale
    | none, none => .error s!"falta «{nombre}»"
  | _ => .error "se esperaba un objeto"

/-- `leible T [a, b]`: cómo se lee un `T` de un objeto con esos campos. Si falta alguno en la lista, no compila. -/
macro "leible " tipo:ident "[" campos:ident,* "]" : command => do
  let campos := campos.getElems
  let nombres := campos.map fun c => Lean.quote (c.getId.toString (escape := false))
  `(instance : Leible $tipo := { leer := fun j => do return { $[$campos:ident := ← Json.dame $nombres j],* } })

end Ghostwriter
