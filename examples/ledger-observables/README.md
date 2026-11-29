# Revalidating a large posting batch

An authored engineering workload with **1,000,000 postings, 4,096 accounts**,
exact integer amounts and numeric transaction/account identifiers. The data is
synthetic, in one denomination. No customer identities or personal names.

```sh
python3 examples/ledger-observables/batch_demo.py --output /tmp/posting-batch-review.json
```

The command runs seven fixed candidates. It refuses to overwrite an existing
report; use a fresh output path. An independent SQLite implementation recomputes
all twelve predicates on every actual output and compares them with Python full
checking and the selective result.

The substantive case changes two amounts on the **same account** by `+delta`
and `-delta`. Record contents and the amount distribution change, while the
grand total and all final account balances remain fixed. This is not a
permutation argument. The [Lean proof](CompensatingUpdate.lean) establishes the
preserved observables and safely retains eight certificates; C3, C10, C11 and
C12 are rechecked. Some rechecked predicates may still be true.

| Candidate | Evidence required before reuse |
| --- | --- |
| Sixteen-partition rewrite | Exact-record multiset equality |
| Storage-schema round trip | Exact canonical business rows, including order |
| Compensating amount update | Same account, exact two-leg update, other fields unchanged |
| Late append | No reuse; check all twelve |
| Duplicate delivery | No reuse; check all twelve and detect duplicate IDs |
| Cross-account offset | Reject the same-account contract, even if the total is unchanged |
| Lost partition | Reject the permutation contract |

The comparison does not give PPG an artificial advantage: direct semantic
transfer receives the same evidence and must select the same checks. Diagnostic
times include actual evidence validation. This one run is not a performance
benchmark or a proof of an exclusive PPG advantage.

The twelve original meanings and Lean definitions are in
[LedgerObservables.lean](LedgerObservables.lean). The additional proof imports
that source unchanged. Amounts are mathematical integers in Lean/Python; this
SQLite oracle explicitly checks bounds needed for signed-64-bit arithmetic.
C8 concerns final balances, not chronological running balances or regulatory
correctness. The Python/storage/SQLite implementations are not formally verified.

The [scenario design](../../artifacts/batch-revalidation/DESIGN.md) fixes the
seven candidates before execution. The earlier six-edit, 100,000-record study
and its frozen measurements remain in
[the original report](../../artifacts/ledger-observables/RESULT.md).

For the current scenario tests:

```sh
python3 -m unittest tests.test_batch_revalidation tests.test_ledger_observables -v
```
