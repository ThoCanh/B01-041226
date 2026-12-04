from __future__ import annotations

import copy
import json
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.checkout_core import calculate_checkout  # noqa: E402
from src.checkout_v1 import process_batch, solve_order  # noqa: E402


# Giá trị nghiệm thu từ TASK-02, được đối chiếu thêm bằng phân số chính xác.
ACCEPTANCE = (
    (0, 0, 0, 30000, 30000),
    (1, 0, 0, 30000, 30001),
    (419999, 0, 0, 30000, 449999),
    (420000, 0, 0, 30000, 450000),
    (420001, 37800, 0, 30000, 412201),
    (500000, 45000, 0, 30000, 485000),
    (664999, 59849, 0, 30000, 635150),
    (665000, 59850, 46550, 30000, 588600),
    (665001, 59850, 46550, 30000, 588601),
    (777777, 69999, 54445, 30000, 683333),
    (777778, 70000, 54444, 30000, 683334),
    (862499, 70000, 67999, 30000, 754500),
    (862500, 70000, 68000, 30000, 754500),
    (862501, 70000, 68000, 30000, 754501),
    (929999, 70000, 68000, 30000, 821999),
    (930000, 70000, 68000, 0, 792000),
    (930001, 70000, 68000, 0, 792001),
    (1000000, 70000, 68000, 0, 862000),
    (1000000000, 70000, 68000, 0, 999862000),
)


def make_order(**changes: object) -> dict[str, object]:
    return {"id": "A", "subtotal": 665000, "shipping": 30000, "voucher": True, **changes}


def reference_checkout(subtotal: int, shipping: int, voucher: bool) -> dict[str, int]:
    """Independent oracle: exact fractions; cap a requested discount total."""
    automatic = 0
    if subtotal > 420000:
        automatic = min(int(Fraction(subtotal) * Fraction(9, 100)), 70000)
    requested_voucher = 68000 if voucher and subtotal >= 665000 else 0
    total_discount = min(
        automatic + requested_voucher,
        int(Fraction(subtotal) * Fraction(4, 25)),
    )
    final_shipping = shipping if subtotal < 930000 else 0
    return {
        "automatic_discount": automatic,
        "voucher_discount": total_discount - automatic,
        "shipping": final_shipping,
        "total": subtotal + final_shipping - total_discount,
    }


