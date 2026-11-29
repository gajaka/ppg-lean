"""Independent, database-free posting verifier; reads JSONL and reference JSON.

Run as a standalone process. This module deliberately imports no PPG/evaluator
code. JSON adapters and this implementation are outside the Lean proof boundary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

CERTIFICATES = tuple("C" + str(i) for i in range(1, 13))
FIELDS = ("transaction_id", "account_id", "amount_minor_units", "event_time")
REFERENCE_SCHEMA = "ppg-posting-references-v1"
REPORT_SCHEMA = "ppg-posting-json-verification-v1"


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def no_nonfinite(value):
    raise ValueError("Non-finite JSON number: " + value)


def load_json(data):
    return json.loads(data, object_pairs_hook=no_duplicate_keys,
                      parse_constant=no_nonfinite)


def exact_keys(value, keys, label):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError(label + " has missing or unknown fields")


def integer(value, label, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError(label + " must be an exact integer in its domain")


def posting(value):
    exact_keys(value, FIELDS, "Posting")
    for field in FIELDS:
        integer(value[field], field, 0 if field in (FIELDS[0], FIELDS[3]) else None)
    return value


def pairs(value, label, *, positive=False, nonzero=False):
    if type(value) is not list:
        raise ValueError(label + " must be a sorted array of integer pairs")
    previous = None
    for pair in value:
        if type(pair) is not list or len(pair) != 2:
            raise ValueError(label + " contains a malformed pair")
        integer(pair[0], label + " key")
        integer(pair[1], label + " value", 1 if positive else None)
        if (previous is not None and pair[0] <= previous) or (nonzero and pair[1] == 0):
            raise ValueError(label + " must have canonical, unique sorted keys")
        previous = pair[0]


def reference_values(document):
    exact_keys(document, ("schema", "denomination", "amount_unit", "values"), "References")
    if (document["schema"] != REFERENCE_SCHEMA or document["denomination"] != "SINGLE"
            or document["amount_unit"] != "integer_minor_units"):
        raise ValueError("Unsupported reference schema, denomination or unit")
    values = document["values"]
    exact_keys(values, CERTIFICATES, "Reference values")
    integer(values["C1"], "C1")
    integer(values["C2"], "C2", 0)
    if values["C3"] is not None:
        integer(values["C3"], "C3")
    pairs(values["C4"], "C4", nonzero=True)
    pairs(values["C5"], "C5", positive=True)
    if type(values["C6"]) is not list:
        raise ValueError("C6 must be a sorted account-ID array")
    for account in values["C6"]:
        integer(account, "C6 account")
    if values["C6"] != sorted(set(values["C6"])):
        raise ValueError("C6 must have unique sorted accounts")
    for key in ("C7", "C8", "C9"):
        if values[key] is not True:
            raise ValueError(key + " is a fixed Boolean predicate with target true")
    if values["C10"] is not None:
        posting(values["C10"])
    integer(values["C11"], "C11")
    pairs(values["C12"], "C12", positive=True)
    return values


def verify(input_path: Path, references_path: Path):
    references_bytes = references_path.read_bytes()
    expected = reference_values(load_json(references_bytes))
    balances, counts, histogram = {}, {}, {}
    identifiers, amounts = set(), []
    total, n, duplicates, order_violations, byte_count = 0, 0, 0, 0, 0
    first, previous_time, maximum = None, None, None
    digest = hashlib.sha256()
    with input_path.open("rb") as source:
        for line_number, raw in enumerate(source, 1):
            digest.update(raw)
            byte_count += len(raw)
            try:
                row = posting(load_json(raw.decode("utf-8")))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ValueError(f"JSONL line {line_number}: {exc}") from exc
            tx, account, amount, clock = (row[field] for field in FIELDS)
            if first is None:
                first = row
            if previous_time is not None and clock < previous_time:
                order_violations += 1
            previous_time = clock
            if tx in identifiers:
                duplicates += 1
            identifiers.add(tx)
            amounts.append(amount)
            n += 1
            total += amount
            maximum = amount if maximum is None or amount > maximum else maximum
            balances[account] = balances.get(account, 0) + amount
            counts[account] = counts.get(account, 0) + 1
            bucket = amount // 100
            histogram[bucket] = histogram.get(bucket, 0) + 1
    amounts.sort()
    middle = (amounts[n // 2] + amounts[(n - 1) // 2]) if n else 0
    observed = {
        "C1": total, "C2": n, "C3": maximum,
        "C4": [[a, balances[a]] for a in sorted(balances) if balances[a] != 0],
        "C5": [[a, counts[a]] for a in sorted(counts)], "C6": sorted(counts),
        "C7": duplicates == 0, "C8": all(v >= 0 for v in balances.values()),
        "C9": order_violations == 0, "C10": first, "C11": middle,
        "C12": [[b, histogram[b]] for b in sorted(histogram)],
    }
    flags = {key: observed[key] == expected[key] for key in CERTIFICATES}
    return {
        "schema": REPORT_SCHEMA, "status": "COMPLETE", "record_count": n,
        "input_sha256": digest.hexdigest(), "input_bytes": byte_count,
        "references_sha256": hashlib.sha256(references_bytes).hexdigest(),
        "checked": list(CERTIFICATES), "flags": flags,
        "duplicate_id_count": duplicates, "time_order_violation_count": order_violations,
        "observed": observed,
        "observation_sha256": {key: hashlib.sha256(canonical(value)).hexdigest()
                               for key, value in observed.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = verify(args.input, args.references)
    with args.output.open("xb") as destination:
        destination.write(canonical(result) + b"\n")


if __name__ == "__main__":
    main()
