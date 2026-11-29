# Large posting-batch revalidation: executed result

**1,000,000 postings, 4,096 numeric account IDs, seven fixed candidate changes.**
The independent SQLite implementation and Python full validation agree on all
twelve predicates for the initial batch and every candidate. No false predicate
was transferred. Both invalid evidence controls were rejected.

This is an authored synthetic engineering scenario, not customer data or a
production deployment. The operation contracts and seven candidates were
fixed in `DESIGN.md` at `f385783`, before the large run. Checked implementation
commit: `d38bfff`. Original frozen ledger/protocol studies were not rewritten.

## Content changes, not just a permutation

The source has exact integer amounts in one denomination. In the compensating
update, the following are the only changed records among one million:

| transaction_id | account_id | amount_before | amount_after | delta |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 4095 | 48371 | 49371 | +1000 |
| 4097 | 4095 | 66387 | 65387 | -1000 |

The subtotal of these postings remains **114758**. Every other record is
unchanged. Consequently the grand total and **every account's final balance**
remain fixed, although record contents and the amount distribution change.
The amount-multiset projection used in the earlier sort example is not fixed.
Here the useful fixed observations are the total and the account-balance
function: a genuinely coarser view of the changed amounts.

Lean proves this for arbitrary integer deltas and typed windows whose two
postings have the same account. It also proves the records change whenever
delta is nonzero. The same-account condition is a real premise checked against
the output contract, not an assumption that balances are already preserved.

Eight claims can be retained: C1, C2, C4, C5, C6, C7, C8 and C9. Maximum,
first-record, median and histogram references (C3/C10/C11/C12) are rechecked.
In this execution only C12 changes. A rechecked claim need not actually fail.
The old histogram result is reported as invalidated, not silently retained.

## Executed candidates

| Candidate | Rows after | Reused | Rechecked | Claims that no longer match the original reference |
| --- | ---: | ---: | ---: | --- |
| Sixteen-partition rewrite | 1000000 | 10 | 2 | C9 |
| Storage-schema round trip | 1000000 | 12 | 0 | none |
| Compensating same-account update | 1000000 | 8 | 4 | C12 |
| Late append | 1000001 | 0 | 12 | C1, C2, C4, C5, C9, C11, C12 |
| Duplicate delivery | 1000001 | 0 | 12 | C1, C2, C4, C5, C7, C9, C11, C12 |
| Cross-account offsetting corruption | 1000000 | 0 | transfer rejected | C4, C12 |
| Lost partition | 937500 | 0 | transfer rejected | C1, C2, C4, C5, C6, C9, C10, C11, C12 |

For rejected evidence, the selective scope is null, not a successful zero-check
result. Full independent SQL validation still runs on those outputs. Changed
claims describe differences from the original snapshot; this is not a claim
that every candidate may be admitted while retaining all twelve old references.

The cross-account control adds and subtracts the same amount on **different**
accounts. Grand total, row count, IDs and timestamps survive, but account
balances do not. A total-only control misses this problem. The same-account
guard rejects the claimed transfer and SQL independently reports C4 false.

## Proof and runtime evidence

`CompensatingUpdate.lean` imports the original ledger source unchanged. Its
six audited roots cover fixed total, fixed account balances, generic claim
preservation, semantic-hazard coverage, a four-claim recheck set and nonzero
content change. All use only `propext`, `Classical.choice` and/or `Quot.sound`.
Final compilation took **1.119 seconds**, using the matching prebuilt PPG/
Mathlib dependency cache and a fresh compilation of the original ledger import.
No full fresh library build or independent-kernel replay is claimed. Initial
authoring diagnostics are retained separately from accepted proof evidence.

The runtime validates exact output multiplicities for partitioning, ordered
canonical-row equality for schema changes, and the actual two-record delta/
same-account/unchanged-other-fields contract for compensating updates. It
does not accept a transformation name as evidence. Python and storage adapters
are not extracted or formally verified Lean code.

The SQL oracle is an independently written implementation: it loads each
actual output into a new in-memory table and evaluates sums, account groups,
ID uniqueness, chronological order using `LAG`, first record, exact median
and signed histogram buckets. It consumes no PPG selection or cached
post-change predicate values. Integer-range and intermediate-sum bounds are
checked before using SQLite's signed-64-bit arithmetic. The Lean/Python model
uses unbounded integers. The run used Python 3.9.6 and SQLite 3.54.0.

**25 tests pass** (seven scenario tests plus eighteen original ledger tests).
They cover negative amounts/bucket boundaries, empty/duplicate data, SQL/Python
agreement, non-permutation compensation, incorrect account pairing, malformed
schema projections, changing an unrelated field and rejecting SQL overflow.

## Costs and interpretation

Initial generation/certification/digest took **2.222 seconds**, initial full SQL
checking **2.461 seconds**, and all seven candidate executions **36.279 seconds**.
Each candidate includes transformation, a fresh full SQL oracle, full Python
checking and both evidence-aware selective methods. Per-phase timings are in
`run-001.json` and `run-001.csv`; complete console output is in `run-001.log`.
These are diagnostic costs from one run, not a speed benchmark.

PPG and equally informed direct semantic transfer agree in every case. This
shows a sound conditional reuse mechanism for content-changing updates in
addition to permutations. It does not demonstrate PPG-exclusive superiority,
automatic discovery of observables, or correctness of a real banking system.
The denomination is fixed; C8 still means final balances, not running balances,
settlement rules, regulatory validity or economic correctness of an update.
