# JSON posting-batch verification: executed result

**1,000,000 postings, 4,096 numeric account IDs, seven unchanged candidate
operations.** All actual outputs were serialized as JSONL and read by eight
fresh verifier processes (initial snapshot plus seven changes). The executable
example has no database dependency. Reference values, complete independent
observations, flags and hash receipts are JSON documents.

The [protocol amendment](JSON_PROTOCOL.md) was committed at `0bd7fd8` before this
run. The checked implementation is `0b4e931`. The original source
fixture, twelve predicate meanings and seven candidate operations were kept.
[run-002.json](run-002.json) is the machine-readable run record; its associated
JSON files are in [run-002-json/](run-002-json/).

## Actual outcome

| Candidate | Rows after | Reused | Rechecked | Invalidated old references |
| --- | ---: | ---: | ---: | --- |
| `partition_rewrite` | 1000000 | 10 | 2 | C9 |
| `schema_roundtrip` | 1000000 | 12 | 0 | none |
| `compensating_update` | 1000000 | 8 | 4 | C12 |
| `late_append` | 1000001 | 0 | 12 | C1, C2, C4, C5, C9, C11, C12 |
| `duplicate_delivery` | 1000001 | 0 | 12 | C1, C2, C4, C5, C7, C9, C11, C12 |
| `cross_account_offset` | 1000000 | 0 | transfer rejected | C4, C12 |
| `lost_partition` | 937500 | 0 | transfer rejected | C1, C2, C4, C5, C6, C9, C10, C11, C12 |

These flags exactly match the historical candidate outcomes. The same-account
update changes two actual amounts by +1000 and -1000; eight claims survive,
four are rechecked, and C12 changes. Cross-account compensation rejects transfer
even though the grand total remains unchanged. Duplicate replay loses ID
uniqueness; losing a partition rejects permutation evidence. A rejected
transfer is not a successful zero-check result.

## What the JSON files contain

- [references.json](run-002-json/references.json): all original C1–C12 values,
  including complete account balance/count maps, active accounts and histogram.
- [compensating_update.verification.json](run-002-json/compensating_update.verification.json):
  all twelve recomputed observations and flags for the content-changing case.
- [cross_account_offset.verification.json](run-002-json/cross_account_offset.verification.json):
  unchanged C1 total and changed C4 balances, independently calculated.
- Each verification JSON binds itself to the exact JSONL input and reference
  JSON by SHA-256. The run record additionally hashes every verification file.

The independently authored [verifier](../../tools/verify_posting_json.py) imports
only the standard library and reads actual input files. It receives no PPG
mask, cached post-change values or evaluator objects. It uses strict object
fields and exact integers; duplicate keys, unknown/missing fields, decimals,
booleans, non-finite values and invalid ID/time domains are rejected. Its
arithmetic also supports amounts and sums beyond signed 64-bit. Full account
maps/observations are retained, not just a Boolean summary.

This run verified **7,937,502 JSON records**, totaling **773,994,537 bytes** across
eight snapshots, and evaluated **84 post-change predicates**, plus twelve on
the original snapshot. Full checking and both selective methods agree with
independent JSON verification in every admitted case. PPG and the equally
informed direct semantic method select identical scopes.

Large JSONL snapshots were temporary and removed after verification; the run
record marks them `snapshot_retained: false`, with no live snapshot path. All
reference/verification JSON files remain. Use `--keep-snapshots` with a new
output path to retain all eight full JSONL files and replay the standalone
verifier. Do not interpret retained hashes as access to removed data.

## Validation and costs

**29 tests pass**: eleven current scenario/JSON tests plus eighteen original
ledger tests. They cover signed, empty and duplicate data; all seven candidates;
amounts beyond 64-bit; malformed JSON and reference schemas; output overwrite
protection; and actual isolated-process replay. A small `--keep-snapshots`
end-to-end replay also completed before the million-record run.

Verification of every input/report hash and all observed values against the
reference JSON is recorded in [verification-002.json](verification-002.json).
Source hashes match the committed implementation. Existing Lean proofs and
original frozen ledger/protocol results remain byte-identical. This transport
change did not recompile Lean; its proof boundary remains unchanged.

Serialization across all snapshots took **22.550 seconds**; independent
verification processes took **37.352 seconds** including process
startup. Initial generation/certification/digest took **2.250
seconds**, and the seven complete case executions took
**71.895 seconds**. Per-case costs are in
[run-002.csv](run-002.csv). These are single-run diagnostic costs, not a speed
comparison with the earlier database implementation or a performance advantage.

The workload remains synthetic, single-denomination and about final balances.
It does not certify a banking deployment, running balances, regulatory validity
or the economic correctness of a correction. JSON and Python implementations
are not formally verified or extracted from Lean. The historical
[original report](RESULT.md) is preserved rather than rewritten.
