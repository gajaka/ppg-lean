import PPGraph.Repair.ObservableAlgebra
import PPGraph.Repair.SemanticHazards
import Mathlib.Data.Multiset.Sort
import Mathlib.Algebra.BigOperators.Group.Multiset.Basic

/-! An authored ledger example, outside the canonical PPGraph module inventory.
    All amounts are integer cents. C8 concerns final, not prefix, balances. -/
namespace LedgerObservables

structure Tx where
  id : ℕ
  account : ℤ
  amount : ℤ
  time : ℕ
  deriving DecidableEq, Repr

abbrev Ledger := List Tx

inductive Cert where
  | c1 | c2 | c3 | c4 | c5 | c6 | c7 | c8 | c9 | c10 | c11 | c12
  deriving DecidableEq, Fintype, Repr

inductive View where
  | amounts | count | pairs | accounts | active | ids | times | first

def ViewType : View → Type
  | .amounts => Multiset ℤ
  | .count => ℕ
  | .pairs => Multiset (ℤ × ℤ)
  | .accounts => Multiset ℤ
  | .active => Set ℤ
  | .ids => Multiset ℕ
  | .times => List ℕ
  | .first => Option Tx

def observe : (v : View) → Ledger → ViewType v
  | .amounts, xs => (xs.map Tx.amount : Multiset ℤ)
  | .count, xs => xs.length
  | .pairs, xs => (xs.map fun t => (t.account, t.amount) : Multiset (ℤ × ℤ))
  | .accounts, xs => (xs.map Tx.account : Multiset ℤ)
  | .active, xs => {a | a ∈ xs.map Tx.account}
  | .ids, xs => (xs.map Tx.id : Multiset ℕ)
  | .times, xs => xs.map Tx.time
  | .first, xs => xs.head?

def dependency : Cert → View
  | .c1 | .c3 | .c11 | .c12 => .amounts
  | .c2 => .count
  | .c4 | .c8 => .pairs
  | .c5 => .accounts
  | .c6 => .active
  | .c7 => .ids
  | .c9 => .times
  | .c10 => .first

def balance (ps : Multiset (ℤ × ℤ)) (a : ℤ) : ℤ :=
  (ps.map fun p => if p.1 = a then p.2 else 0).sum

def maximum (s : Multiset ℤ) : Option ℤ := (s.sort (· ≥ ·)).head?

def medianTwice (s : Multiset ℤ) : ℤ :=
  let xs := s.sort (· ≤ ·)
  xs[(xs.length - 1) / 2]?.getD 0 + xs[xs.length / 2]?.getD 0

def histogram (s : Multiset ℤ) (b : ℤ) : ℕ := (s.map (fun x => x / 100)).count b

structure References where
  total : ℤ
  count : ℕ
  maximum : Option ℤ
  balances : ℤ → ℤ
  counts : ℤ → ℕ
  active : Set ℤ
  first : Option Tx
  medianTwice : ℤ
  histogram : ℤ → ℕ

def meaning (r : References) : (c : Cert) → ViewType (dependency c) → Prop
  | .c1, s => s.sum = r.total
  | .c2, n => n = r.count
  | .c3, s => maximum s = r.maximum
  | .c4, ps => balance ps = r.balances
  | .c5, accts => (fun a => accts.count a) = r.counts
  | .c6, accts => accts = r.active
  | .c7, ids => ids.Nodup
  | .c8, ps => ∀ a, 0 ≤ balance ps a
  | .c9, times => times.Pairwise (· ≤ ·)
  | .c10, first => first = r.first
  | .c11, s => medianTwice s = r.medianTwice
  | .c12, s => histogram s = r.histogram

def sat (r : References) (c : Cert) (xs : Ledger) : Prop :=
  meaning r c (observe (dependency c) xs)

theorem factorization (r : References) (c : Cert) (xs : Ledger) :
    sat r c xs ↔ meaning r c (observe (dependency c) xs) := Iff.rfl

noncomputable def truthValue (r : References) (c : Cert) (xs : Ledger) : ℕ := by
  classical
  exact if sat r c xs then 1 else 0

theorem truthValue_in_projection (r : References) (c : Cert) :
    truthValue r c ∈ RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c)) := by
  classical
  exact ⟨(fun v => if meaning r c v then 1 else 0), rfl⟩

theorem fixed_projection {S T : Type} (q : S → T) (run : S → S)
    (h : ∀ s, q (run s) = q s) :
    RepairObservable.Fixed run (RepairObservable.projectionAlgebra (R := ℕ) q) := by
  rintro f ⟨g, rfl⟩
  funext s
  exact congrArg g (h s)

