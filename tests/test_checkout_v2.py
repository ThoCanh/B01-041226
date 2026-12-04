from __future__ import annotations

import copy
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.checkout_v2 import process_batch, solve_order  # noqa: E402
from test_checkout_v1 import reference_checkout as reference_v1  # noqa: E402


# Các giá trị cố định từ TASK-03, được kiểm tra lại bằng oracle phân số.
ACCEPTANCE_V2 = (
    (1000000, 0, 0, 0, 0, 1000000),
    (1000000, 420000, 0, 0, 0, 1000000),
    (1000000, 420001, 37800, 0, 0, 962200),
    (1000000, 500000, 45000, 0, 0, 955000),
    (1000000, 664999, 59849, 0, 0, 940151),
    (1000000, 665000, 59850, 46550, 0, 893600),
    (1000000, 700000, 63000, 49000, 0, 888000),
    (1000000, 777777, 69999, 54445, 0, 875556),
    (1000000, 777778, 70000, 54444, 0, 875556),
    (1000000, 862499, 70000, 67999, 0, 862001),
    (1000000, 862500, 70000, 68000, 0, 862000),
    (1000000, 1000000, 70000, 68000, 0, 862000),
    (900000, 700000, 63000, 49000, 30000, 818000),
    (929999, 0, 0, 0, 30000, 959999),
    (930000, 0, 0, 0, 0, 930000),
    (930001, 0, 0, 0, 0, 930001),
    (1000000000, 1000000000, 70000, 68000, 0, 999862000),
)


def make_order(**changes: object) -> dict[str, object]:
    return {"id": "A", "subtotal": 1000000, "shipping": 30000,
            "voucher": True, "eligible": 700000, **changes}


def reference_checkout(subtotal: int, shipping: int, voucher: bool, eligible: int) -> dict[str, int]:
    # Tái sử dụng oracle phân số của test V1, không gọi core hoặc logic production.
    discounts = reference_v1(eligible, 0, voucher)
    freight = 0 if subtotal >= 930000 else shipping
    return {
        "automatic_discount": discounts["automatic_discount"],
        "voucher_discount": discounts["voucher_discount"],
        "shipping": freight,
        "total": subtotal - discounts["automatic_discount"] - discounts["voucher_discount"] + freight,
    }


def invariant_cases() -> list[tuple[int, int, bool, int]]:
    boundaries = (0, 1, 419999, 420000, 420001, 664999, 665000, 665001,
                  777777, 777778, 862499, 862500, 862501, 1000000, 1000000000)
    cases = [(subtotal, shipping, voucher, eligible)
             for eligible in boundaries
             for subtotal in sorted({eligible, max(930000, eligible), 1000000000})
             for shipping in (0, 1000000000)
             for voucher in (False, True)]
    rng = random.Random(20261204)
    for _ in range(1000):
        subtotal = rng.randrange(1000001) if rng.randrange(2) else rng.randrange(1000000001)
        cases.append((subtotal, rng.randrange(1000000001), bool(rng.randrange(2)), rng.randrange(subtotal + 1)))
    return cases


