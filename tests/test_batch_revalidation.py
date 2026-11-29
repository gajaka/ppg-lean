import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from collections import Counter

from tools.ledger_observables import CERTS, InvalidEvidence, Tx, certify, full_check
from tools.batch_revalidation import (
    CASES, CORRECTION_RECHECK, candidate, check, compensate, fixture,
    validate_correction, write_references, write_snapshot,
)

from tools.verify_posting_json import verify

ROOT = Path(__file__).resolve().parents[1]


def json_check(xs, refs):
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        write_snapshot(xs, root / "postings.jsonl")
        write_references(refs, root / "references.json")
        return verify(root / "postings.jsonl", root / "references.json")["flags"]


class BatchTests(unittest.TestCase):
    def test_json_verifier_matches_all_predicates_on_signed_empty_and_duplicate_data(self):
        alphabet = (Tx(0, 0, -101, 1), Tx(1, 1, 100, 0), Tx(0, 0, 0, 0))
        for n in range(4):
            for xs in itertools.product(alphabet, repeat=n):
                refs = certify(xs).refs
                self.assertEqual(json_check(xs, refs), full_check(xs, refs))

    def test_registered_candidates_and_independent_json(self):
        origin = certify(fixture(128, 8))
        self.assertEqual(origin.true_certificates, frozenset(CERTS))
        for name in CASES:
            after = candidate(name, origin.ledger, 8)
            oracle = json_check(after, origin.refs)
            self.assertEqual(oracle, full_check(after, origin.refs))
            if name in ("cross_account_offset", "lost_partition"):
                for method in ("ppg", "direct"):
                    with self.assertRaises(InvalidEvidence):
                        check(origin, name, after, 8, method)
                self.assertFalse(oracle["C4"])
                continue
            a, b = (check(origin, name, after, 8, m) for m in ("ppg", "direct"))
            self.assertEqual(a.flags, oracle)
            self.assertEqual(b.flags, oracle)
            self.assertEqual(a.checked, b.checked)
            if name == "compensating_update":
                self.assertEqual(a.checked, CORRECTION_RECHECK)
                self.assertTrue(oracle["C1"] and oracle["C4"])
            if name == "duplicate_delivery": self.assertFalse(oracle["C7"])
            if name == "late_append": self.assertFalse(oracle["C9"])

    def test_compensation_changes_contents_but_keeps_total_and_account_balances(self):
        origin = certify(fixture(128, 8))
        after = compensate(origin.ledger, 1, 9, 1000)
        self.assertNotEqual(Counter(after), Counter(origin.ledger))
        self.assertNotEqual(Counter(t.amount for t in after), Counter(t.amount for t in origin.ledger))
        result = check(origin, "compensating_update", after, 8, "ppg")
        self.assertEqual(len(result.reused), 8)
        self.assertTrue(result.flags["C1"] and result.flags["C4"] and result.flags["C8"])

    def test_cross_account_net_zero_is_insufficient(self):
        before = fixture(128, 8)
        after = compensate(before, 1, 2, 1000)
        self.assertEqual(sum(t.amount for t in before), sum(t.amount for t in after))
        with self.assertRaises(InvalidEvidence): validate_correction(before, after, 1, 2, 1000)
        self.assertFalse(json_check(after, certify(before).refs)["C4"])

    def test_schema_roundtrip_requires_every_business_field_and_order(self):
        origin = certify(fixture(128, 8))
        after = candidate("schema_roundtrip", origin.ledger, 8)
        self.assertEqual(check(origin, "schema_roundtrip", after, 8, "ppg").checked, ())
        bad = (after[0]._replace(time=after[0].time + 1),) + after[1:]
        with self.assertRaises(InvalidEvidence): check(origin, "schema_roundtrip", bad, 8, "ppg")

    def test_exact_json_integers_are_not_limited_to_64_bits(self):
        xs = (Tx(0, -1, 2**200, 0), Tx(1, -1, -(2**200) + 1, 1))
        self.assertEqual(json_check(xs, certify(xs).refs), full_check(xs, certify(xs).refs))

    def test_standalone_process_reads_actual_json_files_and_preserves_hashes(self):
        xs = fixture(128, 8)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, refs, report = (root / n for n in ("postings.jsonl", "references.json", "report.json"))
            metadata = write_snapshot(xs, source)
            write_references(certify(xs).refs, refs)
            subprocess.run([sys.executable, "-I", str(ROOT / "tools/verify_posting_json.py"),
                            "--input", str(source), "--references", str(refs), "--output", str(report)],
                           cwd=root, check=True, capture_output=True)
            result = json.loads(report.read_text())
            self.assertEqual(result["record_count"], len(xs))
            self.assertEqual(result["input_sha256"], metadata["sha256"])
            self.assertEqual(result["input_bytes"], source.stat().st_size)
            self.assertEqual(result["references_sha256"], hashlib.sha256(refs.read_bytes()).hexdigest())
            self.assertEqual(result["flags"], dict.fromkeys(CERTS, True))
            again = subprocess.run([sys.executable, "-I", str(ROOT / "tools/verify_posting_json.py"),
                                    "--input", str(source), "--references", str(refs), "--output", str(report)],
                                   cwd=root, capture_output=True)
            self.assertNotEqual(again.returncode, 0)

    def test_json_rejects_duplicate_keys_unknown_fields_and_inexact_numbers(self):
        valid = '{"transaction_id":0,"account_id":0,"amount_minor_units":100,"event_time":1}'
        malformed = [
            valid.replace('"transaction_id":0', '"transaction_id":0,"transaction_id":1'),
            valid.replace('"account_id":0', '"account_id":false'),
            valid.replace('"amount_minor_units":100', '"amount_minor_units":100.0'),
            valid.replace('"amount_minor_units":100', '"amount_minor_units":NaN'),
            valid.replace('"amount_minor_units":100', '"amount_minor_units":Infinity'),
            valid.replace('"transaction_id":0', '"transaction_id":-1'),
            valid.replace('"event_time":1', '"event_time":-1'),
            valid.replace('"event_time":1', '"event_time":1,"unknown":0'),
            '{}', '', '[]',
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            refs = root / "references.json"
            write_references(certify((Tx(0, 0, 100, 1),)).refs, refs)
            for value in malformed:
                with self.subTest(value=value):
                    source = root / "malformed.jsonl"
                    source.write_text(value + "\n")
                    with self.assertRaises(ValueError):
                        verify(source, refs)

    def test_reference_schema_and_canonical_maps_are_enforced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, refs = root / "postings.jsonl", root / "references.json"
            xs = (Tx(0, 0, 100, 1),)
            write_snapshot(xs, source)
            write_references(certify(xs).refs, refs)
            initial = refs.read_text()
            for key, value in (("C4", [[0, 100], [0, 100]]), ("C4", [[0, 0]]),
                               ("C5", [[0, 0]]), ("C6", [0, 0]), ("C7", False),
                               ("C2", True), ("C12", [[0, 0]])):
                document = json.loads(initial)
                document["values"][key] = value
                refs.write_text(json.dumps(document))
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    verify(source, refs)

    def test_output_serialization_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "postings.jsonl"
            write_snapshot(fixture(32, 8), source)
            with self.assertRaises(FileExistsError):
                write_snapshot(fixture(32, 8), source)

    def test_correction_cannot_change_another_field(self):
        before = fixture(128, 8)
        after = compensate(before, 1, 9, 1000)
        bad = (after[0]._replace(id=200),) + after[1:]
        with self.assertRaises(InvalidEvidence): validate_correction(before, bad, 1, 9, 1000)


if __name__ == "__main__":
    unittest.main()
