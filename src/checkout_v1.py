"""Checkout V1: read a JSON array from a file or stdin; write a JSON array."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TypeGuard, TypedDict

if __package__:
    from .checkout_core import calculate_checkout
else:
    from checkout_core import calculate_checkout


MAX_AMOUNT = 1_000_000_000
_MAX_AMOUNT_DIGITS = len(str(MAX_AMOUNT))
_OVERSIZED_INTEGER = object()


class CheckoutOrder(TypedDict):
    id: str
    subtotal: int
    shipping: int
    voucher: bool


def is_valid_order(value: object) -> TypeGuard[CheckoutOrder]:
    if not isinstance(value, dict) or not isinstance(value.get("id"), str):
        return False
    for field in ("subtotal", "shipping"):
        amount = value.get(field)
        # bool là kiểu con của int trong Python: phải kiểm tra đúng kiểu int.
        if type(amount) is not int or not 0 <= amount <= MAX_AMOUNT:
            return False
    # Không ép 0/1 hoặc chuỗi "true" thành boolean.
    return type(value.get("voucher")) is bool


def solve_order(order: object) -> dict[str, object]:
    if not is_valid_order(order):
        # Ngoài hợp đồng: thiếu/sai kiểu ID hoặc phần tử không phải object dùng null.
        raw_id = order.get("id") if isinstance(order, dict) else None
        order_id = raw_id if isinstance(raw_id, str) else None
        return {"id": order_id, "error": "INVALID_INPUT"}
    return {
        "id": order["id"],
        **calculate_checkout(
            subtotal=order["subtotal"],
            shipping=order["shipping"],
            voucher=order["voucher"],
            discount_base=order["subtotal"],
        ),
    }


def process_batch(rows: object) -> list[dict[str, object]]:
    if not isinstance(rows, list):
        raise ValueError("Top-level input must be a JSON array")
    # Mỗi phần tử có một kết quả, giữ thứ tự; đơn sai không chặn đơn sau.
    return [solve_order(order) for order in rows]


def reject_non_json_constant(value: str) -> None:
    # NaN/Infinity không thuộc JSON chuẩn, dù json của Python có thể đọc được.
    raise ValueError(f"Invalid JSON constant: {value}")


def parse_bounded_int(token: str) -> object:
    # Số quá dài chắc chắn vượt miền tiền. Để validator xử lý riêng đơn đó.
    digits = len(token) - int(token.startswith("-"))
    if digits > _MAX_AMOUNT_DIGITS:
        return _OVERSIZED_INTEGER
    return int(token)


def load_input(path: Path | None) -> object:
    if path is None:
        # Đọc UTF-8 trực tiếp để không phụ thuộc code page của Windows.
        text = sys.stdin.buffer.read().decode("utf-8-sig")
    else:
        text = path.read_text(encoding="utf-8-sig")
    return json.loads(text, parse_int=parse_bounded_int, parse_constant=reject_non_json_constant)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", help="JSON file; omit for stdin")
    args = parser.parse_args(argv)
    try:
        results = process_batch(load_input(args.input))
    except (OSError, UnicodeError, ValueError) as error:
        # Lỗi file/JSON là lỗi cấp chương trình: báo stderr, exit code 1.
        parser.exit(1, f"Error: {error}\n")
    # stdout chỉ chứa JSON; escape Unicode để chạy ổn trên mọi console.
    print(json.dumps(results, ensure_ascii=True, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
