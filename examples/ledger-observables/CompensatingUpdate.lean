import LedgerObservables

namespace BatchRevalidation
open LedgerObservables

/-- Two postings anywhere in a batch, with an explicit same-account contract. -/
structure Window where
  beforeRows : Ledger
  left : Tx
  middle : Ledger
  right : Tx
  afterRows : Ledger
  sameAccount : left.account = right.account

def rows (w : Window) : Ledger :=
  w.beforeRows ++ w.left :: (w.middle ++ w.right :: w.afterRows)

def adjust (delta : ℤ) (w : Window) : Window :=
  { w with left := {w.left with amount := w.left.amount + delta}
           right := {w.right with amount := w.right.amount - delta} }

def total (w : Window) : ℤ := (observe .amounts (rows w)).sum
def balances (w : Window) : ℤ → ℤ := balance (observe .pairs (rows w))

theorem contents_change (delta : ℤ) (w : Window) (hd : delta ≠ 0) :
    rows (adjust delta w) ≠ rows w := by
  intro h
  have hh := List.cons.inj (List.append_cancel_left h)
  have ha := congrArg Tx.amount hh.1
  change w.left.amount + delta = w.left.amount at ha
  exact hd (by omega)

theorem total_preserved (delta : ℤ) (w : Window) :
    total (adjust delta w) = total w := by
  simp [total, rows, adjust, observe]
  ring

theorem balance_preserved (delta : ℤ) (w : Window) (a : ℤ) :
    balances (adjust delta w) a = balances w a := by
  by_cases ha : w.right.account = a
  · simp [balances, balance, rows, adjust, observe, w.sameAccount, ha]
    ring
  · simp [balances, balance, rows, adjust, observe, w.sameAccount, ha]

theorem total_fixed (delta : ℤ) :
    RepairObservable.Fixed (adjust delta)
      (RepairObservable.projectionAlgebra (R := ℕ) total) :=
  fixed_projection _ _ (total_preserved delta)

theorem balances_fixed (delta : ℤ) :
    RepairObservable.Fixed (adjust delta)
      (RepairObservable.projectionAlgebra (R := ℕ) balances) :=
  fixed_projection _ _ (fun w => funext (balance_preserved delta w))

theorem observation_transfer {S T : Type} (q : S → T) (p : T → Prop)
    (s t : S) (h : q s = q t) : p (q s) ↔ p (q t) := by
  classical
  let f : S → ℕ := fun s => if p (q s) then 1 else 0
  have hf : f ∈ RepairObservable.projectionAlgebra (R := ℕ) q :=
    ⟨(fun x => if p x then 1 else 0), rfl⟩
  have he := RepairObservable.observable_test_congr _ f hf (fun n => n = 1)
    (RepairObservable.obsEq_of_projection_eq (R := ℕ) q h)
  simpa [f] using he

def shapeOnly : Cert → Bool
  | .c2 | .c5 | .c6 | .c7 | .c9 => true
  | _ => false

theorem shape_preserved (delta : ℤ) (w : Window) (c : Cert)
    (hc : shapeOnly c = true) :
    observe (dependency c) (rows (adjust delta w)) = observe (dependency c) (rows w) := by
  cases c <;> simp_all [shapeOnly, dependency, observe, rows, adjust,
    List.map_append] <;> rfl

def reusable : Cert → Bool
  | .c1 | .c2 | .c4 | .c5 | .c6 | .c7 | .c8 | .c9 => true
  | _ => false

def recheck : Finset Cert := core.filter (fun c => reusable c = false)

theorem reuse_sound (r : References) (delta : ℤ) (w : Window) (c : Cert)
    (hc : reusable c = true) (h : sat r c (rows w)) :
    sat r c (rows (adjust delta w)) := by
  cases c
  case c1 =>
    exact (observation_transfer total (fun x => x = r.total) _ _
      (total_preserved delta w).symm).mp h
  case c4 =>
    exact (observation_transfer balances (fun x => x = r.balances) _ _
      (funext (balance_preserved delta w)).symm).mp h
  case c8 =>
    exact (observation_transfer balances (fun b => ∀ a, 0 ≤ b a) _ _
      (funext (balance_preserved delta w)).symm).mp h
  case c3 | c10 | c11 | c12 => contradiction
  all_goals
    exact (transfer_via_PPG r _ _ _ (shape_preserved delta w _ rfl).symm).mp h

theorem semantic_scope_covered (r : References) (delta : ℤ) :
    RepairSemanticHazard.scope (fun _ : Window => True)
      (fun c w => sat r c (rows w)) core (adjust delta) ⊆ recheck := by
  apply RepairSemanticHazard.scope_minimal
  intro c _ hn w _ h
  have hc : reusable c = true := by
    simpa [recheck, core] using hn
  exact reuse_sound r delta w c hc h

theorem recheck_count : recheck.card = 4 := by decide

#eval IO.println ("BATCH_CORRECTION_RECHECK=" ++ String.intercalate ","
  ((certificateOrder.filter (fun c => decide (c ∈ recheck))).map certificateName))

#print axioms total_fixed
#print axioms balances_fixed
#print axioms reuse_sound
#print axioms semantic_scope_covered
#print axioms recheck_count
#print axioms contents_change

end BatchRevalidation