class BusinessRuleTests(unittest.TestCase):
    def test_acceptance_table_agrees_with_independent_reference(self):
        for subtotal, eligible, automatic, voucher, shipping, total in ACCEPTANCE_V2:
            with self.subTest(subtotal=subtotal, eligible=eligible):
                self.assertEqual(reference_checkout(subtotal, 30000, True, eligible), {
                    "automatic_discount": automatic, "voucher_discount": voucher,
                    "shipping": shipping, "total": total,
                })

    def test_all_17_acceptance_cases(self):
        for subtotal, eligible, automatic, voucher, shipping, total in ACCEPTANCE_V2:
            with self.subTest(subtotal=subtotal, eligible=eligible):
                self.assertEqual(solve_order(make_order(subtotal=subtotal, eligible=eligible)), {
                    "id": "A", "automatic_discount": automatic, "voucher_discount": voucher,
                    "shipping": shipping, "total": total,
                })

    def test_automatic_discount_boundaries(self):
        for eligible, expected in ((419999, 0), (420000, 0), (420001, 37800),
                                   (777777, 69999), (777778, 70000), (1000000000, 70000)):
            with self.subTest(eligible=eligible):
                actual = solve_order(make_order(subtotal=1000000000, eligible=eligible))
                self.assertEqual(actual["automatic_discount"], expected)

    def test_voucher_boundaries_and_cap(self):
        for eligible, expected in ((664999, 0), (665000, 46550), (665001, 46550),
                                   (862499, 67999), (862500, 68000), (862501, 68000)):
            with self.subTest(eligible=eligible):
                self.assertEqual(solve_order(make_order(eligible=eligible))["voucher_discount"], expected)

    def test_voucher_false(self):
        self.assertEqual(solve_order(make_order(voucher=False)), {
            "id": "A", "automatic_discount": 63000, "voucher_discount": 0,
            "shipping": 0, "total": 937000,
        })

    def test_combined_cap_uses_eligible_instead_of_subtotal(self):
        self.assertEqual(solve_order(make_order(subtotal=1000000000, eligible=665000)), {
            "id": "A", "automatic_discount": 59850, "voucher_discount": 46550,
            "shipping": 0, "total": 999893600,
        })

    def test_automatic_discount_priority_at_cap_transition(self):
        for eligible, automatic, voucher in ((777777, 69999, 54445), (777778, 70000, 54444)):
            with self.subTest(eligible=eligible):
                result = solve_order(make_order(eligible=eligible))
                self.assertEqual((result["automatic_discount"], result["voucher_discount"]), (automatic, voucher))

    def test_fractional_percentages_round_down(self):
        self.assertEqual(solve_order(make_order(eligible=665019)), {
            "id": "A", "automatic_discount": 59851, "voucher_discount": 46552,
            "shipping": 0, "total": 893597,
        })

    def test_discounts_do_not_change_with_subtotal(self):
        for subtotal in (700000, 900000, 1000000, 1000000000):
            with self.subTest(subtotal=subtotal):
                result = solve_order(make_order(subtotal=subtotal))
                self.assertEqual((result["automatic_discount"], result["voucher_discount"]), (63000, 49000))

    def test_zero_eligible_still_bills_full_subtotal(self):
        self.assertEqual(solve_order(make_order(eligible=0)), {
            "id": "A", "automatic_discount": 0, "voucher_discount": 0,
            "shipping": 0, "total": 1000000,
        })

    def test_partial_eligible_still_bills_ineligible_products(self):
        self.assertEqual(solve_order(make_order()), {
            "id": "A", "automatic_discount": 63000, "voucher_discount": 49000,
            "shipping": 0, "total": 888000,
        })

    def test_free_shipping_depends_only_on_subtotal(self):
        for subtotal, eligible, expected in (
            (929999, 0, 30000), (930000, 0, 0), (930001, 0, 0),
            (1000000, 100000, 0), (1000000, 700000, 0), (900000, 900000, 30000),
        ):
            with self.subTest(subtotal=subtotal, eligible=eligible):
                self.assertEqual(solve_order(make_order(subtotal=subtotal, eligible=eligible))["shipping"], expected)

    def test_shipping_does_not_increase_eligible_or_trigger_free_shipping(self):
        self.assertEqual(solve_order(make_order(subtotal=420000, eligible=420000, shipping=1000000000)), {
            "id": "A", "automatic_discount": 0, "voucher_discount": 0,
            "shipping": 1000000000, "total": 1000420000,
        })


class ValidationTests(unittest.TestCase):
    def test_eligible_valid_range(self):
        for eligible in (0, 1, 700000, 1000000):
            with self.subTest(eligible=eligible):
                self.assertNotIn("error", solve_order(make_order(eligible=eligible)))

    def test_eligible_rejects_invalid_types_and_range(self):
        for value in (-1, 1000001, True, False, "700000", "", 700000.0, 1.5, None, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(eligible=value)), {"id": "A", "error": "INVALID_INPUT"})

    def test_missing_eligible_is_not_defaulted(self):
        order = make_order()
        del order["eligible"]
        self.assertEqual(solve_order(order), {"id": "A", "error": "INVALID_INPUT"})

    def test_invalid_subtotal_is_checked_before_eligible_range(self):
        for value in (-1, 1000000001, True, False, "1000000", 1000000.0, None, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(subtotal=value, eligible=0)), {"id": "A", "error": "INVALID_INPUT"})

    def test_invalid_shipping_even_when_shipping_would_be_free(self):
        for value in (-1, 1000000001, True, False, "30000", 30000.0, None, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(shipping=value)), {"id": "A", "error": "INVALID_INPUT"})

    def test_existing_voucher_validation(self):
        for value in (0, 1, "true", "false", None, 1.0, [], {}):
            with self.subTest(value=value):
                self.assertEqual(solve_order(make_order(voucher=value)), {"id": "A", "error": "INVALID_INPUT"})

    def test_missing_existing_fields(self):
        for field in ("subtotal", "shipping", "voucher"):
            with self.subTest(field=field):
                order = make_order()
                del order[field]
                self.assertEqual(solve_order(order), {"id": "A", "error": "INVALID_INPUT"})

    def test_defensive_id_and_non_object_behavior(self):
        for order in (None, 1, [], "bad", make_order(id=1), make_order(id=None)):
            with self.subTest(order=order):
                self.assertEqual(solve_order(order), {"id": None, "error": "INVALID_INPUT"})
        order = make_order()
        del order["id"]
        self.assertEqual(solve_order(order), {"id": None, "error": "INVALID_INPUT"})


