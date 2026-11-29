"""Print a small, executable transaction-checking example (Python 3.9+)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.ledger_observables import (  # noqa: E402
    CERTS, Tx, certify, full_check, references, selective_check, transform,
)


NAMES = {0: "Ana", 1: "Marko"}


def record(t):
    hour, minute = divmod(t.time, 60)
    return f"#{t.id} {NAMES[t.account]:5s} {t.amount:+4d} cents at {hour:02d}:{minute:02d}"


def main():
    before = (Tx(1, 0, 100, 9 * 60), Tx(2, 1, 20, 10 * 60),
              Tx(3, 0, 50, 11 * 60))
    origin = certify(before)
    after = transform("E1", before)
    result = selective_check(origin, "E1", after)
    direct = selective_check(origin, "E1", after, "direct")
    independent = full_check(after, origin.refs)
    if origin.true_certificates != frozenset(CERTS):
        raise RuntimeError("All twelve original checks must pass in this example")
    if result.flags != independent or direct.flags != independent:
        raise RuntimeError("Selective and full checking disagree")
    if result.checked != direct.checked:
        raise RuntimeError("The two equally informed methods must select the same checks")

    print("BEFORE SORTING")
    for t in before:
        print("  " + record(t))
    print("\nAFTER SORTING BY AMOUNT")
    for t in after:
        print("  " + record(t))

    after_values = references(after)  # Display-only values, not transfer evidence.
    print("\nRESULTS KEPT")
    print(f"  C1  Total: {origin.refs.total} -> {after_values.total} cents")
    print(f"  C2  Transaction count: {origin.refs.count} -> {after_values.count}")
    balances = ", ".join(f"{NAMES[a]}={amount}" for a, amount in origin.refs.balances)
    print(f"  C4  Account totals: {balances} cents (unchanged)")
    print("\nCHECKS REPEATED")
    for c, description in (("C9", "Transactions are in time order"),
                           ("C10", "The first transaction is still #1")):
        status = "PASS" if result.flags[c] else "FAIL (expected after sorting)"
        print(f"  {c}  {description}: {status}")
    print("\nWHY")
    print("  Every original record is still present exactly once; only the order changed.")
    print(f"  Results reused: {len(result.reused)} of {len(CERTS)}")
    print(f"  Checks repeated: {len(result.checked)} ({', '.join(result.checked)})")
    print("  Extra full check: all 12 results match the selective result.")
    print("  Direct semantic transfer with the same evidence makes the same choice.")


if __name__ == "__main__":
    main()
