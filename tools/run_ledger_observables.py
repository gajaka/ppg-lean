"""Run the registered synthetic ledger comparison; refuse to overwrite results."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import time

from tools.ledger_observables import (
    CERTS, Tx, certify, example_ledger, full_check, selective_check, transform,
    transported_check,
)

ROOT = Path(__file__).resolve().parents[1]


def run(output: Path):
    if output.exists():
        raise FileExistsError(output)
    # Freeze implementation and model before measuring; no hidden dirty edits.
    inputs = ("tools/ledger_observables.py", "tools/run_ledger_observables.py",
              "tests/test_ledger_observables.py",
              "examples/ledger-observables/LedgerObservables.lean",
              "artifacts/ledger-observables-20261129/proof-scope.json")
    for rel in inputs:
        committed = subprocess.check_output(["git", "show", "HEAD:" + rel], cwd=ROOT)
        if committed != (ROOT / rel).read_bytes():
            raise ValueError("Uncommitted benchmark input: " + rel)
    proof = json.loads((ROOT / inputs[-1]).read_text())
    if proof["source_sha256"] != hashlib.sha256((ROOT / inputs[-2]).read_bytes()).hexdigest():
        raise ValueError("Lean scope export belongs to another model revision")
    started = time.perf_counter()
    xs = example_ledger()
    generation = time.perf_counter() - started
    started = time.perf_counter()
    origin = certify(xs)
    certification = time.perf_counter() - started
    assert origin.true_certificates == frozenset(CERTS)
    digest_started = time.perf_counter()
    digest = hashlib.sha256(json.dumps(xs, separators=(",", ":")).encode()).hexdigest()
    digest_seconds = time.perf_counter() - digest_started
    edits = ("E1", "E2", "E3", "E4", "E5", "E6")
    cases = {}
    for edit in edits:
        started = time.perf_counter()
        after = transform(edit, xs, transaction=Tx(100000, 90, 500000, 100000))
        transformation = time.perf_counter() - started
        # Independent all-predicate checking, not consumed as selection evidence.
        oracle_started = time.perf_counter()
        oracle = full_check(after, origin.refs)
        oracle_seconds = time.perf_counter() - oracle_started
        rows = []
        methods = ("full", "ppg", "direct")
        for rep in range(3):
            for method in methods[rep:] + methods[:rep]:
                started = time.perf_counter()
                if method == "full":
                    flags = full_check(after, origin.refs)
                    checked, reused, evidence = CERTS, (), "not_required"
                else:
                    result = selective_check(origin, edit, after, method)
                    flags, checked, reused, evidence = result.flags, result.checked, result.reused, result.evidence
                elapsed = time.perf_counter() - started
                assert flags == oracle, (edit, method, flags, oracle)
                if method != "full":
                    assert list(checked) == proof["selected"][edit], (edit, method, checked)
                rows.append({"repetition": rep, "method": method,
                             "validation_seconds_including_evidence": elapsed,
                             "checked": checked, "reused": reused, "evidence": evidence})
        medians = {m: statistics.median(row["validation_seconds_including_evidence"]
                                      for row in rows if row["method"] == m) for m in methods}
        cases[edit] = {"records_after": len(after), "transform_seconds_shared": transformation,
                       "independent_full_oracle_seconds": oracle_seconds, "full_truth": oracle,
                       "trials": rows, "median_validation_seconds": medians,
                       "median_end_to_end_seconds": {m: medians[m] + transformation for m in methods},
                       "no_missed_false_predicate": True}
    after = transform("E4", xs)
    started = time.perf_counter()
    transported_refs, transported = transported_check(origin, after)
    transport_seconds = time.perf_counter() - started
    assert all(full_check(after, transported_refs).values())
    result = {
        "schema": "ppg-authored-ledger-observable-comparison-v1",
        "status": "PASSED_INDEPENDENT_FULL_CHECKS", "records": len(xs), "seed": 20261129,
        "source_digest_sha256": digest,
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "python": platform.python_version(), "machine": platform.machine(),
        "input_sha256": {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs},
        "shared_setup_seconds": {"generation": generation, "initial_full_certification": certification,
                                 "audit_digest": digest_seconds},
        "cases": cases,
        "explicit_relabel_transport": {"evidence_and_transport_seconds": transport_seconds,
             "reference_fields_transported": ["C4", "C5", "C6", "C10"],
             "rechecks": len(transported.checked), "independent_full_check_passed": True},
        "PPG_specific_advantage": False,
        "limits": ["Authored synthetic data, not a real deployment or the closed protocol series",
                   "Python and its evidence validators are not formally verified or extracted from Lean",
                   "Native PPG/Mathlib dependency caches reused for standalone proof compilation; proof cost reported separately",
                   "Exact runtime evidence validation is included in both selective methods; it can outweigh saved predicate work",
                   "Conservative recheck policy is not a minimal semantic hazard"],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as f:
        json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps({"status": result["status"], "records": len(xs),
                      "medians": {e: cases[e]["median_validation_seconds"] for e in edits}}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)
