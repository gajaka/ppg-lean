# Examples

| Example | What it demonstrates |
| --- | --- |
| [Rechecking transaction data after changes](ledger-observables/README.md) | Shows which checks need to run again when transactions are sorted, split into parts, or account names change. Includes Lean proofs and a 100,000-record test. |

Run the three-transaction example from the repository root:

```sh
python3 examples/ledger-observables/demo.py
```

For the first four changes, the example repeats 10 checks instead of 48.
The same preservation proofs let a direct approach keep the same results.
The example's README explains the idea with three transactions and links
to the proofs, executable checks, measurements and limitations.