class ContractTests(unittest.TestCase):
    def test_schema_and_integer_money_are_unchanged(self):
        result = solve_order(make_order())
        self.assertEqual(set(result), {"id", "automatic_discount", "voucher_discount", "shipping", "total"})
        for key, value in result.items():
            if key != "id":
                self.assertIs(type(value), int)

    def test_empty_batch(self):
        self.assertEqual(process_batch([]), [])

    def test_invalid_first_middle_last_keep_order_and_count(self):
        missing = make_order(id="bad-last")
        del missing["eligible"]
        rows = [make_order(id="bad-first", eligible=-1), make_order(id="ok-a"),
                make_order(id="bad-middle", eligible=None), make_order(id="ok-b"), missing]
        result = process_batch(rows)
        self.assertEqual([row["id"] for row in result], [row["id"] for row in rows])
        for index in (0, 2, 4):
            self.assertEqual(result[index], {"id": rows[index]["id"], "error": "INVALID_INPUT"})
        for index in (1, 3):
            self.assertEqual(result[index]["total"], 888000)

    def test_extra_fields_ignored_and_input_not_mutated(self):
        order = make_order(extra={"nested": [1, 2]})
        before = copy.deepcopy(order)
        self.assertEqual(solve_order(order), solve_order(make_order()))
        self.assertEqual(order, before)

    def test_id_preserved_without_deduplication(self):
        for order_id in ("Đơn-03", "", " A "):
            with self.subTest(order_id=order_id):
                self.assertEqual(solve_order(make_order(id=order_id))["id"], order_id)
        result = process_batch([make_order(eligible=-1), make_order()])
        self.assertEqual(result[0], {"id": "A", "error": "INVALID_INPUT"})
        self.assertEqual(result[1]["total"], 888000)

    def test_top_level_must_be_array(self):
        for value in ({}, None, 1, "", False):
            with self.subTest(value=value), self.assertRaises(ValueError):
                process_batch(value)

    def test_official_sample_has_independent_expected(self):
        rows = json.loads((ROOT / "sample_v2.json").read_text(encoding="utf-8"))
        self.assertEqual(process_batch(rows), [
            {"id": "S1", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S2", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
            {"id": "S3", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30001},
        ])

    def test_extended_fixture_and_expected_are_independently_verified(self):
        folder = ROOT / "tests/fixtures"
        rows = json.loads((folder / "checkout_v2_extended.json").read_text(encoding="utf-8"))
        expected = json.loads((folder / "checkout_v2_expected.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), len(expected))
        for order, result in zip(rows, expected):
            if "error" not in result:
                with self.subTest(id=order["id"]):
                    self.assertEqual(result, {"id": order["id"], **reference_checkout(
                        order["subtotal"], order["shipping"], order["voucher"], order["eligible"],
                    )})
        self.assertEqual(process_batch(rows), expected)


class InvariantTests(unittest.TestCase):
    def test_partial_and_full_eligible_against_oracle_and_invariants(self):
        for subtotal, shipping, voucher, eligible in invariant_cases():
            with self.subTest(subtotal=subtotal, shipping=shipping, voucher=voucher, eligible=eligible):
                result = solve_order(make_order(subtotal=subtotal, shipping=shipping, voucher=voucher, eligible=eligible))
                self.assertEqual(result, {"id": "A", **reference_checkout(subtotal, shipping, voucher, eligible)})
                automatic = result["automatic_discount"]
                voucher_discount = result["voucher_discount"]
                self.assertTrue(0 <= automatic <= 70000)
                self.assertTrue(0 <= voucher_discount <= 68000)
                self.assertLessEqual(automatic + voucher_discount, eligible * 16 // 100)
                self.assertLessEqual(automatic + voucher_discount, eligible)
                self.assertEqual(result["total"], subtotal - automatic - voucher_discount + result["shipping"])
                self.assertGreaterEqual(result["total"], 0)
                self.assertEqual(result["shipping"], 0 if subtotal >= 930000 else shipping)
                if not voucher or eligible < 665000:
                    self.assertEqual(voucher_discount, 0)
                if eligible <= 420000:
                    self.assertEqual(automatic, 0)
                if eligible == 0:
                    self.assertEqual(automatic + voucher_discount, 0)


if __name__ == "__main__":
    unittest.main()
