"""Run the fixed seven-case JSONL batch scenario, without a database or identities."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import time

from tools.ledger_observables import CERTS, InvalidEvidence, certify, full_check
from tools.batch_revalidation import (
    CASES, candidate, check, fixture, write_references, write_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]


def json_oracle(xs, name, snapshot_dir, documents, references, keep_snapshots):
    snapshot = snapshot_dir / (name + ".jsonl")
    report = documents / (name + ".verification.json")
    t = time.perf_counter()
    source = write_snapshot(xs, snapshot)
    serialization_seconds = time.perf_counter() - t
    command = [sys.executable, "-I", str(ROOT / "tools/verify_posting_json.py"),
               "--input", str(snapshot), "--references", str(references),
               "--output", str(report)]
    t = time.perf_counter()
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
    verification_seconds = time.perf_counter() - t
    result = json.loads(report.read_text())
    reference_hash = hashlib.sha256(references.read_bytes()).hexdigest()
    if (result["schema"] != "ppg-posting-json-verification-v1"
            or result["status"] != "COMPLETE" or result["checked"] != list(CERTS)
            or set(result["flags"]) != set(CERTS)
            or any(type(v) is not bool for v in result["flags"].values())
            or result["record_count"] != len(xs)
            or result["input_sha256"] != source["sha256"]
            or result["input_bytes"] != source["bytes"]
            or result["references_sha256"] != reference_hash):
        raise RuntimeError("JSON verifier input binding or report schema mismatch: " + name)
    receipt = {"report": report.name, "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
               "input_sha256": source["sha256"], "input_bytes": source["bytes"],
               "record_count": len(xs), "snapshot_retained": keep_snapshots,
               "snapshot": "snapshots/" + snapshot.name if keep_snapshots else None,
               "process_isolation": "fresh Python -I process; no PPG/evaluator imports",
               "serialization_seconds": serialization_seconds,
               "verification_seconds": verification_seconds}
    if not keep_snapshots:
        snapshot.unlink()
    return {c: result["flags"][c] for c in CERTS}, receipt


def run(rows: int, accounts: int, output: Path, keep_snapshots: bool = False):
    output = output.resolve()
    documents = output.with_name(output.stem + "-json")
    if output.exists() or documents.exists():
        raise FileExistsError("Output or JSON artifact directory already exists")
    if accounts < 2 or rows < 16 or rows <= accounts + 1 or math.gcd(8191, accounts) != 1:
        raise ValueError("Need at least 16 rows, two postings per correction account, and account count coprime to 8191")
    paths = ("tools/batch_revalidation.py", "tools/run_batch_revalidation.py",
             "tools/verify_posting_json.py", "tools/ledger_observables.py",
             "tests/test_batch_revalidation.py",
             "examples/ledger-observables/CompensatingUpdate.lean",
             "artifacts/batch-revalidation/proof.json")
    for rel in paths:
        if subprocess.check_output(["git", "show", "HEAD:" + rel], cwd=ROOT) != (ROOT/rel).read_bytes():
            raise ValueError("Uncommitted scenario input: " + rel)
    proof = json.loads((ROOT/paths[-1]).read_text())
    if proof["source_sha256"] != hashlib.sha256((ROOT/paths[-2]).read_bytes()).hexdigest():
        raise ValueError("Correction proof receipt is stale")
    if proof["recheck"] != ["C3", "C10", "C11", "C12"]:
        raise ValueError("Unexpected checked correction scope")
    started = time.perf_counter()
    xs = fixture(rows, accounts)
    origin = certify(xs)
    if origin.true_certificates != frozenset(CERTS):
        raise ValueError("Fixture does not establish all original certificates")
    digest = hashlib.sha256()
    for transaction in xs:
        digest.update(struct.pack("!qqqq", *transaction))
    setup = time.perf_counter() - started
    documents.mkdir(parents=True)
    references = documents / "references.json"
    write_references(origin.refs, references)
    results = {}
    with tempfile.TemporaryDirectory(prefix="ppg-posting-json-") as temporary:
        snapshot_dir = documents / "snapshots" if keep_snapshots else Path(temporary)
        if keep_snapshots:
            snapshot_dir.mkdir()
        initial, initial_receipt = json_oracle(
            xs, "initial", snapshot_dir, documents, references, keep_snapshots)
        if not all(initial.values()):
            raise ValueError("Independent JSON verifier rejects the initial certificates")
        print(f"POSTING BATCH: rows={rows:,}; accounts={accounts:,}; denomination=SINGLE; units=integer", flush=True)
        print("Initial certificates: 12/12; independent JSON verification: MATCH", flush=True)
        wall_start = time.perf_counter()
        for name in CASES:
            t = time.perf_counter()
            after = candidate(name, xs, accounts)
            transform_seconds = time.perf_counter()-t
            oracle, receipt = json_oracle(
                after, name, snapshot_dir, documents, references, keep_snapshots)
            t = time.perf_counter()
            full = full_check(after, origin.refs)
            full_seconds = time.perf_counter()-t
            if full != oracle:
                raise RuntimeError((name, "full evaluator/independent JSON disagreement"))
            methods = {}
            for method in ("ppg", "direct"):
                t = time.perf_counter()
                try:
                    got = check(origin, name, after, accounts, method)
                except InvalidEvidence as exc:
                    methods[method] = {"status": "TRANSFER_REJECTED", "reason": str(exc),
                                       "seconds": time.perf_counter()-t, "checked": None, "reused": []}
                else:
                    if got.flags != oracle:
                        raise RuntimeError((name, method, "omitted false claim"))
                    methods[method] = {"status": "MATCHES_FULL_ORACLE", "seconds": time.perf_counter()-t,
                                       "checked": got.checked, "reused": got.reused, "evidence": got.evidence}
            expected_reject = name in ("cross_account_offset", "lost_partition")
            if any((m["status"] == "TRANSFER_REJECTED") != expected_reject for m in methods.values()):
                raise RuntimeError((name, "unexpected evidence outcome"))
            if methods["ppg"]["checked"] != methods["direct"]["checked"]:
                raise RuntimeError((name, "unequal scope with identical evidence"))
            if name == "cross_account_offset" and not (oracle["C1"] and not oracle["C4"]):
                raise RuntimeError("Cross-account control did not expose aggregate-only checking")
            if name == "duplicate_delivery" and oracle["C7"]:
                raise RuntimeError("Duplicate ID was not detected")
            if name == "late_append" and oracle["C9"]:
                raise RuntimeError("Late event order was not detected")
            results[name] = {"rows_after": len(after), "transformation_seconds": transform_seconds,
                             "json_verification": receipt, "full_python_seconds": full_seconds,
                             "oracle_flags": oracle, "changed_claims": [c for c,v in oracle.items() if not v],
                             "methods": methods}
            p = methods["ppg"]
            scope = "REJECTED" if p["checked"] is None else f"reuse={len(p['reused'])}; recheck={len(p['checked'])}"
            print(f"{name:27s} rows={len(after):>9,}  {scope:25s} changed={','.join(results[name]['changed_claims']) or 'none'}  JSON=MATCH", flush=True)
            del after
        case_seconds = time.perf_counter()-wall_start
    left, right = xs[1], xs[1+accounts]
    record = {"schema": "ppg-posting-batch-scenario-v2", "status": "PASSED_ALL_EXPECTED_CONTROLS",
              "authored_synthetic_data": True, "rows": rows, "accounts": accounts,
              "denomination": "SINGLE", "amount_unit": "integer_minor_units",
              "source_sha256": digest.hexdigest(), "python": platform.python_version(),
              "commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
              "input_sha256": {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
              "initial_setup_seconds": setup, "initial_json_verification": initial_receipt,
              "json_artifact_directory": documents.name,
              "references_sha256": hashlib.sha256(references.read_bytes()).hexdigest(),
              "case_execution_seconds": case_seconds,
              "compensating_update": {"account_id": left.account, "transaction_ids": [left.id,right.id],
                  "amounts_before": [left.amount,right.amount],
                  "amounts_after": [left.amount+1000,right.amount-1000],
                  "record_contents_changed": left.amount != left.amount+1000,
                  "total_and_account_balances_preserved":
                      results["compensating_update"]["oracle_flags"]["C1"] and
                      results["compensating_update"]["oracle_flags"]["C4"]},
              "cases": results, "PPG_equals_equal_information_direct_scope": True,
              "PPG_exclusive_advantage": False, "performance_benchmark": False,
              "limits": ["Synthetic, not customer/production data", "Single denomination only",
                  "Final balances, not running balances or accounting/regulatory validity",
                  "Python/JSON/storage adapters not formally verified or extracted from Lean",
                  "Strict exact-integer JSON; no floating-point or database arithmetic",
                  "Large JSONL snapshots temporary unless --keep-snapshots is set",
                  "Times are diagnostic; one run does not establish performance superiority"]}
    with output.open("x") as destination:
        json.dump(record, destination, indent=2)
        destination.write("\n")
    print("Result: all seven expected controls passed; PPG/direct scopes agree.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows",type=int,default=1_000_000)
    parser.add_argument("--accounts",type=int,default=4096)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--keep-snapshots",action="store_true",
                        help="Retain baseline and all seven JSONL outputs for independent replay")
    args=parser.parse_args()
    run(args.rows,args.accounts,args.output,args.keep_snapshots)


if __name__=="__main__":
    main()
