"""Checkout V2: require eligible; preserve the V1 JSON output schema."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TypeGuard

if __package__:
    from .checkout_core import calculate_checkout
    from .checkout_v1 import is_valid_order as is_valid_v1_order
    from .checkout_v1 import load_input
    from .checkout_v1 import solve_order as solve_v1_order
else:
    from checkout_core import calculate_checkout
    from checkout_v1 import is_valid_order as is_valid_v1_order
    from checkout_v1 import load_input
    from checkout_v1 import solve_order as solve_v1_order


def is_valid_eligible(eligible: object, subtotal: int) -> TypeGuard[int]:
    # task eligible: eligible bắt buộc là số nguyên từ 0 đến subtotal; không nhận bool.
    return type(eligible) is int and 0 <= eligible <= subtotal


def solve_order(order: object) -> dict[str, object]:
    # Tái sử dụng validation và cách trả lỗi các trường cũ, kể cả ID ngoài hợp đồng.
    if not is_valid_v1_order(order):
        return solve_v1_order(order)
    eligible = order.get("eligible")
    if not is_valid_eligible(eligible, order["subtotal"]):
        # Thiếu eligible cũng là lỗi; không tự gán bằng subtotal hoặc ép kiểu.
        return {"id": order["id"], "error": "INVALID_INPUT"}
    return {
        "id": order["id"],
        **calculate_checkout(
            subtotal=order["subtotal"],
            shipping=order["shipping"],
            voucher=order["voucher"],
            #task eligible: ưu đãi dùng eligible; miễn phí giao hàng và tổng vẫn dùng subtotal.
            discount_base=eligible,
        ),
    }


def process_batch(rows: object) -> list[dict[str, object]]:
    if not isinstance(rows, list):
        raise ValueError("Top-level input must be a JSON array")
    # Giữ đủ kết quả theo thứ tự; lỗi một đơn không làm dừng các đơn sau.
    return [solve_order(order) for order in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", help="JSON file; omit for stdin")
    args = parser.parse_args(argv)
    try:
        # Dùng lại bộ đọc UTF-8/JSON của V1 để giữ hành vi file và stdin nhất quán.
        results = process_batch(load_input(args.input))
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    # Không thêm eligible, subtotal hoặc metadata vào output.
    print(json.dumps(results, ensure_ascii=True, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
