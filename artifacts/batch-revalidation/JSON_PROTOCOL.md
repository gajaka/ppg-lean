# JSON verification protocol

This amendment replaces the database oracle in the current executable example
at the user's request. The original design, `run-001.*`, `RESULT.md` and proof
receipt remain historical records. No old numerical result is rewritten.

Keep the same seven candidates, million-record fixture, twelve predicates and
same-account transfer contract. Keep the checked Lean source unchanged. Record
the new implementation before executing the new million-record run.

## Input and output

- Each actual candidate is serialized as JSONL, one object per posting, with
  exactly `transaction_id`, `account_id`, `amount_minor_units`, `event_time`.
- A separate JSON document records all original reference values, the fixed
  denomination and exact integer units. IDs and times must be natural numbers;
  account IDs and amounts may be mathematical integers, as in the Lean model.
- A standalone verifier reads only these two files. It imports neither the
  PPG selector nor the original evaluator and runs in a fresh Python process.
- It recomputes all twelve predicates. Its JSON output includes each flag,
  hashes of the actual per-predicate observations, input hashes, counts,
  duplicate-ID count, order violations and representative scalar values.
- Duplicate JSON keys, unknown/missing fields, fractional numbers, booleans,
  non-finite constants, negative transaction IDs/times and malformed reference
  maps must be rejected. Integer amounts and their sums have no 64-bit limit.
- Reference and verification documents remain beside the run report. Large
  JSONL snapshots are temporary by default; `--keep-snapshots` retains them for
  replay. Their exact bytes, SHA-256 hashes, record counts and retention status
  are recorded even when temporary snapshots are removed. Do not commit the
  million-record snapshots to the repository.

## Acceptance and scope

The standalone JSON verifier, full evaluator, PPG and equally informed direct
semantic baseline must agree on every admitted case. Wrong-account compensation
and a missing partition must still reject transfer. Preserve the original
changed-claim sets; do not change the fixture to improve an outcome. Abort on
any disagreement, unexpected admission or malformed input.

Tests must include signed/empty/duplicate records, malformed JSON boundaries,
integer amounts larger than signed 64-bit, all seven candidates and an actual
standalone-process replay. Keep measurement costs separate for serialization,
verification and selective checking. No performance superiority is inferred
from a single run. JSON is a transport/audit format, not a mathematical proof;
the independent implementation and input adapters remain outside Lean's proof.
