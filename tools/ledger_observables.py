"""Executable authored ledger example; Python is not extracted/verified Lean code.

Reuse requires both a previously true predicate and validation of the actual
transformed output. The full baseline shares expensive intermediate results.
All money is integer cents. C8 checks final balances, not running balances.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import islice
import random
from typing import NamedTuple, Optional


class Tx(NamedTuple):
    id: int
    account: int
    amount: int
    time: int


Ledger = tuple[Tx, ...]
CERTS = tuple(f"C{i}" for i in range(1, 13))
PERMUTATIONS = frozenset(("E1", "E2", "E3"))
DEPENDENCY = {
    "C1": "amounts", "C2": "count", "C3": "amounts", "C4": "pairs",
    "C5": "accounts", "C6": "active", "C7": "ids", "C8": "pairs",
    "C9": "times", "C10": "first", "C11": "amounts", "C12": "amounts",
}


def validate_ledger(xs: Ledger) -> None:
    """Enforce the Lean domain at the unverified Python input boundary."""
    if type(xs) is not tuple:
        raise ValueError("A ledger must be an immutable tuple")
    for t in xs:
        if type(t) is not Tx or any(type(x) is not int for x in t):
            raise ValueError("Every record must be Tx with four exact integer fields")
        if t.id < 0 or t.time < 0:
            raise ValueError("IDs and timestamps must be natural numbers")


@dataclass(frozen=True)
class References:
    total: int
    count: int
    maximum: Optional[int]
    balances: tuple[tuple[int, int], ...]
    counts: tuple[tuple[int, int], ...]
    active: frozenset[int]
    first: Optional[Tx]
    median_twice: int
    histogram: tuple[tuple[int, int], ...]


class Evaluator:
    """A common evaluator for full/selected checks, with shared derived data."""
    def __init__(self, xs: Ledger):
        self.xs = xs

    @cached_property
    def amounts(self):
        return tuple(t.amount for t in self.xs)

    @cached_property
    def ordered_amounts(self):
        return sorted(self.amounts)

    @cached_property
    def balances(self):
        balances = defaultdict(int)
        for t in self.xs:
            balances[t.account] += t.amount
        # Missing accounts and explicitly zero balances denote the same function.
        return {a: b for a, b in balances.items() if b != 0}

    @cached_property
    def counts(self):
        return Counter(t.account for t in self.xs)

    def median_twice(self):
        xs = self.ordered_amounts
        return xs[(len(xs) - 1) // 2] + xs[len(xs) // 2] if xs else 0

    def histogram(self):
        return tuple(sorted(Counter(x // 100 for x in self.amounts).items()))

    def check(self, c: str, r: References) -> bool:
        if c == "C1": return sum(self.amounts) == r.total
        if c == "C2": return len(self.xs) == r.count
        if c == "C3": return max(self.amounts, default=None) == r.maximum
        if c == "C4": return tuple(sorted(self.balances.items())) == r.balances
        if c == "C5": return tuple(sorted(self.counts.items())) == r.counts
        if c == "C6": return frozenset(self.counts) == r.active
        if c == "C7": return len({t.id for t in self.xs}) == len(self.xs)
        if c == "C8": return all(b >= 0 for b in self.balances.values())
        if c == "C9": return all(a.time <= b.time for a, b in zip(self.xs, islice(self.xs, 1, None)))
        if c == "C10": return (self.xs[0] if self.xs else None) == r.first
        if c == "C11": return self.median_twice() == r.median_twice
        if c == "C12": return self.histogram() == r.histogram
        raise ValueError(f"Unknown certificate {c}")


def references(xs: Ledger) -> References:
    validate_ledger(xs)
    e = Evaluator(xs)
    return References(sum(e.amounts), len(xs), max(e.amounts, default=None),
                      tuple(sorted(e.balances.items())), tuple(sorted(e.counts.items())),
                      frozenset(e.counts), xs[0] if xs else None,
                      e.median_twice(), e.histogram())


def full_check(xs: Ledger, r: References) -> dict[str, bool]:
    validate_ledger(xs)
    e = Evaluator(xs)
    return {c: e.check(c, r) for c in CERTS}


@dataclass(frozen=True)
class VerifiedLedger:
    ledger: Ledger
    refs: References
    true_certificates: frozenset[str]


def certify(xs: Ledger) -> VerifiedLedger:
    r = references(xs)
    flags = full_check(xs, r)
    return VerifiedLedger(xs, r, frozenset(c for c, good in flags.items() if good))


def shard_join(xs: Ledger, depth: int = 3, bit: int = 0) -> Ledger:
    if depth == 0:
        return xs
    left, right = [], []
    for t in xs:
        (left if t.id // 2**bit % 2 == 0 else right).append(t)
    return (shard_join(tuple(left), depth - 1, bit + 1)
            + shard_join(tuple(right), depth - 1, bit + 1))


def transform(edit: str, xs: Ledger, *, offset: int = 1000,
              transaction: Optional[Tx] = None) -> Ledger:
    if edit == "E1": return tuple(sorted(xs, key=lambda t: t.amount))
    if edit == "E2": return tuple(sorted(xs, key=lambda t: t.account))
    if edit == "E3": return shard_join(xs)
    if edit == "E4": return tuple(t._replace(account=t.account + offset) for t in xs)
    if edit == "E5": return tuple(reversed(dict.fromkeys(reversed(xs))))
    if edit == "E6":
        if transaction is None: raise ValueError("Append requires a transaction")
        return xs + (transaction,)
    raise ValueError(f"Unknown edit {edit}")


class InvalidEvidence(ValueError):
    pass


def validate_evidence(edit: str, before: Ledger, after: Ledger, offset: int) -> str:
    try:
        validate_ledger(after)
    except ValueError as exc:
        raise InvalidEvidence(str(exc)) from exc
    if type(offset) is not int:
        raise InvalidEvidence("Account translation requires an exact integer offset")
    if edit in PERMUTATIONS:
        if Counter(before) != Counter(after):
            raise InvalidEvidence("Actual output is not an exact-record permutation")
        return "validated_permutation"
    if edit == "E4":
        # The account map x -> x + offset has inverse x -> x - offset over Z.
        if len(before) != len(after) or any(
            y != Tx(x.id, x.account + offset, x.amount, x.time)
            for x, y in zip(before, after)
        ):
            raise InvalidEvidence("Actual output is not the registered pointwise bijection")
        return "validated_account_translation"
    if edit in ("E5", "E6"):
        return "no_transfer_evidence"
    raise ValueError(f"Unknown edit {edit}")


def ppg_reuse(edit: str) -> frozenset[str]:
    if edit in PERMUTATIONS:
        return frozenset(c for c in CERTS if DEPENDENCY[c] not in ("times", "first"))
    if edit == "E4":
        fixed = {"amounts", "count", "ids", "times"}
        return frozenset(c for c in CERTS if DEPENDENCY[c] in fixed or c == "C8")
    return frozenset()


def direct_reuse(edit: str) -> frozenset[str]:
    """Equal-information direct semantic rule application, without PPG's graph."""
    if edit in ("E1", "E2", "E3"):
        return frozenset(("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C11", "C12"))
    if edit == "E4":
        return frozenset(("C1", "C2", "C3", "C7", "C8", "C9", "C11", "C12"))
    return frozenset()


