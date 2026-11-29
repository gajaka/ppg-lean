"""Run the fixed seven-case, single-denomination batch scenario; no names/data uploads."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sqlite3
import struct
import subprocess
import time

from tools.ledger_observables import CERTS, InvalidEvidence, certify, full_check
from tools.batch_revalidation import CASES, candidate, check, fixture, sql_check

ROOT = Path(__file__).resolve().parents[1]


def run(rows: int, accounts: int, output: Path):
    if output.exists(): raise FileExistsError(output)
    if accounts < 2 or rows < 16 or rows <= accounts + 1 or math.gcd(8191, accounts) != 1:
        raise ValueError("Need at least 16 rows, two postings per correction account, and account count coprime to 8191")
    paths = ("tools/batch_revalidation.py", "tools/run_batch_revalidation.py",
             "tools/ledger_observables.py", "tests/test_batch_revalidation.py",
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
    for t in xs: digest.update(struct.pack("!qqqq", *t))
    setup = time.perf_counter()-started
    start = time.perf_counter()
    if not all(sql_check(xs, origin.refs).values()):
        raise ValueError("Independent SQL oracle rejects the initial certificates")
    baseline_sql = time.perf_counter()-start
    print(f"POSTING BATCH: rows={rows:,}; accounts={accounts:,}; denomination=SINGLE; units=integer", flush=True)
    print("Initial certificates: 12/12; independent SQLite check: MATCH", flush=True)
    results = {}
    wall_start = time.perf_counter()
    for name in CASES:
        t = time.perf_counter()
        after = candidate(name, xs, accounts)
        transform_seconds = time.perf_counter()-t
        t = time.perf_counter()
        oracle = sql_check(after, origin.refs)
        sql_seconds = time.perf_counter()-t
        t = time.perf_counter()
        full = full_check(after, origin.refs)
        full_seconds = time.perf_counter()-t
        if full != oracle: raise RuntimeError((name, "Python/SQL disagreement"))
        methods = {}
        for method in ("ppg", "direct"):
            t = time.perf_counter()
            try:
                got = check(origin, name, after, accounts, method)
            except InvalidEvidence as exc:
                methods[method] = {"status": "TRANSFER_REJECTED", "reason": str(exc),
                                   "seconds": time.perf_counter()-t,
                                   "checked": None, "reused": []}
            else:
                if got.flags != oracle: raise RuntimeError((name, method, "omitted false claim"))
                methods[method] = {"status": "MATCHES_FULL_ORACLE", "seconds": time.perf_counter()-t,
                                   "checked": got.checked, "reused": got.reused,
                                   "evidence": got.evidence}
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
                         "independent_sql_seconds": sql_seconds, "full_python_seconds": full_seconds,
                         "oracle_flags": oracle, "changed_claims": [c for c,v in oracle.items() if not v],
                         "methods": methods}
        p = methods["ppg"]
        scope = "REJECTED" if p["checked"] is None else f"reuse={len(p['reused'])}; recheck={len(p['checked'])}"
        print(f"{name:27s} rows={len(after):>9,}  {scope:25s} changed={','.join(results[name]['changed_claims']) or 'none'}  SQL=MATCH", flush=True)
        del after
    left, right = xs[1], xs[1+accounts]
    record = {"schema": "ppg-posting-batch-scenario-v1", "status": "PASSED_ALL_EXPECTED_CONTROLS",
              "authored_synthetic_data": True, "rows": rows, "accounts": accounts,
              "denomination": "SINGLE", "amount_unit": "integer_minor_units",
              "source_sha256": digest.hexdigest(), "python": platform.python_version(),
              "sqlite": sqlite3.sqlite_version,
              "commit": subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
              "input_sha256": {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
              "initial_setup_seconds": setup, "initial_sql_seconds": baseline_sql,
              "case_execution_seconds": time.perf_counter()-wall_start,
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
                  "Python/SQLite/storage adapters not formally verified or extracted from Lean",
                  "SQL INTEGER bounds checked; universal Lean model uses mathematical integers",
                  "Times are diagnostic; one run does not establish performance superiority"]}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x") as f: json.dump(record,f,indent=2);f.write("\n")
    print("Result: all seven expected controls passed; PPG/direct scopes agree.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows",type=int,default=1_000_000)
    parser.add_argument("--accounts",type=int,default=4096)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.rows,args.accounts,args.output)


if __name__=="__main__": main()
