from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.data_cleaning import (  # noqa: E402
    CleanOrder, ExcludedOrder, InputDataError, Order,
    clean_orders, read_orders, run_pipeline, write_outputs,
)
from verify_bai1 import verify  # noqa: E402


def order(row: int = 2, order_id: str = "A", customer_id: str = "C1",
          status: str = "COMPLETED", amount: str = "100", currency: str = "VND") -> Order:
    return Order(row, order_id, customer_id, status, amount, currency)


class ValidDataTests(unittest.TestCase):
    def test_completed_vnd(self):
        self.assertEqual(clean_orders([order()]).clean, [CleanOrder("A", "C1", 100)])

    def test_completed_usd(self):
        result = clean_orders([order(amount="21", currency="USD")])
        self.assertEqual(result.clean, [CleanOrder("A", "C1", 506100)])

    def test_zero_is_valid(self):
        result = clean_orders([order(amount="0")])
        self.assertEqual(len(result.clean), 1)
        self.assertEqual(result.excluded, [])

    def test_multiple_orders_per_customer(self):
        result = clean_orders([order(), order(3, "B", amount="250")])
        self.assertEqual(result.summary(), {
            "valid_orders": 2, "revenue_vnd": 350, "revenue_by_customer": {"C1": 350},
        })

    def test_customer_with_only_zero_revenue_is_kept(self):
        self.assertEqual(clean_orders([order(amount="0")]).summary(), {
            "valid_orders": 1, "revenue_vnd": 0, "revenue_by_customer": {"C1": 0},
        })

    def test_large_integer_money_is_exact(self):
        result = clean_orders([order(amount="9007199254740993", currency="USD")])
        self.assertEqual(result.clean[0].revenue_vnd, 217073502039257931300)


class InvalidDataTests(unittest.TestCase):
    def test_pending(self):
        self.assertEqual(clean_orders([order(status="PENDING")]).excluded,
                         [ExcludedOrder(2, "A", "STATUS")])

    def test_cancelled(self):
        self.assertEqual(clean_orders([order(status="CANCELLED")]).excluded[0].reason, "STATUS")

    def test_refunded(self):
        self.assertEqual(clean_orders([order(status="REFUNDED")]).excluded[0].reason, "STATUS")

    def test_missing_amount(self):
        self.assertEqual(clean_orders([order(amount="")]).excluded[0].reason, "MISSING_AMOUNT")

    def test_negative_amount(self):
        self.assertEqual(clean_orders([order(amount="-100")]).excluded[0].reason, "NEGATIVE_AMOUNT")

    def test_unsupported_currency(self):
        self.assertEqual(clean_orders([order(currency="EUR")]).excluded[0].reason, "CURRENCY")

    def test_out_of_scope_noninteger_amount_fails_explicitly(self):
        for amount in ("abc", "1.5", "1e3", "1_000", "NaN"):
            with self.subTest(amount=amount), self.assertRaises(InputDataError):
                clean_orders([order(amount=amount)])

    def test_only_invalid_customers_are_absent(self):
        result = clean_orders([order(status="PENDING")])
        self.assertEqual(result.summary()["revenue_by_customer"], {})


class PriorityTests(unittest.TestCase):
    def test_duplicate_keeps_first(self):
        result = clean_orders([order(), order(3)])
        self.assertEqual(result.clean, [CleanOrder("A", "C1", 100)])
        self.assertEqual(result.excluded, [ExcludedOrder(3, "A", "DUPLICATE")])

    def test_multiple_duplicates(self):
        result = clean_orders([order(), order(3), order(4)])
        self.assertEqual([r.reason for r in result.excluded], ["DUPLICATE", "DUPLICATE"])

    def test_first_invalid_occurrence_still_reserves_id(self):
        result = clean_orders([order(amount=""), order(3)])
        self.assertEqual(result.clean, [])
        self.assertEqual(result.excluded, [
            ExcludedOrder(2, "A", "MISSING_AMOUNT"), ExcludedOrder(3, "A", "DUPLICATE"),
        ])

    def test_duplicate_before_missing_amount(self):
        result = clean_orders([order(), order(3, amount="")])
        self.assertEqual(result.excluded[0].reason, "DUPLICATE")

    def test_duplicate_before_all_other_errors(self):
        result = clean_orders([order(), order(3, status="PENDING", amount="-1", currency="EUR")])
        self.assertEqual(result.excluded[0].reason, "DUPLICATE")

    def test_status_before_negative(self):
        self.assertEqual(clean_orders([order(status="PENDING", amount="-1")]).excluded[0].reason, "STATUS")

    def test_status_before_missing(self):
        self.assertEqual(clean_orders([order(status="PENDING", amount="")]).excluded[0].reason, "STATUS")

    def test_missing_before_currency(self):
        self.assertEqual(clean_orders([order(amount="", currency="EUR")]).excluded[0].reason, "MISSING_AMOUNT")

    def test_negative_before_currency(self):
        self.assertEqual(clean_orders([order(amount="-1", currency="EUR")]).excluded[0].reason, "NEGATIVE_AMOUNT")


class FileContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_output_headers_schemas_rows_and_types(self):
        result = clean_orders([order(amount="0"), order(3, "B", status="PENDING")])
        write_outputs(result, self.base)
        with (self.base / "clean.csv").open(encoding="utf-8", newline="") as handle:
            self.assertEqual(list(csv.reader(handle)), [
                ["order_id", "customer_id", "revenue_vnd"], ["A", "C1", "0"],
            ])
        with (self.base / "excluded.csv").open(encoding="utf-8", newline="") as handle:
            self.assertEqual(list(csv.reader(handle)), [
                ["row", "order_id", "reason"], ["3", "B", "STATUS"],
            ])
        summary = json.loads((self.base / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary, {"valid_orders": 1, "revenue_vnd": 0, "revenue_by_customer": {"C1": 0}})
        self.assertIs(type(summary["valid_orders"]), int)
        self.assertIs(type(summary["revenue_vnd"]), int)
        self.assertIs(type(summary["revenue_by_customer"]["C1"]), int)

    def test_physical_row_numbers_including_blank_and_multiline_records(self):
        path = self.base / "input.csv"
        path.write_text('order_id,customer_id,status,amount,currency\n\n'
                        'A,"C\n1",PENDING,1,VND\nB,C1,COMPLETED,,VND\n', encoding="utf-8")
        self.assertEqual([r.row for r in clean_orders(read_orders(path)).excluded], [3, 5])

    def test_bad_header_and_missing_identifier(self):
        for text in ("bad,header\na,b\n", "order_id,customer_id,status,amount,currency\n, C1,COMPLETED,1,VND\n"):
            with self.subTest(text=text):
                path = self.base / "input.csv"
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(InputDataError):
                    list(read_orders(path))

    def test_empty_input_has_empty_summary(self):
        self.assertEqual(clean_orders([]).summary(), {
            "valid_orders": 0, "revenue_vnd": 0, "revenue_by_customer": {},
        })

    def test_bad_amount_does_not_replace_existing_output(self):
        path = self.base / "input.csv"
        path.write_text("order_id,customer_id,status,amount,currency\nA,C1,COMPLETED,1.5,VND\n", encoding="utf-8")
        out = self.base / "outputs"
        out.mkdir()
        (out / "summary.json").write_text("unchanged", encoding="utf-8")
        with self.assertRaises(InputDataError):
            run_pipeline(path, out)
        self.assertEqual((out / "summary.json").read_text(encoding="utf-8"), "unchanged")
        self.assertFalse((out / "clean.csv").exists())

    def test_input_cannot_be_overwritten(self):
        path = self.base / "clean.csv"
        path.write_text("original", encoding="utf-8")
        with self.assertRaises(InputDataError):
            run_pipeline(path, self.base)
        self.assertEqual(path.read_text(encoding="utf-8"), "original")


class IntegrationTests(unittest.TestCase):
    def test_real_input_matches_acceptance_and_independent_reference(self):
        original = (ROOT / "orders.csv").read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            result = run_pipeline(ROOT / "orders.csv", output)
            self.assertEqual(result.input_records, 50)
            self.assertEqual(result.summary(), {
                "valid_orders": 20, "revenue_vnd": 10146100,
                "revenue_by_customer": {
                    "C01": 1780000, "C02": 1940000, "C03": 1540000,
                    "C04": 960000, "C05": 860000, "C06": 980000, "C07": 2086100,
                },
            })
            self.assertEqual(Counter(r.reason for r in result.excluded), {
                "DUPLICATE": 5, "STATUS": 22, "MISSING_AMOUNT": 1,
                "NEGATIVE_AMOUNT": 1, "CURRENCY": 1,
            })
            reference = verify(ROOT / "orders.csv", output)
            self.assertEqual(reference["status"], "PASS")
            self.assertEqual(reference["excluded_records"], 30)
            self.assertEqual(reference["raw_amount_sum_mixed_currencies"], 22120142)
            self.assertEqual(22120142 - reference["revenue_vnd"], 11974042)
            self.assertEqual(max(reference["revenue_by_customer"],
                                 key=reference["revenue_by_customer"].get), "C07")
        self.assertEqual((ROOT / "orders.csv").read_bytes(), original)

    def test_rerun_is_byte_for_byte_reproducible(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            run_pipeline(ROOT / "orders.csv", output)
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            run_pipeline(ROOT / "orders.csv", output)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_cli_success_and_failure_exit_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            command = [sys.executable, str(ROOT / "src/data_cleaning.py"),
                       "--input", str(ROOT / "orders.csv"), "--output-dir", temp]
            success = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(success.returncode, 0, success.stderr)
            self.assertEqual(json.loads(success.stdout)["revenue_vnd"], 10146100)
            command[3] = str(Path(temp) / "missing.csv")
            failure = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(failure.returncode, 1)
            self.assertIn("Error:", failure.stderr)

    def test_independent_check_detects_modified_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            run_pipeline(ROOT / "orders.csv", output)
            path = output / "excluded.csv"
            path.write_text(path.read_text(encoding="utf-8").replace("MISSING_AMOUNT", "CURRENCY"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Excluded rows"):
                verify(ROOT / "orders.csv", output)


if __name__ == "__main__":
    unittest.main()