theorem transfer_via_PPG (r : References) (c : Cert) (xs ys : Ledger)
    (h : observe (dependency c) xs = observe (dependency c) ys) :
    sat r c xs ↔ sat r c ys := by
  classical
  have ho := RepairObservable.obsEq_of_projection_eq (R := ℕ) _ h
  have hv := RepairObservable.observable_test_congr _ (truthValue r c)
    (truthValue_in_projection r c) (fun n => n = 1) ho
  simpa [truthValue] using hv

def orderFree : Cert → Bool
  | .c9 | .c10 => false
  | _ => true

theorem perm_observation (c : Cert) (hc : orderFree c = true)
    {xs ys : Ledger} (h : xs.Perm ys) :
    observe (dependency c) xs = observe (dependency c) ys := by
  cases c
  case c1 | c3 | c11 | c12 => exact Quot.sound (h.map Tx.amount)
  case c2 => exact h.length_eq
  case c4 | c8 => exact Quot.sound (h.map fun t => (t.account, t.amount))
  case c5 => exact Quot.sound (h.map Tx.account)
  case c6 => exact Set.ext (fun _ => (h.map Tx.account).mem_iff)
  case c7 => exact Quot.sound (h.map Tx.id)
  case c9 | c10 => contradiction

theorem perm_transfer (r : References) (c : Cert) (hc : orderFree c = true)
    {xs ys : Ledger} (h : xs.Perm ys) : sat r c xs ↔ sat r c ys :=
  transfer_via_PPG r c xs ys (perm_observation c hc h)

def renameTx (e : ℤ ≃ ℤ) (t : Tx) : Tx := {t with account := e t.account}
def rename (e : ℤ ≃ ℤ) (xs : Ledger) : Ledger := xs.map (renameTx e)

def renameFixed : Cert → Bool
  | .c1 | .c2 | .c3 | .c7 | .c9 | .c11 | .c12 => true
  | _ => false

theorem rename_observation (e : ℤ ≃ ℤ) (c : Cert) (hc : renameFixed c = true)
    (xs : Ledger) : observe (dependency c) (rename e xs) = observe (dependency c) xs := by
  cases c <;> simp_all [renameFixed, dependency, observe, rename, renameTx,
    List.map_map, Function.comp_def] <;> rfl

theorem balance_rename (e : ℤ ≃ ℤ) (xs : Ledger) (a : ℤ) :
    balance (observe .pairs (rename e xs)) (e a) = balance (observe .pairs xs) a := by
  simp [balance, observe, rename, renameTx, Multiset.map_coe, List.map_map,
    Function.comp_def]

theorem counts_rename (e : ℤ ≃ ℤ) (xs : Ledger) (a : ℤ) :
    (observe .accounts (rename e xs)).count (e a) = (observe .accounts xs).count a := by
  simp only [observe, rename, Multiset.coe_count]
  simpa only [List.map_map, Function.comp_def, renameTx] using
    (List.count_map_of_injective (xs.map Tx.account) e e.injective a)

theorem active_rename (e : ℤ ≃ ℤ) (xs : Ledger) :
    observe .active (rename e xs) = e '' observe .active xs := by
  apply Set.ext
  intro a
  simp [observe, rename, renameTx, List.map_map, Function.comp_def,
    ← e.eq_symm_apply]

theorem first_rename (e : ℤ ≃ ℤ) (xs : Ledger) :
    observe .first (rename e xs) = (observe .first xs).map (renameTx e) := by
  exact List.head?_map

theorem nonnegative_rename (r : References) (e : ℤ ≃ ℤ) (xs : Ledger) :
    sat r .c8 (rename e xs) ↔ sat r .c8 xs := by
  change (∀ a, 0 ≤ balance (observe .pairs (rename e xs)) a) ↔
    (∀ a, 0 ≤ balance (observe .pairs xs) a)
  constructor
  · intro h a
    simpa only [balance_rename] using h (e a)
  · intro h a
    simpa only [e.apply_symm_apply] using
      (show 0 ≤ balance (observe .pairs (rename e xs)) (e (e.symm a)) by
        rw [balance_rename]; exact h _)

def transported (r : References) (e : ℤ ≃ ℤ) : References :=
  { r with balances := fun a => r.balances (e.symm a)
           counts := fun a => r.counts (e.symm a)
           active := e '' r.active
           first := r.first.map (renameTx e) }

