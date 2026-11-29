# Ledger observable demonstration: checked result

**The authored example works:** Lean proves that the registered selection
cannot omit a true-to-false certificate change, and full checking of every
actual output agrees with selective checking on 100,000 synthetic records.
PPG and equally informed direct semantic transfer select the same obligations.

This is a constructive demonstration, not a continuation of the closed Paxos/
Raft studies, a real deployment, or evidence of a PPG-exclusive algorithm.

## Scope and corrected counts

The design was committed at `c59088c`, before implementation and measurement.
The model has twelve predicates, eight typed observations and six actual
transformations. Exact cents avoid order-dependent floating-point sums.

| Edit | Variable footprint `F` | PPG `P` | Direct semantic `D` | Rechecked IDs |
| --- | ---: | ---: | ---: | --- |
| E1: sort by amount | 12 | 2 | 2 | C9, C10 |
| E2: group/sort by account | 12 | 2 | 2 | C9, C10 |
| E3: eight shards and lossless rejoin | 12 | 2 | 2 | C9, C10 |
| E4: bijective account rename | 12 | 4 | 4 | C4, C5, C6, C10 |
| E5: exact-record deduplication | 12 | 12 | 12 | all; conservative fallback |
| E6: append | 12 | 12 | 12 | all; conservative fallback |

For E1–E4 this is **48 versus 10**; for all six, **72 versus 34**. Counts
describe one validation of each edit, not the three repeated timing trials.
The table is exported by Lean itself and checked against both Python selectors.

C10 names the entire first record, including its account. Therefore E4 can
change C10 as well as C4–C6. C9 only observes timestamps and survives renaming.
C8 means nonnegative **final** balances; bijective renaming preserves it.
Permutation does not in general preserve nonnegative *running* balances, and
no such property is claimed. References remain fixed in the main table.

There is a separate proved and executable reference-transport mode. It rekeys
C4, C5, C6 and the account in C10's reference, then transfers all twelve
originally true certificates. This has **four reference transports and zero
rechecks**, not four unchanged certificates or three rechecks.

The footprint baseline treats the physical ledger as one variable, as in the
proposed example. A more informed field-aware or semantic method can do
better than that coarse baseline. `D` explicitly demonstrates this; equality
of `P` and `D` is the expected result, not hidden behind the footprint win.

## What Lean proves

The standalone [model](../../examples/ledger-observables/LedgerObservables.lean)
uses the existing `RepairObservable` and `RepairSemanticHazard` interfaces:

- Concrete twelve predicates factor through their declared typed observations.
- Amount sorting, account grouping and recursive eight-way sharding/rejoining
  are permutations. Their order-independent projection algebras are `Fixed`.
- Bijective account renaming fixes amounts, count, IDs and timestamp sequence;
  named balances/counts/active accounts/first records transform explicitly.
  Final nonnegative balances are proved invariant by reindexing.
- `reuse_sound` proves every omission sound for **all** typed ledgers,
  reference values and edit parameters, conditional on the old predicate.
- `state_scope_covered` connects the selector to the actual PPG semantic
  hazard over a one-variable `RepairHazard.Action`, with proved frame/read
  locality. `footprint_is_all` proves the declared footprint selects all 12.
- `selection_counts` checks the table, and `exportScope_exact` relates the
  executable exported IDs to the proved selected finite set.

Fresh compilation of this study succeeded in **2.144 seconds**. All **15 audited
roots** use only `propext`, `Classical.choice`, and/or `Quot.sound`; no `sorry`,
extra axiom or native-decide axiom occurs in the final model. Initial failed
authoring compilations are retained as diagnostics and are not certificates.

Imports used the existing matching Lean/Mathlib 4.37.0-rc1 migration cache.
The source and lock files were checked byte-identical to the main checkout.
This is not a fresh full-library build or a new independent-kernel replay.
Canonical PPGraph modules and their historical audit inventory are unchanged.

## Executable checks and trust boundary

