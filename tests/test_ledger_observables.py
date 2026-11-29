import itertools
import json
from pathlib import Path
import random
import unittest
from collections import Counter

from tools.ledger_observables import (
    CERTS, InvalidEvidence, Tx, certify, direct_reuse, example_ledger, full_check,
    ppg_reuse, selective_check, shard_join, transform, transported_check,
)


class LedgerObservableTests(unittest.TestCase):
    def setUp(self):
        self.xs = example_ledger(97)
        self.origin = certify(self.xs)

    def output(self, edit, xs=None):
        return transform(edit, self.xs if xs is None else xs,
                         transaction=Tx(1000, 90, 500000, 1000))

    def test_fixed_reference_counts_and_direct_baseline(self):
        self.assertEqual(self.origin.true_certificates, frozenset(CERTS))
        for edit, count in zip(("E1", "E2", "E3", "E4", "E5", "E6"), (2, 2, 2, 4, 12, 12)):
            with self.subTest(edit=edit):
                after = self.output(edit)
                expected = full_check(after, self.origin.refs)
                for method in ("ppg", "direct"):
                    got = selective_check(self.origin, edit, after, method)
                    self.assertEqual(len(got.checked), count)
                    self.assertEqual(got.flags, expected)
                self.assertEqual(ppg_reuse(edit), direct_reuse(edit))

    def test_python_scopes_match_checked_lean_export(self):
        root = Path(__file__).resolve().parents[1]
        proof = json.loads((root / "artifacts/ledger-observables-20261129/proof-scope.json").read_text())
        for edit, scope in proof["selected"].items():
            self.assertEqual(list(selective_check(self.origin, edit, self.output(edit)).checked), scope)

    def test_exhaustive_small_ledgers(self):
        alphabet = (Tx(0, 0, -3, 1), Tx(1, 1, 5, 0), Tx(0, 0, 0, 0))
        tested = 0
        for n in range(5):
            for xs in itertools.product(alphabet, repeat=n):
                origin = certify(xs)
                for edit in ("E1", "E2", "E3", "E4", "E5", "E6"):
                    after = self.output(edit, xs)
                    expected = full_check(after, origin.refs)
                    for method in ("ppg", "direct"):
                        got = selective_check(origin, edit, after, method)
                        self.assertEqual(got.flags, expected, (xs, edit, method))
                        self.assertTrue(set(got.reused) <= origin.true_certificates)
                        tested += 1
        self.assertEqual(tested, 1452)

    def test_random_signed_repeated_unsorted_ledgers(self):
        rng = random.Random(271828)
        for _ in range(60):
            xs = tuple(Tx(rng.randrange(7), rng.randrange(-3, 4),
                          rng.randrange(-250, 251), rng.randrange(10))
                       for _ in range(rng.randrange(20)))
            origin = certify(xs)
            for edit in ("E1", "E2", "E3", "E4", "E5", "E6"):
                after = self.output(edit, xs)
                self.assertEqual(selective_check(origin, edit, after).flags,
                                 full_check(after, origin.refs))

    def test_rename_changes_first_record_but_not_time_order(self):
        after = self.output("E4")
        flags = full_check(after, self.origin.refs)
        self.assertFalse(flags["C10"])
        self.assertTrue(flags["C9"])
        self.assertTrue(flags["C8"])
        self.assertEqual(selective_check(self.origin, "E4", after).checked,
                         ("C4", "C5", "C6", "C10"))

    def test_explicit_reference_transport_is_not_fixed_reference_reuse(self):
        after = self.output("E4")
        refs, result = transported_check(self.origin, after)
        self.assertEqual(result.checked, ())
        self.assertTrue(all(full_check(after, refs).values()))
        self.assertNotEqual(refs.first, self.origin.refs.first)
        self.assertFalse(full_check(after, self.origin.refs)["C10"])

    def test_duplicate_fixture_changes_median_and_has_no_initial_id_certificate(self):
        a = Tx(1, 0, 1, 0)
        xs = (a, a, Tx(2, 1, 9, 1))
        origin = certify(xs)
        self.assertNotIn("C7", origin.true_certificates)
        after = transform("E5", xs)
        flags = full_check(after, origin.refs)
        for c in ("C1", "C2", "C4", "C5", "C11", "C12"):
            self.assertFalse(flags[c], c)
        self.assertTrue(flags["C7"])
        self.assertTrue(flags["C6"])
        self.assertEqual(len(selective_check(origin, "E5", after).checked), 12)
        # Permutation of a false predicate cannot create a reusable true certificate.
        permuted = selective_check(origin, "E1", transform("E1", xs))
        self.assertIn("C7", permuted.checked)
        self.assertNotIn("C7", permuted.reused)

    def test_zero_duplicate_can_preserve_total_and_median(self):
        a = Tx(1, 0, 0, 0)
        origin = certify((a, a))
        flags = full_check(transform("E5", origin.ledger), origin.refs)
        self.assertTrue(flags["C1"])
        self.assertTrue(flags["C11"])
        self.assertFalse(flags["C2"])
        self.assertFalse(flags["C12"])

    def test_zero_account_balance_is_a_function_not_a_dictionary_key(self):
        origin = certify((Tx(1, 0, 0, 0),))
        flags = full_check(transform("E4", origin.ledger), origin.refs)
        self.assertTrue(flags["C4"])
        self.assertFalse(flags["C6"])

    def test_final_balance_does_not_assert_no_negative_prefix(self):
        origin = certify((Tx(1, 0, -100, 0), Tx(2, 0, 100, 1)))
        self.assertIn("C8", origin.true_certificates)

    def test_append_can_preserve_several_predicates(self):
        flags = full_check(self.output("E6"), self.origin.refs)
        for c in ("C7", "C8", "C9", "C10"):
            self.assertTrue(flags[c])
        self.assertFalse(flags["C1"])
        self.assertFalse(flags["C2"])

    def test_eight_shards_keep_every_multiplicity(self):
        self.assertEqual(Counter(shard_join(self.xs)), Counter(self.xs))
        self.assertNotEqual(shard_join(self.xs), self.xs)

    def test_dropped_or_duplicated_shard_rejected(self):
        after = self.output("E3")
        for bad in (after[:-1], after + after[:1]):
            for method in ("ppg", "direct"):
                with self.assertRaises(InvalidEvidence):
                    selective_check(self.origin, "E3", bad, method)

    def test_amount_corruption_rejected_before_transfer(self):
        after = self.output("E1")
        bad = (after[0]._replace(amount=after[0].amount + 1),) + after[1:]
        with self.assertRaises(InvalidEvidence):
            selective_check(self.origin, "E1", bad)

    def test_collapsing_account_map_rejected(self):
        bad = tuple(t._replace(account=0) for t in self.xs)
        with self.assertRaises(InvalidEvidence):
            selective_check(self.origin, "E4", bad)

    def test_dedup_keeps_last_occurrence_matching_lean_pwfilter(self):
        a, b = Tx(1, 0, 1, 0), Tx(2, 0, 1, 0)
        self.assertEqual(transform("E5", (a, b, a)), (b, a))

    def test_float_values_cannot_enter_integer_certificate_domain(self):
        origin = certify((Tx(1, 0, 2**53, 0), Tx(2, 0, 1, 1)))
        bad = tuple(t._replace(amount=float(t.amount)) for t in origin.ledger)
        # Python int/float equality would let these keys pass a raw Counter test,
        # despite a different floating-point sum. The type guard must reject them.
        self.assertEqual(Counter(origin.ledger), Counter(bad))
        self.assertNotEqual(sum(t.amount for t in bad), origin.refs.total)
        with self.assertRaises(InvalidEvidence):
            selective_check(origin, "E1", bad)
        with self.assertRaises(ValueError):
            full_check(bad, origin.refs)

    def test_negative_id_or_time_and_fractional_rename_are_rejected(self):
        with self.assertRaises(ValueError):
            certify((Tx(-1, 0, 1, 0),))
        with self.assertRaises(ValueError):
            certify((Tx(1, 0, 1, -1),))
        with self.assertRaises(InvalidEvidence):
            selective_check(self.origin, "E4", self.output("E4"), offset=1000.0)


if __name__ == "__main__":
    unittest.main()
