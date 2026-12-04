from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src/checkout_v1.py"
SAMPLE_EXPECTED = [
    {"id": "S1", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
    {"id": "S2", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30000},
    {"id": "S3", "automatic_discount": 0, "voucher_discount": 0, "shipping": 30000, "total": 30001},
]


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

    def test_file_input(self):
        self.assertEqual(self.assert_success(run_cli(str(ROOT / "sample_v1.json"))), SAMPLE_EXPECTED)

    def test_stdin_input(self):
        completed = run_cli(input_bytes=(ROOT / "sample_v1.json").read_bytes())
        self.assertEqual(self.assert_success(completed), SAMPLE_EXPECTED)

    def test_file_and_stdin_outputs_are_identical(self):
        file_result = run_cli(str(ROOT / "sample_v1.json"))
        stdin_result = run_cli(input_bytes=(ROOT / "sample_v1.json").read_bytes())
        self.assert_success(file_result)
        self.assert_success(stdin_result)
        self.assertEqual(file_result.stdout, stdin_result.stdout)

    def test_extended_input(self):
        fixtures = ROOT / "tests/fixtures"
        expected = json.loads((fixtures / "checkout_v1_expected.json").read_text(encoding="utf-8"))
        self.assertEqual(self.assert_success(run_cli(str(fixtures / "checkout_v1_extended.json"))), expected)

    def test_valid_and_invalid_orders_in_same_batch(self):
        rows = [
            {"id": "bad", "subtotal": True, "shipping": 0, "voucher": False},
            {"id": "ok", "subtotal": 665000, "shipping": 30000, "voucher": True},
        ]
        actual = self.assert_success(run_cli(input_bytes=json.dumps(rows).encode("utf-8")))
        self.assertEqual(actual, [
            {"id": "bad", "error": "INVALID_INPUT"},
            {"id": "ok", "automatic_discount": 59850, "voucher_discount": 46550, "shipping": 30000, "total": 588600},
        ])

    def test_all_invalid_records_still_have_exit_code_zero(self):
        self.assertEqual(self.assert_success(run_cli(input_bytes=b'[null, 1]')), [
            {"id": None, "error": "INVALID_INPUT"}, {"id": None, "error": "INVALID_INPUT"},
        ])

    def test_wrong_id_with_large_json_exponent_does_not_stop_batch(self):
        actual = self.assert_success(run_cli(input_bytes=(
            b'[{"id":1e400,"subtotal":0,"shipping":0,"voucher":false},'
            b'{"id":"next","subtotal":0,"shipping":0,"voucher":false}]'
        )))
        self.assertEqual(actual, [
            {"id": None, "error": "INVALID_INPUT"},
            {"id": "next", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 0},
        ])

    def test_empty_array(self):
        self.assertEqual(self.assert_success(run_cli(input_bytes=b'[]')), [])

    def test_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assert_input_error(run_cli(str(Path(temp) / "missing.json")))

    def test_malformed_json_on_stdin(self):
        for data in (b'', b'[', b'[{},]', b'[] []'):
            with self.subTest(data=data):
                self.assert_input_error(run_cli(input_bytes=data))

    def test_malformed_json_in_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            path.write_text('[', encoding="utf-8")
            self.assert_input_error(run_cli(str(path)))

    def test_top_level_is_not_array(self):
        for value in ({}, None, 1, "text", False):
            with self.subTest(value=value):
                self.assert_input_error(run_cli(input_bytes=json.dumps(value).encode("utf-8")))

    def test_nonstandard_json_constants_are_program_errors(self):
        for value in (b'NaN', b'Infinity', b'-Infinity'):
            with self.subTest(value=value):
                self.assert_input_error(run_cli(input_bytes=b'[{"subtotal":' + value + b'}]'))

    def test_invalid_utf8_is_program_error(self):
        self.assert_input_error(run_cli(input_bytes=b'\xff\xfe'))

    def test_utf8_id_and_bom_on_stdin(self):
        rows = [{"id": "Đơn-01", "subtotal": 0, "shipping": 0, "voucher": False}]
        data = json.dumps(rows, ensure_ascii=False).encode("utf-8-sig")
        self.assertEqual(self.assert_success(run_cli(input_bytes=data)), [
            {"id": "Đơn-01", "automatic_discount": 0, "voucher_discount": 0, "shipping": 0, "total": 0},
        ])

    def test_utf8_bom_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bom.json"
            path.write_bytes(b'\xef\xbb\xbf[]')
            self.assertEqual(self.assert_success(run_cli(str(path))), [])

    def test_absolute_input_path_from_another_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            actual = self.assert_success(run_cli(str(ROOT / "sample_v1.json"), cwd=temp))
            self.assertEqual(actual, SAMPLE_EXPECTED)

    def test_module_entry_point(self):
        completed = subprocess.run([sys.executable, '-m', 'src.checkout_v1', 'sample_v1.json'],
                                   cwd=ROOT, capture_output=True, check=False, timeout=15)
        self.assertEqual(self.assert_success(completed), SAMPLE_EXPECTED)

    def test_repeated_execution_has_identical_stdout(self):
        first = run_cli(str(ROOT / "sample_v1.json"))
        second = run_cli(str(ROOT / "sample_v1.json"))
        self.assert_success(first)
        self.assert_success(second)
        self.assertEqual(first.stdout, second.stdout)


if __name__ == "__main__":
    unittest.main()
