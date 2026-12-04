from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.checkout_v1 import process_batch as batch_v1, solve_order as solve_v1  # noqa: E402
from src.checkout_v2 import process_batch as batch_v2, solve_order as solve_v2  # noqa: E402
from test_checkout_v1 import ACCEPTANCE, reference_checkout  # noqa: E402


def valid_regression_cases() -> list[dict[str, object]]:
    cases = []
    for subtotal, *_ in ACCEPTANCE:
        for shipping in (0, 30000, 1000000000):
            for voucher in (False, True):
                cases.append({"id": f"GRID-{len(cases)}", "subtotal": subtotal,
                              "shipping": shipping, "voucher": voucher})
    cases.extend(json.loads((ROOT / "sample_v1.json").read_text(encoding="utf-8")))
    folder = ROOT / "tests/fixtures"
    source = json.loads((folder / "checkout_v1_extended.json").read_text(encoding="utf-8"))
    expected = json.loads((folder / "checkout_v1_expected.json").read_text(encoding="utf-8"))
    cases.extend(order for order, result in zip(source, expected) if "error" not in result)
    rng = random.Random(20261205)
    for index in range(1000):
        subtotal = rng.randrange(1000001) if rng.randrange(2) else rng.randrange(1000000001)
        cases.append({"id": f"RANDOM-{index}", "subtotal": subtotal,
                      "shipping": rng.randrange(1000000001), "voucher": bool(rng.randrange(2))})
    return cases


def invalid_regression_cases() -> list[object]:
    base = {"id": "BAD", "subtotal": 665000, "shipping": 30000, "voucher": True}
    cases: list[object] = []
    for field in ("subtotal", "shipping"):
        for value in (-1, 1000000001, True, False, "500000", "", 500000.0,
                      1.5, None, [], {}, [1], {"value": 1}):
            cases.append({**base, field: value})
        cases.append({key: value for key, value in base.items() if key != field})
    for value in (0, 1, "true", "false", None, 0.0, 1.0, [], {}):
        cases.append({**base, "voucher": value})
    cases.append({key: value for key, value in base.items() if key != "voucher"})
    for value in (None, 1, False, [], {}):
        cases.append({**base, "id": value})
    cases.append({key: value for key, value in base.items() if key != "id"})
    cases.extend((None, True, 1, "bad", [], [1]))
    return cases


def add_full_eligible(order: object) -> object:
    if not isinstance(order, dict):
        return order
    subtotal = order.get("subtotal")
    return {**order, "eligible": subtotal if type(subtotal) is int and subtotal >= 0 else 0}


class RegressionTests(unittest.TestCase):
    def test_full_eligible_matches_every_output_field_and_independent_oracle(self):
        for order in valid_regression_cases():
            with self.subTest(id=order["id"]):
                expected = {"id": order["id"], **reference_checkout(
                    order["subtotal"], order["shipping"], order["voucher"],
                )}
                self.assertEqual(solve_v1(order), expected)
                self.assertEqual(solve_v2(add_full_eligible(order)), expected)

    def test_existing_invalid_inputs_have_identical_error_schema(self):
        for index, order in enumerate(invalid_regression_cases()):
            with self.subTest(index=index):
                raw_id = order.get("id") if isinstance(order, dict) else None
                expected = {"id": raw_id if isinstance(raw_id, str) else None, "error": "INVALID_INPUT"}
                self.assertEqual(solve_v1(order), expected)
                self.assertEqual(solve_v2(add_full_eligible(order)), expected)

    def test_v1_does_not_require_or_use_eligible(self):
        base = {"id": "A", "subtotal": 1000000, "shipping": 30000, "voucher": True}
        expected = {"id": "A", "automatic_discount": 70000, "voucher_discount": 68000, "shipping": 0, "total": 862000}
        self.assertEqual(solve_v1(base), expected)
        for value in (0, -1, None, True, "invalid", 1000000001):
            with self.subTest(eligible=value):
                self.assertEqual(solve_v1({**base, "eligible": value}), expected)

    def test_v1_official_and_extended_match_pre_v2_baselines_and_expected(self):
        for input_path, baseline_name in (
            (ROOT / "sample_v1.json", "baseline_v1.json"),
            (ROOT / "tests/fixtures/checkout_v1_extended.json", "baseline_v1_extended.json"),
        ):
            with self.subTest(input=input_path.name):
                baseline = json.loads((ROOT / "outputs" / baseline_name).read_text(encoding="utf-8"))
                completed = subprocess.run([sys.executable, str(ROOT / "src/checkout_v1.py"), str(input_path)],
                                           capture_output=True, check=False, timeout=15)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(completed.stderr, b"")
                self.assertEqual(json.loads(completed.stdout), baseline)
                # Chuẩn hóa xuống dòng để baseline Windows cũng dùng được trên Linux.
                self.assertEqual(completed.stdout.replace(b"\r\n", b"\n"),
                                 (ROOT / "outputs" / baseline_name).read_bytes().replace(b"\r\n", b"\n"))
                rows = json.loads(input_path.read_text(encoding="utf-8"))
                self.assertEqual(batch_v1(rows), baseline)
                if input_path.name == "checkout_v1_extended.json":
                    expected = json.loads((ROOT / "tests/fixtures/checkout_v1_expected.json").read_text(encoding="utf-8"))
                    self.assertEqual(baseline, expected)

    def assert_cli_equivalent(self, use_file: bool) -> None:
        rows = valid_regression_cases()
        v2_rows = [add_full_eligible(order) for order in rows]
        expected = [{"id": order["id"], **reference_checkout(order["subtotal"], order["shipping"], order["voucher"])}
                    for order in rows]
        with tempfile.TemporaryDirectory() as temp:
            outputs = []
            for version, data in (("v1", rows), ("v2", v2_rows)):
                command = [sys.executable, str(ROOT / f"src/checkout_{version}.py")]
                payload = json.dumps(data).encode("utf-8")
                if use_file:
                    path = Path(temp) / f"{version}.json"
                    path.write_bytes(payload)
                    command.append(str(path))
                completed = subprocess.run(command, input=None if use_file else payload,
                                           capture_output=True, check=False, timeout=15)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual(completed.stderr, b"")
                outputs.append(json.loads(completed.stdout))
            self.assertEqual(outputs[0], expected)
            self.assertEqual(outputs[1], expected)

    def test_cli_cross_version_file_input(self):
        self.assert_cli_equivalent(use_file=True)

    def test_cli_cross_version_stdin_input(self):
        self.assert_cli_equivalent(use_file=False)

    def test_v1_extended_mixed_batch_remains_compatible_with_v2(self):
        rows = json.loads((ROOT / "tests/fixtures/checkout_v1_extended.json").read_text(encoding="utf-8"))
        expected = json.loads((ROOT / "tests/fixtures/checkout_v1_expected.json").read_text(encoding="utf-8"))
        self.assertEqual(batch_v1(rows), expected)
        self.assertEqual(batch_v2([add_full_eligible(order) for order in rows]), expected)


if __name__ == "__main__":
    unittest.main()
