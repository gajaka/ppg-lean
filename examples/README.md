# Examples

| Example | What it demonstrates |
| --- | --- |
| [Large posting-batch revalidation](ledger-observables/README.md) | One million postings; partition/schema changes, compensating updates, late events and corrupted outputs; Lean preservation proofs and independent JSONL/JSON verification in a separate process. |

Run from the repository root (Python 3.9+, standard library only):

```sh
python3 examples/ledger-observables/batch_demo.py --output /tmp/posting-batch-review.json
```

The fixture uses only numeric transaction/account identifiers. The dataset is
synthetic and all amounts use one denomination in exact integer minor units.

Add `--keep-snapshots` to retain the full JSONL inputs for independent replay.
Reference and verification JSON files are retained beside the report by default.
