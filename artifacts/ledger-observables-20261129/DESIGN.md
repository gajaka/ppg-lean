# Ledger observable demonstration: design fixed before execution

This is an authored, synthetic demonstration requested by the user, separate
from both closed protocol studies. It tests a concrete instantiation of PPG's
observable interfaces, not discovery of a new algorithm or unique advantage
over equally informed semantic transfer.

Use integer cents, integer account identifiers, natural-number IDs/timestamps,
and twelve predicates with fixed references. C8 means nonnegative **final**
account balances, not nonnegative chronological running balances. C9 observes
the sequence of timestamps. C10 observes the entire first transaction.
The median is represented exactly as twice its value; empty median is zero,
empty maximum/first record are absent. Histograms use floor(amount/100) bins.

The six transformations are amount sort, account sort/grouping, lossless
eight-way binary sharding/rejoining, an integer-account translation bijection,
exact-record deduplication, and append. These are operations on data, not a
claim that a production distributed sharding implementation was verified.

| Edit | Coarse variable footprint | Proved-policy rechecks with fixed references |
| --- | --- | --- |
| E1 amount sort | all 12 | C9, C10 |
| E2 account grouping | all 12 | C9, C10 |
| E3 lossless shard/rejoin | all 12 | C9, C10 |
| E4 bijective account rename | all 12 | C4, C5, C6, C10 |
| E5 deduplication | all 12 | all 12, conservative fallback |
| E6 append | all 12 | all 12, conservative fallback |

Thus E1–E4 give 48 versus **10**, not 9. With references transported explicitly,
E4 instead needs four reference transports; transports are not rechecks or
unchanged fixed-reference certificates. C8 is preserved by bijectivity even
though the named account/amount projection changes.

No claim is made that E5/E6 destroy every observation or predicate. Deduplication
preserves the set of accounts; deletion of zero-valued duplicates can preserve
the total and median. Append can preserve unique IDs, chronological sorting,
the first record and nonnegative balances. The fallback selects possible
checks conservatively, not the minimal exact hazard. A duplicate fixture's
initial unique-ID predicate is false and is not called an existing certificate.

Implementation and validation:

1. Lean: actual operations, observation-dependent predicates, permutation
   proofs, bijective transport, the existing PPG observable and semantic-scope
   interfaces, and soundness of every omitted check. No `sorry` or new axiom.
2. Python: immutable ledger records and references; an independently executed
   full check of all twelve predicates for every actual transformed output.
   The Python implementation is not extracted or formally verified Lean code.
3. For Python reuse, validate actual-output permutation with exact multiplicity
   counts, or exact pointwise bijective renaming. Charge this evidence check
   to PPG and the equal-information direct semantic baseline. Reject corrupt
   output rather than trusting a transformation name or a JSON proof label.
4. A deterministic 100,000-record unique-ID ledger (seed 20261129), with all
   twelve original predicates true. Each edit starts from that same ledger.
   Measure three repetitions in cyclic full/PPG/direct order. Shared source,
   reference and transformation work is reported separately; include evidence
   validation in each selective method and report proof construction/checking
   separately. Equal direct-semantic scope is expected, not a PPG-exclusive win.
5. Negative controls: changed sums/median/counts after chosen dedup/append
   examples, surviving predicates, false initial certificates, dropped or
   duplicated shards, amount mutation and non-bijective rename output.

Freeze this design before benchmark execution; keep all initial and failed
validation attempts. Stop on an omitted true-to-false predicate or a Lean
soundness gap. Correct implementation bugs transparently before acceptance.