Python is an independently written implementation of the model, **not extracted
or formally verified Lean code**. For each actual output, both selective methods
validate an exact-record multiset permutation, or the exact pointwise integer
account translation. They do not trust an operation name or a proof label.
Both reject floats, non-natural IDs/timestamps and malformed records before
reuse. A false initial predicate is never counted as a reusable certificate.

The full baseline and selective methods share the same efficient, lazily cached
predicate evaluator. Full validation shares aggregates and sorting rather than
repeating expensive work twelve times. The independent full run here means a
fresh evaluation of **all predicates** on each output, consuming no selection;
it is not a separately implemented second theorem checker.

**18 tests pass.** They include 1,452 exhaustive edit/method comparisons on 121
small ledgers, 360 signed/repeated/unsorted random-ledger comparisons, and explicit
expected-value and corrupt-output controls. See `safety-controls.json`.

- Lost/duplicated shards, changed amounts and collapsed account names are rejected.
- A duplicate fixture changes total, count, account aggregates, median and histogram.
  Its original C7 is false and is explicitly excluded from the certificate set.
- Zero-valued duplicates can leave total and median unchanged. Deduplication
  preserves the active-account set. Fallback-to-all is conservative, not exact.
- Append preserves several predicates in the measured fixture, including C7–C11.
  A selected predicate need not actually become false.
- Zero balances are normalized as functions: absent accounts and explicit zero
  balances are equivalent for C4, while C6 still distinguishes active accounts.
- A float-boundary control shows why exact types matter: integral float keys
  can compare equal to integer keys while their summed result rounds differently.
  The final implementation rejects that input instead of transferring C1.

## Measurements with all output checks charged

Final measurements: `benchmark-002.json`, implementation commit `72ec5af`.
Seed 20261129, 100,000 records, Python 3.9.6, ARM64; three cyclic-order repetitions
per method/edit. All 54 measured validations match the independent full result.

Median milliseconds for validation, **including input-domain validation for all
methods and actual-output evidence validation for PPG/direct**:

| Edit | Full | PPG | Direct semantic |
| --- | ---: | ---: | ---: |
| E1 | 59.466 | 48.825 | 50.257 |
| E2 | 83.417 | 59.827 | 59.144 |
| E3 | 80.715 | 55.521 | 55.486 |
| E4 | 74.263 | 72.262 | 72.321 |
| E5 | 69.992 | 70.320 | 70.382 |
| E6 | 69.786 | 69.716 | 69.768 |

The measured validation saving is visible for E1–E3. E4 saves predicate calls
but gives little elapsed-time improvement because output validation and named
account checks still scan the ledger. Do not infer a PPG/direct speed difference
from these small three-trial variations.

Transformation costs are common to every method and recorded separately:
12.535, 6.906, 51.742, 64.864, 6.474 and 0.288 ms for E1–E6. Per-edit
transform-plus-validation figures are included in the raw JSON. Common setup
costs were 64.601 ms generation, 134.378 ms initial certification and 32.008 ms
audit digest. Independent experiment-only full checks are recorded separately.
These measurements do not include proof authoring or a fresh dependency build;
the standalone proof compilation cost is reported above. No whole-study speedup
or production-scale generalization is claimed.

The initial `benchmark-001.json` is retained. It used the same typed fixture,
but preceded explicit Python domain guards. After reviewing that boundary, the
guards were added, tested and committed before the final `benchmark-002` run.
This was input-boundary hardening, not a change of model, projection or success
criterion. The final table uses the guarded implementation only.

## Interpretation

This example establishes a sound observable-based reduction over coarse
variable footprint in one common formal framework, with a measured validation
saving on a controlled executable workload. It also establishes **equal scope
with direct semantic transfer supplied with the same evidence**. It does not
establish mathematical or algorithmic exclusivity for PPG.

The recheck policy is a proved conservative cover, not the exact minimal hazard.
Real deployments, automatically discovering projections, and removing the
unverified Python trust boundary are further questions, not results of this run.