theorem rename_all_transport (r : References) (e : ℤ ≃ ℤ) (xs : Ledger)
    (c : Cert) (h : sat r c xs) : sat (transported r e) c (rename e xs) := by
  cases c
  all_goals try { simpa [sat, meaning, dependency, transported, observe,
    rename, renameTx, List.map_map, Function.comp_def] using h }
  case c4 =>
    change balance (observe .pairs (rename e xs)) = _
    funext a
    have hp := balance_rename e xs (e.symm a)
    simp only [e.apply_symm_apply] at hp
    rw [hp]
    exact congrFun h (e.symm a)
  case c5 =>
    funext a
    have hp := counts_rename e xs (e.symm a)
    simp only [e.apply_symm_apply] at hp
    exact hp.trans (congrFun h (e.symm a))
  case c6 =>
    change observe .active (rename e xs) = e '' r.active
    rw [active_rename, show observe .active xs = r.active from h]
  case c8 => exact (nonnegative_rename _ e xs).mpr h
  case c10 =>
    change observe .first (rename e xs) = r.first.map (renameTx e)
    rw [first_rename, show observe .first xs = r.first from h]

def shardJoin : ℕ → ℕ → Ledger → Ledger
  | 0, _, xs => xs
  | d + 1, bit, xs =>
    let p := fun t : Tx => t.id / 2 ^ bit % 2 == 0
    shardJoin d (bit + 1) (xs.filter p) ++
      shardJoin d (bit + 1) (xs.filter fun t => !p t)

theorem shardJoin_perm (d bit : ℕ) (xs : Ledger) : (shardJoin d bit xs).Perm xs := by
  induction d generalizing bit xs with
  | zero => exact List.Perm.refl _
  | succ d ih =>
    simp only [shardJoin]
    exact (List.Perm.append (ih _ _) (ih _ _)).trans (List.filter_append_perm _ _)

inductive Edit where
  | amountSort | accountGroup | shardRejoin
  | relabel (e : ℤ ≃ ℤ)
  | deduplicate
  | append (t : Tx)

def run : Edit → Ledger → Ledger
  | .amountSort, xs => xs.mergeSort (fun a b => a.amount ≤ b.amount)
  | .accountGroup, xs => xs.mergeSort (fun a b => a.account ≤ b.account)
  | .shardRejoin, xs => shardJoin 3 0 xs
  | .relabel e, xs => rename e xs
  | .deduplicate, xs => xs.dedup
  | .append t, xs => xs ++ [t]

def renameReuse : Cert → Bool
  | .c8 => true
  | c => renameFixed c

def reuse : Edit → Cert → Bool
  | .amountSort => orderFree
  | .accountGroup => orderFree
  | .shardRejoin => orderFree
  | .relabel _ => renameReuse
  | .deduplicate => fun _ => false
  | .append _ => fun _ => false

def core : Finset Cert := Finset.univ
def safe (e : Edit) : Finset Cert := core.filter (fun c => reuse e c = true)
def selected (e : Edit) : Finset Cert := core \ safe e

theorem reuse_sound (r : References) (e : Edit) (c : Cert) (hc : reuse e c = true)
    (xs : Ledger) (h : sat r c xs) : sat r c (run e xs) := by
  cases e with
  | amountSort =>
    exact (perm_transfer r c hc (List.mergeSort_perm xs _).symm).mp h
  | accountGroup =>
    exact (perm_transfer r c hc (List.mergeSort_perm xs _).symm).mp h
  | shardRejoin =>
    exact (perm_transfer r c hc (shardJoin_perm 3 0 xs).symm).mp h
  | relabel e =>
    by_cases h8 : c = .c8
    · subst c; exact (nonnegative_rename _ e xs).mpr h
    · have hf : renameFixed c = true := by
        cases c <;> simp_all [reuse, renameReuse, renameFixed]
      exact (transfer_via_PPG r c _ _ (rename_observation e c hf xs).symm).mp h
  | deduplicate => simp [reuse] at hc
  | append _ => simp [reuse] at hc

theorem selected_covers_semantic_hazard (r : References) (e : Edit) :
    RepairSemanticHazard.scope (fun _ : Ledger => True) (sat r) core (run e) ⊆
      selected e := by
  apply RepairSemanticHazard.scope_subset_after_safe_removal _ _ _ _ _ _
    (RepairSemanticHazard.scope_subset_core _ _ _ _)
  intro c hc xs _ h
  exact reuse_sound r e c (Finset.mem_filter.mp hc).2 xs h

def asAction (e : Edit) : RepairHazard.Action Unit Ledger where
  reads := {()}
  writes := {()}
  run s _ := run e (s ())
  frame _ v hv := False.elim (hv (by cases v; simp))
  read_local s t h _ _ := congrArg (run e) (h () (by simp))

theorem fixed_permutation_views (op : Ledger → Ledger)
    (hp : ∀ xs, (op xs).Perm xs) (c : Cert) (hc : orderFree c = true) :
    RepairObservable.Fixed op (RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c))) :=
  fixed_projection _ _ (fun xs => perm_observation c hc (hp xs))

