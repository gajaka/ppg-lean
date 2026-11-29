# Ledger observable example

Twelve certificates, six data transformations, checked Lean preservation and
an executable 100,000-record comparison. The fixed-reference scope for E1–E4
is 48 footprint checks versus 10 PPG/direct-semantic checks. Account-reference
transport is a separate mode. See the [result and limitations](../../artifacts/ledger-observables/RESULT.md).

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