@dataclass(frozen=True)
class CheckResult:
    flags: dict[str, bool]
    checked: tuple[str, ...]
    reused: tuple[str, ...]
    evidence: str


def selective_check(origin: VerifiedLedger, edit: str, after: Ledger,
                    method: str = "ppg", *, offset: int = 1000) -> CheckResult:
    evidence = validate_evidence(edit, origin.ledger, after, offset)
    if method == "ppg": supported = ppg_reuse(edit)
    elif method == "direct": supported = direct_reuse(edit)
    else: raise ValueError(f"Unknown selective method {method}")
    # A false initial predicate is never silently converted into a certificate.
    reused = supported & origin.true_certificates
    e = Evaluator(after)
    flags = {c: True if c in reused else e.check(c, origin.refs) for c in CERTS}
    return CheckResult(flags, tuple(c for c in CERTS if c not in reused),
                       tuple(c for c in CERTS if c in reused), evidence)


def transport_references(r: References, offset: int) -> References:
    return replace(r,
        balances=tuple(sorted((a + offset, b) for a, b in r.balances)),
        counts=tuple(sorted((a + offset, n) for a, n in r.counts)),
        active=frozenset(a + offset for a in r.active),
        first=r.first._replace(account=r.first.account + offset) if r.first else None)


def transported_check(origin: VerifiedLedger, after: Ledger, offset: int = 1000):
    if origin.true_certificates != frozenset(CERTS):
        raise InvalidEvidence("All original certificates must be true for complete transport")
    evidence = validate_evidence("E4", origin.ledger, after, offset)
    return transport_references(origin.refs, offset), CheckResult(
        dict.fromkeys(CERTS, True), (), CERTS, evidence + "; four_reference_transports")


def example_ledger(n: int = 100_000, seed: int = 20261129) -> Ledger:
    rng = random.Random(seed)
    return tuple(Tx(i, i * 37 % 64, rng.randrange(1, 100_001), i) for i in range(n))
