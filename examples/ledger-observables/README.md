# Rechecking transaction data after changes

Sorting transactions changes their order, but their total value stays the
same. This example shows which checks need to run again after a change and
which previous results can safely be kept. The rules for skipping checks
are proved in Lean.

Consider three transactions, with amounts in cents:

| Position | Original order | Sorted by amount |
| --- | --- | --- |
| 1 | Ana: +100 at 09:00 | Marko: +20 at 10:00 |
| 2 | Marko: +20 at 10:00 | Ana: +50 at 11:00 |
| 3 | Ana: +50 at 11:00 | Ana: +100 at 09:00 |

Before sorting, we checked that the total is 170 cents, there are three
transactions, and the account totals are 150 for Ana and 20 for Marko.
Sorting keeps exactly the same records, so those results can be kept.

Two other results need to be checked again: the transactions are no longer
in time order, and the first transaction has changed. The example uses
proved rules about what each change keeps unchanged to make this decision.

The full example has twelve checks, six kinds of change, and a test with
100,000 transactions. For the first four changes, it repeats 10 checks
instead of 48. A direct approach given the same preservation proofs can
skip the same checks. Renaming account references is handled separately
from keeping the original results unchanged. See the
[results and limitations](../../artifacts/ledger-observables/RESULT.md).

From the repository root, using Python 3.9 or newer and no extra dependencies:

```sh
python3 -m unittest tests.test_ledger_observables -v
python3 -m tools.run_ledger_observables --output /tmp/ledger-observable-review.json
```

The runner requires committed model/implementation inputs and refuses to
overwrite an existing output. Choose a fresh output path for each review run.
It includes exact output-evidence validation in selective timing and full
independent checking of every actual transformed output.

To check the proof from a checkout with the repository's Lean toolchain and
the PPG/Mathlib dependencies already built:

```sh
lake env lean examples/ledger-observables/LedgerObservables.lean
```

The recorded local Lean replay used the matching, byte-checked dependency
cache in the retained migration worktree:

```sh
cd /Users/gajaka/projects/ppg-lean-v4.37.0-rc1
lake env lean /Users/gajaka/projects/ppg-lean/examples/ledger-observables/LedgerObservables.lean
```

The source is compiled fresh; imported PPG/Mathlib dependencies are cached.
This standalone example is outside the canonical library inventory. It does
not modify the earlier protocol results or claim a newly replayed kernel audit.

The Python implementation is not formally verified or extracted from Lean.
The direct semantic baseline has identical evidence and produces identical
scope; differences between its three-trial timings and PPG are not a claim
of PPG-specific advantage.

The [publication record](../../artifacts/ledger-observables/PUBLICATION.md)
maps the original local research commits in the frozen receipts to their
published counterparts. Recorded benchmark outputs and source hashes remain
unchanged.

The result archive is now `artifacts/ledger-observables/`. Historical benchmark
input keys retain the original dated path recorded when those runs occurred;
the archived numerical results and proof receipts are unchanged.