class BusinessRuleTests(unittest.TestCase):
    def test_acceptance_values_agree_with_independent_reference(self):
        for subtotal, automatic, voucher, shipping, total in ACCEPTANCE:
            with self.subTest(subtotal=subtotal):
                self.assertEqual(reference_checkout(subtotal, 30000, True), {
                    "automatic_discount": automatic, "voucher_discount": voucher,
                    "shipping": shipping, "total": total,
                })

    def test_all_19_acceptance_cases(self):
        for subtotal, automatic, voucher, shipping, total in ACCEPTANCE:
            with self.subTest(subtotal=subtotal):
                self.assertEqual(solve_order(make_order(subtotal=subtotal)), {
                    "id": "A", "automatic_discount": automatic,
                    "voucher_discount": voucher, "shipping": shipping, "total": total,
                })

    def test_voucher_disabled_keeps_automatic_discount(self):
        self.assertEqual(solve_order(make_order(voucher=False)), {
            "id": "A", "automatic_discount": 59850, "voucher_discount": 0,
            "shipping": 30000, "total": 635150,
        })

    def test_automatic_discount_has_priority_at_cap_transition(self):
        before = solve_order(make_order(subtotal=777777))
        after = solve_order(make_order(subtotal=777778))
        self.assertEqual((before["automatic_discount"], before["voucher_discount"]), (69999, 54445))
        self.assertEqual((after["automatic_discount"], after["voucher_discount"]), (70000, 54444))

    def test_fractional_percentages_are_rounded_down(self):
        self.assertEqual(solve_order(make_order(subtotal=420011))["automatic_discount"], 37800)
        self.assertEqual(solve_order(make_order(subtotal=665019)), {
            "id": "A", "automatic_discount": 59851, "voucher_discount": 46552,
            "shipping": 30000, "total": 588616,
        })

    def test_shipping_is_not_part_of_discount_base(self):
        self.assertEqual(solve_order(make_order(subtotal=420000, shipping=1000000000)), {
            "id": "A", "automatic_discount": 0, "voucher_discount": 0,
            "shipping": 1000000000, "total": 1000420000,
        })

    def test_shipping_cannot_trigger_free_shipping(self):
        self.assertEqual(solve_order(make_order(subtotal=900000, shipping=100000)), {
            "id": "A", "automatic_discount": 70000, "voucher_discount": 68000,
            "shipping": 100000, "total": 862000,
        })

    def test_free_shipping_uses_subtotal_before_discounts(self):
        self.assertEqual(solve_order(make_order(subtotal=930000, shipping=1000000000)), {
            "id": "A", "automatic_discount": 70000, "voucher_discount": 68000,
            "shipping": 0, "total": 792000,
        })

    def test_zero_shipping(self):
        self.assertEqual(solve_order(make_order(shipping=0))["total"], 558600)

    def test_money_limits_are_inclusive(self):
        for subtotal in (0, 1000000000):
            for shipping in (0, 1000000000):
                with self.subTest(subtotal=subtotal, shipping=shipping):
                    self.assertNotIn("error", solve_order(make_order(subtotal=subtotal, shipping=shipping)))

    def test_core_is_pure(self):
        args = {"subtotal": 665000, "shipping": 30000, "voucher": True, "discount_base": 665000}
        before = copy.deepcopy(args)
        self.assertEqual(calculate_checkout(**args), {
            "automatic_discount": 59850, "voucher_discount": 46550,
            "shipping": 30000, "total": 588600,
        })
        self.assertEqual(args, before)


class InputValidationTests(unittest.TestCase):
    def test_both_money_fields_reject_invalid_types_and_ranges(self):
        invalid_values = (-1, 1000000001, True, False, "500000", "", 500000.0,
                          1.5, None, [], {}, [1], {"value": 1})
        for field in ("subtotal", "shipping"):
            for value in invalid_values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(solve_order(make_order(**{field: value})), {
                        "id": "A", "error": "INVALID_INPUT",
                    })

    def test_missing_money_fields(self):
        for field in ("subtotal", "shipping"):
            with self.subTest(field=field):
                order = make_order()
                del order[field]
                self.assertEqual(solve_order(order), {"id": "A", "error": "INVALID_INPUT"})

    def test_voucher_requires_boolean(self):
        for value in (0, 1, "true", "false", None, 0.0, 1.0, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(voucher=value)), {
                    "id": "A", "error": "INVALID_INPUT",
                })

    def test_missing_voucher(self):
        order = make_order()
        del order["voucher"]
        self.assertEqual(solve_order(order), {"id": "A", "error": "INVALID_INPUT"})

    def test_defensive_missing_id(self):
        order = make_order()
        del order["id"]
        self.assertEqual(solve_order(order), {"id": None, "error": "INVALID_INPUT"})

    def test_defensive_wrong_id_type_uses_null(self):
        for value in (None, 1, False, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(id=value)), {
                    "id": None, "error": "INVALID_INPUT",
                })

    def test_defensive_non_object_is_isolated(self):
        for value in (None, True, 1, "bad", [], [1]):
            with self.subTest(value=value):
                self.assertEqual(solve_order(value), {"id": None, "error": "INVALID_INPUT"})


