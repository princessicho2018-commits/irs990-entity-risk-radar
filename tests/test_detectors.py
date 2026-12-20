"""Unit and integration tests for IRS 990 & Entity Fraud Risk Radar."""

import math
from pathlib import Path
import random
import tempfile
import unittest

from src.detectors import benford_first_digit_test, extract_leading_digit
from src.pipeline import run_pipeline
from src.propublica_client import normalize_propublica_payload


class TestDetectors(unittest.TestCase):
    def test_extract_leading_digit(self) -> None:
        self.assertEqual(extract_leading_digit(4521.90), 4)
        self.assertEqual(extract_leading_digit(0.038), 3)
        self.assertIsNone(extract_leading_digit(0.0))
        self.assertIsNone(extract_leading_digit(-120.0))

    def test_benford_conforms_for_log_uniform_data(self) -> None:
        rng = random.Random(7)
        amounts = [math.exp(rng.uniform(math.log(10), math.log(100_000))) for _ in range(500)]
        res = benford_first_digit_test(amounts)
        self.assertFalse(res["flagged"])
        self.assertLess(res["mad"], 0.015)

    def test_benford_flags_threshold_structuring(self) -> None:
        amounts = [4850.0 + (i % 90) for i in range(120)]
        res = benford_first_digit_test(amounts)
        self.assertTrue(res["flagged"])
        self.assertEqual(res["conformity"], "Nonconformity")

    def test_benford_handles_small_sample(self) -> None:
        res = benford_first_digit_test([100.0, 200.0, 300.0])
        self.assertFalse(res["flagged"])
        self.assertIsNone(res["mad"])

    def test_normalize_propublica_payload(self) -> None:
        sample_payload = {
            "organization": {
                "ein": 751234567,
                "strein": "75-1234567",
                "name": "Dallas Civic Foundation",
                "address": "100 Main St",
                "city": "Dallas",
                "state": "TX",
                "zipcode": "75201",
            },
            "filings_with_data": [
                {
                    "tax_prd": 202412,
                    "tax_prd_yr": 2024,
                    "totrevenue": 1500000,
                    "totfuncexpns": 1200000,
                    "compnsatncurrofcr": 180000,
                    "totassetsend": 2200000,
                    "totliabend": 100000,
                },
                {
                    "tax_prd": 202312,
                    "tax_prd_yr": 2023,
                    "totrevenue": 1300000,
                    "totfuncexpns": 1100000,
                    "compnsatncurrofcr": 160000,
                },
            ],
        }
        result = normalize_propublica_payload(sample_payload)
        self.assertIsNotNone(result)
        org_row, officer_rows, tx_rows = result
        self.assertEqual(org_row["ein"], "75-1234567")
        self.assertEqual(org_row["tax_year"], 2024)
        self.assertEqual(org_row["prior_year_revenue"], 1300000.0)
        self.assertEqual(officer_rows[0]["compensation"], 180000.0)
        self.assertGreaterEqual(len(tx_rows), 8)

    def test_end_to_end_pipeline_flags_shell_and_ring(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            summary = run_pipeline(Path(tmpdir))
            by_ein = {row["ein"]: row for row in summary["scored_entities"]}

            self.assertEqual(by_ein["88-9000101"]["risk_tier"], "HIGH")
            self.assertGreaterEqual(by_ein["88-9000101"]["risk_score"], 60)
            self.assertEqual(by_ein["88-9000102"]["risk_tier"], "HIGH")
            self.assertEqual(by_ein["75-1000007"]["risk_tier"], "MEDIUM")
            self.assertEqual(by_ein["75-1000001"]["risk_tier"], "LOW")
            self.assertEqual(len(summary["shared_addresses"]), 1)
            self.assertEqual(len(summary["shared_officers"]), 1)
            self.assertTrue((Path(tmpdir) / "reports" / "risk_report.md").exists())
            self.assertTrue((Path(tmpdir) / "reports" / "flagged_entities.csv").exists())


if __name__ == "__main__":
    unittest.main()
