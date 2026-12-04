import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.checkout_v1 import process_batch as checkout_v1
from src.checkout_v2 import process_batch as checkout_v2

STARTER = ROOT / "starter.py"
V1 = ROOT / "src/checkout_v1.py"
V2 = ROOT / "src/checkout_v2.py"
MONEY = ("automatic_discount", "voucher_discount", "shipping", "total")


def run_cli(script, path, stdin):
    args = [sys.executable, str(script)]
    if not stdin:
        args.append(str(path))
    return subprocess.run(args, input=path.read_bytes() if stdin else None,
                          capture_output=True, timeout=15)


class CheckoutFixTests(unittest.TestCase):
    def assert_batch(self, actual, expected):
        self.assertEqual(actual, expected)
        for row in actual:
            if "error" not in row:
                for field in MONEY:
                    self.assertIs(type(row[field]), int, (row["id"], field))

    def assert_cli_batch(self, script, path, stdin, expected):
        result = run_cli(script, path, stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assert_batch(json.loads(result.stdout), expected)
        return json.loads(result.stdout)

    def test_integer_tokens_keep_each_order_isolated(self):
        huge = "9" * 4301
        base = dict(subtotal=0, shipping=0, eligible=0, voucher=False)
        zero = dict(automatic_discount=0, voucher_discount=0, shipping=0, total=0)
        for script in (V1, V2, STARTER):
            cases = [
                ("first", "subtotal", huge, None),
                ("ignored", "extra", huge, zero),
                ("negative", "shipping", "-" + huge, None),
                ("over", "subtotal", "1000000001", None),
                ("eleven", "shipping", "10000000000", None),
                ("max", "subtotal", "1000000000",
                 dict(zero, total=1000000000) if script == V2
                 else dict(zero, automatic_discount=70000, total=999930000)),
                ("fee", "shipping", "1000000000", dict(zero, shipping=1000000000, total=1000000000)),
                ("bad-id", "id", huge, None),
                ("zero", "subtotal", "0", zero),
                ("eligible", "eligible", huge, None if script == V2 else zero),
                ("last", "shipping", huge, None),
            ]
            records = []
            expected = []
            for order_id, field, token, success in cases:
                row = dict(base, id=order_id)
                row[field] = "RAW_TOKEN"
                # Chèn trực tiếp chữ số JSON để không gọi int() ở phía tạo test.
                records.append(json.dumps(row).replace('"RAW_TOKEN"', token))
                output_id = None if field == "id" else order_id
                expected.append(dict(id=output_id, **(success or {"error": "INVALID_INPUT"})))
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "batch.json"
                path.write_text("[" + ",".join(records) + "]", encoding="utf-8")
                for stdin in (False, True):
                    with self.subTest(script=script.name, stdin=stdin):
                        self.assert_cli_batch(script, path, stdin, expected)

    def test_starter_matches_v1_on_sample_and_extended(self):
        fixtures = ROOT / "tests/fixtures"
        sample = [dict(id=f"S{i}", automatic_discount=0, voucher_discount=0,
                       shipping=30000, total=total)
                  for i, total in enumerate((30000, 30000, 30001), 1)]
        for path, expected in [
            (ROOT / "sample_v1.json", sample),
            (fixtures / "checkout_v1_extended.json",
             json.loads((fixtures / "checkout_v1_expected.json").read_bytes())),
        ]:
            for stdin in (False, True):
                with self.subTest(path=path.name, stdin=stdin):
                    starter = self.assert_cli_batch(STARTER, path, stdin, expected)
                    self.assertEqual(starter, self.assert_cli_batch(V1, path, stdin, expected))

    def test_starter_propagates_invalid_json_exit(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            path.write_bytes(b"[{},]")
            for stdin in (False, True):
                starter = run_cli(STARTER, path, stdin)
                v1 = run_cli(V1, path, stdin)
                self.assertEqual((starter.returncode, starter.stdout), (1, b""))
                self.assertEqual((v1.returncode, v1.stdout), (1, b""))
                self.assertTrue(starter.stderr)
                self.assertEqual(starter.stderr, v1.stderr)

    def test_money_types_in_business_logic_and_cli(self):
        for version, engine, script in [(1, checkout_v1, V1), (2, checkout_v2, V2)]:
            fixtures = ROOT / "tests/fixtures"
            path = fixtures / f"checkout_v{version}_extended.json"
            expected = json.loads((fixtures / f"checkout_v{version}_expected.json").read_bytes())
            with self.subTest(version=version):
                self.assert_batch(engine(json.loads(path.read_bytes())), expected)
                self.assert_cli_batch(script, path, True, expected)