class OutputContractTests(unittest.TestCase):
    def test_exact_fields_and_integer_money(self):
        result = solve_order(make_order())
        self.assertEqual(set(result), {
            "id", "automatic_discount", "voucher_discount", "shipping", "total",
        })
        for key, value in result.items():
            if key != "id":
                self.assertIs(type(value), int)

    def test_input_is_not_mutated(self):
        rows = [make_order(extra={"nested": [1, 2]}), make_order(id="B", subtotal=None)]
        before = copy.deepcopy(rows)
        process_batch(rows)
        self.assertEqual(rows, before)

    def test_extra_fields_are_ignored(self):
        self.assertEqual(solve_order(make_order(extra=123)), solve_order(make_order()))

    def test_preserve_id_including_unicode_and_empty_string(self):
        for order_id in ("Đơn-01", "  A  ", ""):
            with self.subTest(order_id=order_id):
                self.assertEqual(solve_order(make_order(id=order_id))["id"], order_id)

    def test_duplicate_ids_are_processed_independently(self):
        result = process_batch([make_order(subtotal=-1), make_order()])
        self.assertEqual(result[0], {"id": "A", "error": "INVALID_INPUT"})
        self.assertEqual(result[1]["total"], 588600)

    def test_empty_batch(self):
        self.assertEqual(process_batch([]), [])

    def test_mixed_batch_keeps_order_and_continues(self):
        result = process_batch([
            make_order(id="first", subtotal=0), make_order(id="bad", subtotal=True),
            None, make_order(id="last", subtotal=930000),
        ])
        self.assertEqual([row["id"] for row in result], ["first", "bad", None, "last"])
        self.assertEqual(result[1], {"id": "bad", "error": "INVALID_INPUT"})
        self.assertEqual(result[2], {"id": None, "error": "INVALID_INPUT"})
        self.assertEqual(result[3]["total"], 792000)

    def test_top_level_must_be_array(self):
        for value in ({}, "", 1, None, False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                process_batch(value)

    def test_official_sample_expected_values(self):
        rows = json.loads((ROOT / "sample_v1.json").read_text(encoding="utf-8"))
        self.assertEqual(process_batch(rows), [
            {"id": "S1", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S2", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S3", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30001},
        ])

    def test_extended_fixture_matches_independent_expected_output(self):
        fixtures = ROOT / "tests/fixtures"
        rows = json.loads((fixtures / "checkout_v1_extended.json").read_text(encoding="utf-8"))
        expected = json.loads((fixtures / "checkout_v1_expected.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), len(expected))
        for order, result in zip(rows, expected):
            if "error" not in result:
                with self.subTest(id=order["id"]):
                    self.assertEqual(result, {"id": order["id"], **reference_checkout(
                        order["subtotal"], order["shipping"], order["voucher"],
                    )})
        self.assertEqual(process_batch(rows), expected)


class InvariantTests(unittest.TestCase):
    def test_seeded_inputs_match_reference_and_business_invariants(self):
        rng = random.Random(20261203)
        cases = [(subtotal, shipping, voucher)
                 for subtotal, *_ in ACCEPTANCE
                 for shipping in (0, 30000, 1000000000)
                 for voucher in (False, True)]
        for _ in range(1000):
            # Phủ dày vùng ngưỡng và cả khoảng giá trị lớn.
            subtotal = rng.randrange(1000001) if rng.randrange(2) else rng.randrange(1000000001)
            cases.append((subtotal, rng.randrange(1000000001), bool(rng.randrange(2))))
        for subtotal, shipping, voucher in cases:
            with self.subTest(subtotal=subtotal, shipping=shipping, voucher=voucher):
                result = solve_order(make_order(subtotal=subtotal, shipping=shipping, voucher=voucher))
                self.assertEqual(result, {"id": "A", **reference_checkout(subtotal, shipping, voucher)})
                automatic = result["automatic_discount"]
                voucher_discount = result["voucher_discount"]
                self.assertTrue(0 <= automatic <= 70000)
                self.assertTrue(0 <= voucher_discount <= 68000)
                self.assertLessEqual(automatic + voucher_discount, subtotal * 16 // 100)
                self.assertEqual(result["total"], subtotal - automatic - voucher_discount + result["shipping"])
                self.assertGreaterEqual(result["total"], 0)
                self.assertIn(result["shipping"], (0, shipping))
                self.assertEqual(result["shipping"], 0 if subtotal >= 930000 else shipping)
                if not voucher:
                    self.assertEqual(voucher_discount, 0)
                if subtotal <= 420000:
                    self.assertEqual(automatic, 0)


if __name__ == "__main__":
    unittest.main()
