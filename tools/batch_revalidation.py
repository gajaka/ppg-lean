"""Technical, synthetic posting-batch scenario with an independent SQL oracle.

No customer data. One denomination, integer minor units, numeric identifiers.
Python/SQLite adapters are not extracted or formally verified Lean programs.
"""
from __future__ import annotations

import sqlite3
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


def sql_check(xs: Ledger, refs: References) -> dict[str, bool]:
    """Recompute every predicate in SQL, consuming no PPG mask or after-values."""
    if sqlite3.sqlite_version_info < (3, 25, 0):
        raise RuntimeError("The SQL oracle requires SQLite window-function support")
    validate_ledger(xs)
    bound = 2**63 - 101
    if any(abs(v) > bound for t in xs for v in t):
        raise ValueError("Values exceed this SQL oracle's signed-64-bit domain")
    if len(xs) * max((abs(t.amount) for t in xs), default=0) > bound:
        raise ValueError("Intermediate SQL sums could overflow; oracle must not be used")
    db = sqlite3.connect(":memory:")
    try:
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("CREATE TABLE postings (ordinal INTEGER PRIMARY KEY, tx INTEGER, acct INTEGER, amount INTEGER, clock INTEGER)")
        db.executemany("INSERT INTO postings VALUES (?,?,?,?,?)",
                       ((i, t.id, t.account, t.amount, t.time) for i, t in enumerate(xs)))
        n, total, maximum, unique = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount),0), MAX(amount), COUNT(DISTINCT tx) FROM postings").fetchone()
        balances = tuple(db.execute(
            "SELECT acct, SUM(amount) FROM postings GROUP BY acct HAVING SUM(amount) <> 0 ORDER BY acct"))
        counts = tuple(db.execute("SELECT acct, COUNT(*) FROM postings GROUP BY acct ORDER BY acct"))
        unordered = db.execute("SELECT EXISTS(SELECT 1 FROM (SELECT clock, LAG(clock) OVER (ORDER BY ordinal) AS prior FROM postings) WHERE prior > clock)").fetchone()[0]
        first = db.execute("SELECT tx, acct, amount, clock FROM postings ORDER BY ordinal LIMIT 1").fetchone()
        if n:
            middle = [x[0] for x in db.execute(
                "SELECT amount FROM postings ORDER BY amount LIMIT ? OFFSET ?",
                (2 if n % 2 == 0 else 1, (n - 1) // 2))]
            median_twice = sum(middle) if n % 2 == 0 else 2 * middle[0]
        else:
            median_twice = 0
        histogram = tuple(db.execute("SELECT CASE WHEN amount >= 0 THEN amount/100 ELSE (amount-99)/100 END AS bucket, COUNT(*) FROM postings GROUP BY bucket ORDER BY bucket"))
        return {"C1": total == refs.total, "C2": n == refs.count,
                "C3": maximum == refs.maximum, "C4": balances == refs.balances,
                "C5": counts == refs.counts, "C6": frozenset(a for a, _ in counts) == refs.active,
                "C7": unique == n, "C8": all(v >= 0 for _, v in balances),
                "C9": not unordered, "C10": first == refs.first,
                "C11": median_twice == refs.median_twice, "C12": histogram == refs.histogram}
    finally:
        db.close()
