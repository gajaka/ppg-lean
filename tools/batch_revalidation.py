"""Technical, synthetic posting-batch scenario with an independent JSON-file verifier.

No customer data. One denomination, integer minor units, numeric identifiers.
Python/JSON adapters are not extracted or formally verified Lean programs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from tools.ledger_observables import (
    CERTS, CheckResult, Evaluator, InvalidEvidence, Ledger, References, Tx,
    VerifiedLedger, full_check, selective_check, shard_join, validate_ledger,
)

CASES = ("partition_rewrite", "schema_roundtrip", "compensating_update",
         "late_append", "duplicate_delivery", "cross_account_offset", "lost_partition")
CORRECTION_RECHECK = ("C3", "C10", "C11", "C12")


class StoredRowV2(NamedTuple):
    minor_units: int
    event_clock: int
    row_key: int
    account_key: int
    schema_version: int


def fixture(n: int, accounts: int = 4096) -> Ledger:
    return tuple(Tx(i, (i * 8191) % accounts, (i * 48271) % 100000 + 100,
                    1735689600000 + i) for i in range(n))


def schema_roundtrip(xs: Ledger) -> Ledger:
    stored = tuple(StoredRowV2(t.amount, t.time, t.id, t.account, 2) for t in xs)
    return tuple(Tx(t.row_key, t.account_key, t.minor_units, t.event_clock) for t in stored)


def compensate(xs: Ledger, left: int, right: int, delta: int) -> Ledger:
    if type(left) is not int or type(right) is not int or not 0 <= left < right < len(xs):
        raise ValueError("Correction indices must be distinct, ordered and in range")
    out = list(xs)
    out[left] = xs[left]._replace(amount=xs[left].amount + delta)
    out[right] = xs[right]._replace(amount=xs[right].amount - delta)
    return tuple(out)


def validate_correction(before: Ledger, after: Ledger, left: int, right: int,
                        delta: int) -> None:
    validate_ledger(after)
    if (type(delta) is not int or type(left) is not int or type(right) is not int
            or not 0 <= left < right < len(before)):
        raise InvalidEvidence("Correction parameters are outside the integer/window domain")
    if before[left].account != before[right].account:
        raise InvalidEvidence("Offsetting amounts on different accounts do not preserve account balances")
    if len(before) != len(after):
        raise InvalidEvidence("A compensating update must preserve the row count")
    for i, (old, new) in enumerate(zip(before, after)):
        expected = (old._replace(amount=old.amount + delta) if i == left else
                    old._replace(amount=old.amount - delta) if i == right else old)
        if new != expected:
            raise InvalidEvidence("Actual output differs from the registered two-posting update")


def candidate(name: str, xs: Ledger, accounts: int) -> Ledger:
    if name == "partition_rewrite": return shard_join(xs, depth=4)
    if name == "schema_roundtrip": return schema_roundtrip(xs)
    if name == "compensating_update": return compensate(xs, 1, 1 + accounts, 1000)
    if name == "late_append": return xs + (Tx(len(xs), 0, 5000, xs[0].time - 1),)
    if name == "duplicate_delivery": return xs + (xs[1],)
    if name == "cross_account_offset": return compensate(xs, 1, 2, 1000)
    if name == "lost_partition": return shard_join(xs, depth=4)[len(xs) // 16:]
    raise ValueError(name)


def check(origin: VerifiedLedger, name: str, after: Ledger, accounts: int,
          method: str) -> CheckResult:
    if method not in ("ppg", "direct"):
        raise ValueError(method)
    if name in ("partition_rewrite", "lost_partition"):
        return selective_check(origin, "E3", after, method)
    if name == "schema_roundtrip":
        validate_ledger(after)
        if after != origin.ledger:
            raise InvalidEvidence("Canonical business-row projection or row order changed")
        supported, evidence = frozenset(CERTS), "exact_canonical_projection_equality"
    elif name in ("compensating_update", "cross_account_offset"):
        right = 1 + accounts if name == "compensating_update" else 2
        validate_correction(origin.ledger, after, 1, right, 1000)
        if method == "ppg":
            supported = frozenset(c for c in CERTS if c not in CORRECTION_RECHECK)
        else:
            supported = frozenset(("C1", "C2", "C4", "C5", "C6", "C7", "C8", "C9"))
        evidence = "same_account_exact_two_posting_update"
    elif name in ("late_append", "duplicate_delivery"):
        validate_ledger(after)
        supported, evidence = frozenset(), "no_transfer_evidence"
    else:
        raise ValueError(name)
    reused = supported & origin.true_certificates
    evaluator = Evaluator(after)
    flags = {c: True if c in reused else evaluator.check(c, origin.refs) for c in CERTS}
    return CheckResult(flags, tuple(c for c in CERTS if c not in reused),
                       tuple(c for c in CERTS if c in reused), evidence)


ROW_FIELDS = ("transaction_id", "account_id", "amount_minor_units", "event_time")


def posting_document(transaction: Tx):
    return dict(zip(ROW_FIELDS, transaction))


def write_snapshot(xs: Ledger, path: Path):
    """Serialize actual rows, never selective flags or cached derived values."""
    validate_ledger(xs)
    digest, size = hashlib.sha256(), 0
    with path.open("xb") as output:
        for transaction in xs:
            raw = (json.dumps(posting_document(transaction), separators=(",", ":")) + "\n").encode("utf-8")
            digest.update(raw)
            size += len(raw)
            output.write(raw)
    return {"sha256": digest.hexdigest(), "bytes": size, "record_count": len(xs)}


def write_references(refs: References, path: Path) -> None:
    values = {
        "C1": refs.total, "C2": refs.count, "C3": refs.maximum,
        "C4": refs.balances, "C5": refs.counts, "C6": sorted(refs.active),
        "C7": True, "C8": True, "C9": True,
        "C10": posting_document(refs.first) if refs.first is not None else None,
        "C11": refs.median_twice, "C12": refs.histogram,
    }
    document = {"schema": "ppg-posting-references-v1", "denomination": "SINGLE",
                "amount_unit": "integer_minor_units", "values": values}
    with path.open("x", encoding="utf-8") as output:
        json.dump(document, output, sort_keys=True, separators=(",", ":"), allow_nan=False)
        output.write("\n")
