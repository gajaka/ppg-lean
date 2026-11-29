import itertools
import unittest
from collections import Counter

from tools.ledger_observables import CERTS, InvalidEvidence, Tx, certify, full_check
from tools.batch_revalidation import (
    CASES, CORRECTION_RECHECK, candidate, check, compensate, fixture, sql_check,
    validate_correction,
)


class BatchTests(unittest.TestCase):
    def test_sql_oracle_matches_all_predicates_on_signed_empty_and_duplicate_data(self):
        alphabet = (Tx(0, 0, -101, 1), Tx(1, 1, 100, 0), Tx(0, 0, 0, 0))
        for n in range(4):
            for xs in itertools.product(alphabet, repeat=n):
                refs = certify(xs).refs
                self.assertEqual(sql_check(xs, refs), full_check(xs, refs))

    def test_registered_candidates_and_independent_sql(self):
        origin = certify(fixture(128, 8))
        self.assertEqual(origin.true_certificates, frozenset(CERTS))
        for name in CASES:
            after = candidate(name, origin.ledger, 8)
            oracle = sql_check(after, origin.refs)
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
        self.assertFalse(sql_check(after, certify(before).refs)["C4"])

    def test_schema_roundtrip_requires_every_business_field_and_order(self):
        origin = certify(fixture(128, 8))
        after = candidate("schema_roundtrip", origin.ledger, 8)
        self.assertEqual(check(origin, "schema_roundtrip", after, 8, "ppg").checked, ())
        bad = (after[0]._replace(time=after[0].time + 1),) + after[1:]
        with self.assertRaises(InvalidEvidence): check(origin, "schema_roundtrip", bad, 8, "ppg")

    def test_sql_integer_overflow_is_rejected(self):
        xs = (Tx(0, 0, 2**62, 0), Tx(1, 0, 2**62, 1))
        with self.assertRaises(ValueError): sql_check(xs, certify(xs).refs)

    def test_correction_cannot_change_another_field(self):
        before = fixture(128, 8)
        after = compensate(before, 1, 9, 1000)
        bad = (after[0]._replace(id=200),) + after[1:]
        with self.assertRaises(InvalidEvidence): validate_correction(before, bad, 1, 9, 1000)


if __name__ == "__main__":
    unittest.main()
