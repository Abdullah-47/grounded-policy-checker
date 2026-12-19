import json
import unittest
from pathlib import Path

from checker import check, split_claims


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        cases = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf-8-sig"))
        for case in cases:
            with self.subTest(case=case["name"]):
                report = check(case["reference"], case["answer"])
                self.assertEqual([c["verdict"] for c in report["claims"]], case["expected"])
                for claim in report["claims"]:
                    if claim["verdict"] != "unsupported":
                        self.assertIsNotNone(claim["evidence"])

    def test_overall(self):
        self.assertEqual(check("Refunds are free.", "Refunds are free.")["overall"], "supported")
        self.assertEqual(check("Refunds are free.", "Refunds cost $5.")["overall"], "not_supported")
        self.assertEqual(check("Refunds are free.", "Refunds are free. Returns cost $5.")["overall"], "mixed")

    def test_decimal_preserved(self):
        self.assertEqual(split_claims("Shipping costs $4.99. Refunds are free."),
                         ["Shipping costs $4.99", "Refunds are free"])

    def test_keeps_word_order_and_modality(self):
        for answer in ("Agents notify customers.", "Customers must notify agents."):
            result = check("Customers may notify agents.", answer)
            self.assertEqual(result["claims"][0]["verdict"], "unsupported")

    def test_blank_inputs(self):
        for ref, answer in [("", "Claim"), ("Policy", " "), (".", "Claim")]:
            with self.assertRaises(ValueError):
                check(ref, answer)

    def test_conflicting_reference(self):
        report = check("Customers can return items. Customers cannot return items.",
                       "Customers can return items.")
        self.assertEqual(report["claims"][0]["verdict"], "unsupported")

    def test_different_number_is_not_supported(self):
        result = check("Shipping costs $4.99.", "Shipping costs $9.99.")
        self.assertEqual(result["claims"][0]["verdict"], "contradicted")


if __name__ == "__main__":
    unittest.main()
