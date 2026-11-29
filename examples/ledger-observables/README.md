# Rechecking transaction data after changes

Sorting transactions changes their order, but their total value stays the
same. This example shows which checks need to run again after a change and
which previous results can safely be kept. The rules for skipping checks
are proved in Lean.

Run the [three-transaction example](demo.py) from the repository root:

```sh
python3 examples/ledger-observables/demo.py
```

It prints the actual records and check results:

```text
BEFORE SORTING
  #1 Ana   +100 cents at 09:00
  #2 Marko  +20 cents at 10:00
  #3 Ana    +50 cents at 11:00

AFTER SORTING BY AMOUNT
  #2 Marko  +20 cents at 10:00
  #3 Ana    +50 cents at 11:00
  #1 Ana   +100 cents at 09:00

RESULTS KEPT
  C1  Total: 170 -> 170 cents
  C2  Transaction count: 3 -> 3
  C4  Account totals: Ana=150, Marko=20 cents (unchanged)

CHECKS REPEATED
  C9  Transactions are in time order: FAIL (expected after sorting)
  C10  The first transaction is still #1: FAIL (expected after sorting)

WHY
  Every original record is still present exactly once; only the order changed.
  Results reused: 10 of 12
  Checks repeated: 2 (C9, C10)
  Extra full check: all 12 results match the selective result.
  Direct semantic transfer with the same evidence makes the same choice.
```

The two `FAIL` results are expected: sorting by amount breaks time order and
changes the first transaction. The example detects those changes while keeping
ten results that still hold. It runs an extra full check to confirm the
selective result; this extra check is a demonstration cross-check, not a
claimed skipped computation. The script exits successfully when they agree.

The full example has twelve checks, six kinds of change, and a test with
100,000 transactions. For the first four changes, it repeats 10 checks
instead of 48. A direct approach given the same preservation proofs can
skip the same checks. Renaming account references is handled separately
from keeping the original results unchanged. See the
[results and limitations](../../artifacts/ledger-observables/RESULT.md).

<details>
<summary>Full tests, benchmark and Lean proof</summary>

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

</details>
