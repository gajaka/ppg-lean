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

## Executed result

The default million-record run completed with all expected controls. Its
actual output is:

```text
POSTING BATCH: rows=1,000,000; accounts=4,096; denomination=SINGLE; units=integer
Initial certificates: 12/12; independent SQLite check: MATCH
partition_rewrite           rows=1,000,000  reuse=10; recheck=2       changed=C9  SQL=MATCH
schema_roundtrip            rows=1,000,000  reuse=12; recheck=0       changed=none  SQL=MATCH
compensating_update         rows=1,000,000  reuse=8; recheck=4        changed=C12  SQL=MATCH
late_append                 rows=1,000,001  reuse=0; recheck=12       changed=C1,C2,C4,C5,C9,C11,C12  SQL=MATCH
duplicate_delivery          rows=1,000,001  reuse=0; recheck=12       changed=C1,C2,C4,C5,C7,C9,C11,C12  SQL=MATCH
cross_account_offset        rows=1,000,000  REJECTED                  changed=C4,C12  SQL=MATCH
lost_partition              rows=  937,500  REJECTED                  changed=C1,C2,C4,C5,C6,C9,C10,C11,C12  SQL=MATCH
Result: all seven expected controls passed; PPG/direct scopes agree.
```

The compensating update changes transaction IDs **1** and **4097**, both on
account **4095**: `48371 -> 49371` and `66387 -> 65387` minor units. The net
change on that account is zero. Eight certificates survive, while the old
histogram certificate C12 is invalidated and reported. The other 999,998
records are checked unchanged by the output contract.

The cross-account control makes an offsetting update on different accounts.
The grand total still matches, but C4 (account balances) fails. Transfer is
rejected. C7 is ID uniqueness; C9 is chronological order. A changed claim is
not silently carried to the next snapshot. This is selective revalidation,
not a claim that all twelve old references still hold after every update.

See the [executed report](../../artifacts/batch-revalidation/RESULT.md),
[raw machine result](../../artifacts/batch-revalidation/run-001.json), and
[independent SQL implementation](../../tools/batch_revalidation.py).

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

To replay the additional Lean proof with the repository dependencies built:

```sh
mkdir -p .lake/build/lib/lean
lake env lean --root=examples/ledger-observables -o .lake/build/lib/lean/LedgerObservables.olean examples/ledger-observables/LedgerObservables.lean
lake env lean examples/ledger-observables/CompensatingUpdate.lean
```

The original ledger source is compiled as a standalone import. The additional
proof has six audited roots and uses only the standard logical axioms.
Imported PPG/Mathlib dependencies may be cached; no fresh full-library or
independent-kernel replay is claimed by the stored receipt.