theorem fixed_amount_sort (c : Cert) (hc : orderFree c = true) :
    RepairObservable.Fixed (run .amountSort) (RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c))) :=
  fixed_permutation_views _ (fun xs => List.mergeSort_perm xs _) c hc

theorem fixed_account_group (c : Cert) (hc : orderFree c = true) :
    RepairObservable.Fixed (run .accountGroup) (RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c))) :=
  fixed_permutation_views _ (fun xs => List.mergeSort_perm xs _) c hc

theorem fixed_shard_rejoin (c : Cert) (hc : orderFree c = true) :
    RepairObservable.Fixed (run .shardRejoin) (RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c))) :=
  fixed_permutation_views _ (fun xs => shardJoin_perm 3 0 xs) c hc

theorem fixed_rename_views (e : ℤ ≃ ℤ) (c : Cert) (hc : renameFixed c = true) :
    RepairObservable.Fixed (rename e) (RepairObservable.projectionAlgebra
      (R := ℕ) (observe (dependency c))) :=
  fixed_projection _ _ (rename_observation e c hc)

theorem state_scope_covered (r : References) (e : Edit) :
    RepairSemanticHazard.scope (fun _ : RepairHazard.State Unit Ledger => True)
      (fun c s => sat r c (s ())) core (asAction e).run ⊆ selected e := by
  apply RepairSemanticHazard.scope_subset_after_safe_removal _ _ _ _ _ _
    (RepairSemanticHazard.scope_subset_core _ _ _ _)
  intro c hc s _ h
  exact reuse_sound r e c (Finset.mem_filter.mp hc).2 (s ()) h

theorem footprint_is_all (e : Edit) :
    RepairHazard.affected (fun _ : Cert => {()}) core (asAction e).writes = core := by
  ext c
  simp [RepairHazard.affected, asAction, core]

theorem selection_counts (e : ℤ ≃ ℤ) (t : Tx) :
    (selected .amountSort).card = 2 ∧ (selected .accountGroup).card = 2 ∧
    (selected .shardRejoin).card = 2 ∧ (selected (.relabel e)).card = 4 ∧
    (selected .deduplicate).card = 12 ∧ (selected (.append t)).card = 12 := by
  have hp : (core \ core.filter (fun c => orderFree c = true)).card = 2 := by decide
  have hr : (core \ core.filter (fun c => renameReuse c = true)).card = 4 := by decide
  have hf : (core \ core.filter (fun _ : Cert => false = true)).card = 12 := by decide
  exact ⟨hp, hp, hp, hr, hf, hf⟩

def certificateName : Cert → String
  | .c1 => "C1" | .c2 => "C2" | .c3 => "C3" | .c4 => "C4"
  | .c5 => "C5" | .c6 => "C6" | .c7 => "C7" | .c8 => "C8"
  | .c9 => "C9" | .c10 => "C10" | .c11 => "C11" | .c12 => "C12"

def certificateOrder : List Cert := [.c1, .c2, .c3, .c4, .c5, .c6,
  .c7, .c8, .c9, .c10, .c11, .c12]

theorem certificateOrder_complete (c : Cert) : c ∈ certificateOrder := by
  cases c <;> decide

def exportScope (e : Edit) : List Cert :=
  certificateOrder.filter (fun c => decide (c ∈ selected e))

theorem exportScope_exact (e : Edit) (c : Cert) :
    c ∈ exportScope e ↔ c ∈ selected e := by
  simp [exportScope, List.mem_filter, certificateOrder_complete]

def exportSelection (name : String) (e : Edit) : IO Unit :=
  IO.println ("LEDGER_SELECTION " ++ name ++ "=" ++
    String.intercalate "," ((exportScope e).map certificateName))

#eval exportSelection "E1" .amountSort
#eval exportSelection "E2" .accountGroup
#eval exportSelection "E3" .shardRejoin
#eval exportSelection "E4" (.relabel (Equiv.refl ℤ))
#eval exportSelection "E5" .deduplicate
#eval exportSelection "E6" (.append ⟨0, 0, 0, 0⟩)

#print axioms transfer_via_PPG
#print axioms perm_transfer
#print axioms balance_rename
#print axioms rename_all_transport
#print axioms shardJoin_perm
#print axioms reuse_sound
#print axioms selected_covers_semantic_hazard
#print axioms footprint_is_all
#print axioms selection_counts
#print axioms fixed_amount_sort
#print axioms fixed_account_group
#print axioms fixed_shard_rejoin
#print axioms fixed_rename_views
#print axioms state_scope_covered
#print axioms exportScope_exact

end LedgerObservables
