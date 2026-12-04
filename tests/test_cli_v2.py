from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cli_v1 import SAMPLE_EXPECTED  # noqa: E402

SCRIPT = ROOT / "src/checkout_v2.py"


def run_cli(*args: str, input_bytes: bytes | None = None, cwd: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=input_bytes,
                          capture_output=True, cwd=cwd, check=False, timeout=15)


class CliTests(unittest.TestCase):
    def assert_success(self, completed: subprocess.CompletedProcess) -> object:
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, b"")
        return json.loads(completed.stdout.decode("utf-8"))

    def assert_input_error(self, completed: subprocess.CompletedProcess) -> None:
        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stdout, b"")
        self.assertIn(b"Error:", completed.stderr)

    def test_official_file(self):
        self.assertEqual(self.assert_success(run_cli(str(ROOT / "sample_v2.json"))), SAMPLE_EXPECTED)

    def test_official_stdin(self):
        result = run_cli(input_bytes=(ROOT / "sample_v2.json").read_bytes())
        self.assertEqual(self.assert_success(result), SAMPLE_EXPECTED)

    def test_extended_file_and_stdin_match_independent_expected(self):
        folder = ROOT / "tests/fixtures"
        path = folder / "checkout_v2_extended.json"
        expected = json.loads((folder / "checkout_v2_expected.json").read_text(encoding="utf-8"))
        file_result = run_cli(str(path))
        stdin_result = run_cli(input_bytes=path.read_bytes())
        self.assertEqual(self.assert_success(file_result), expected)
        self.assertEqual(self.assert_success(stdin_result), expected)
        self.assertEqual(file_result.stdout, stdin_result.stdout)

    def test_missing_eligible_does_not_stop_following_order(self):
        rows = [
            {"id": "missing", "subtotal": 1000000, "shipping": 30000, "voucher": True},
            {"id": "ok", "subtotal": 1000000, "shipping": 30000, "voucher": True, "eligible": 700000},
        ]
        self.assertEqual(self.assert_success(run_cli(input_bytes=json.dumps(rows).encode("utf-8"))), [
            {"id": "missing", "error": "INVALID_INPUT"},
            {"id": "ok", "automatic_discount": 63000, "voucher_discount": 49000, "shipping": 0, "total": 888000},
        ])

    def test_boolean_float_string_and_null_eligible_are_rejected(self):
        rows = [{"id": str(index), "subtotal": 1000000, "shipping": 0, "voucher": True, "eligible": value}
                for index, value in enumerate((True, False, 700000.0, "700000", None))]
        self.assertEqual(self.assert_success(run_cli(input_bytes=json.dumps(rows).encode("utf-8"))), [
            {"id": str(index), "error": "INVALID_INPUT"} for index in range(5)
        ])

    def test_empty_array(self):
        self.assertEqual(self.assert_success(run_cli(input_bytes=b'[]')), [])

    def test_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assert_input_error(run_cli(str(Path(temp) / "missing.json")))

    def test_malformed_json_in_file_and_stdin(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            path.write_text('[{},]', encoding="utf-8")
            self.assert_input_error(run_cli(str(path)))
        for data in (b'', b'[', b'[] []'):
            with self.subTest(data=data):
                self.assert_input_error(run_cli(input_bytes=data))

    def test_top_level_is_not_array(self):
        for value in ({}, None, 1, False, "text"):
            with self.subTest(value=value):
                self.assert_input_error(run_cli(input_bytes=json.dumps(value).encode("utf-8")))

    def test_nonstandard_json_and_invalid_utf8(self):
        for data in (b'[NaN]', b'[Infinity]', b'[-Infinity]', b'\xff\xfe'):
            with self.subTest(data=data):
                self.assert_input_error(run_cli(input_bytes=data))

    def test_defensive_id_and_non_objects_keep_batch_running(self):
        actual = self.assert_success(run_cli(input_bytes=(
            b'[null,{"id":1e400,"subtotal":0,"shipping":0,"voucher":false,"eligible":0},'
            b'{"id":"ok","subtotal":1,"shipping":0,"voucher":false,"eligible":1}]'
        )))
        self.assertEqual(actual, [
            {"id": None, "error": "INVALID_INPUT"}, {"id": None, "error": "INVALID_INPUT"},
            {"id": "ok", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 1},
        ])

    def test_unicode_id_utf8_and_bom(self):
        rows = [{"id": "Đơn-03", "subtotal": 1, "shipping": 0, "voucher": False, "eligible": 0}]
        data = json.dumps(rows, ensure_ascii=False).encode("utf-8-sig")
        expected = [{"id": "Đơn-03", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 1}]
        self.assertEqual(self.assert_success(run_cli(input_bytes=data)), expected)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "unicode.json"
            path.write_bytes(data)
            self.assertEqual(self.assert_success(run_cli(str(path))), expected)

    def test_absolute_path_from_another_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            result = run_cli(str(ROOT / "sample_v2.json"), cwd=temp)
            self.assertEqual(self.assert_success(result), SAMPLE_EXPECTED)

    def test_module_entry_point(self):
        completed = subprocess.run([sys.executable, '-m', 'src.checkout_v2', 'sample_v2.json'],
                                   cwd=ROOT, capture_output=True, check=False, timeout=15)
        self.assertEqual(self.assert_success(completed), SAMPLE_EXPECTED)

    def test_output_is_reproducible(self):
        first = run_cli(str(ROOT / "sample_v2.json"))
        second = run_cli(str(ROOT / "sample_v2.json"))
        self.assert_success(first)
        self.assert_success(second)
        self.assertEqual(first.stdout, second.stdout)


if __name__ == "__main__":
    unittest.main()
