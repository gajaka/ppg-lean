# Posting-batch revalidation scenario

An explicitly authored engineering scenario, not customer banking data or a
production deployment. No person names: only transaction/account IDs. The
fixture contains 1,000,000 postings over 4,096 accounts in one denomination;
amounts are exact integer minor units and event timestamps are natural numbers.
The existing twelve certificate meanings are retained unchanged.

The substantive new operation is a compensating amount update: add delta to
one posting and subtract it from another posting on the SAME account. This
changes record contents and the amount multiset. It preserves the total and
every final account balance, as well as IDs, accounts, count and timestamps.
It does not justify retaining maximum/median/histogram/first-record references.
Expected conservative recheck set: C3, C10, C11, C12. C8 remains about final
balances, never prefix balances or a claim of regulatory/accounting correctness.

Fix seven candidates before running the large scenario:

| Candidate | Transfer contract | Expected outcome |
| --- | --- | --- |
| Sixteen-partition rewrite | Exact-record permutation | Recheck C9/C10 |
| Storage-schema round trip | Exact canonical business-row equality, including order | Reuse all twelve |
| Compensating same-account amount update | Exact two-leg correction and equal accounts | Recheck C3/C10/C11/C12 |
| Late posting append | No reuse evidence | Check all twelve; report changed claims |
| Duplicate delivery replay | No reuse evidence | Check all twelve; detect lost ID uniqueness |
| Cross-account offsetting corruption | Same-account contract fails despite unchanged grand total | Reject transfer; full oracle detects changed account balances |
| Lost partition | Permutation contract fails | Reject transfer; full oracle detects lost rows |

Use an independently implemented SQLite oracle for all twelve predicates on
every actual output, including exact median and signed histogram buckets. It
consumes no selective mask or cached post-change predicate values. SQLite's
bounded INTEGER arithmetic must be checked suitable for this fixture; Lean
and Python use unbounded integers. Both PPG and direct semantic transfer get
the same evidence and must agree. No claim of PPG-exclusive advantage.

Add a standalone Lean proof for the compensating update, importing the existing
ledger model unchanged. Prove fixed total and account-balance observables and
soundness of all eight transferred claims for arbitrary typed windows/deltas.
The Python adapter, SQLite implementation and simulated storage rewrite are
not thereby formally verified. Validate their actual output and retain this
trust boundary in the report.

This is a correctness/reuse scenario, not a new speed benchmark. Record actual
execution costs, but do not infer performance superiority from one run. Stop
if a reused true predicate becomes false, either oracle disagrees, or the
new Lean preservation proof cannot be completed. Preserve failed attempts.
Earlier frozen protocol and ledger studies remain unchanged.
