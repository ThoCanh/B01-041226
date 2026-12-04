"""Bai 1: clean orders using the official B01 exclusion priorities."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


INPUT_FIELDS = ("order_id", "customer_id", "status", "amount", "currency")
CLEAN_FIELDS = ("order_id", "customer_id", "revenue_vnd")
EXCLUDED_FIELDS = ("row", "order_id", "reason")
EXCLUSION_REASONS = (
    "DUPLICATE", "STATUS", "MISSING_AMOUNT", "NEGATIVE_AMOUNT", "CURRENCY"
)
USD_TO_VND = 24_100


class InputDataError(ValueError):
    """Input outside the specification; do not invent an exclusion reason."""


@dataclass(frozen=True)
class Order:
    # Giữ amount dạng chuỗi để phân biệt ô thiếu với giá trị 0.
    row: int
    order_id: str
    customer_id: str
    status: str
    amount: str
    currency: str


@dataclass(frozen=True)
class CleanOrder:
    order_id: str
    customer_id: str
    revenue_vnd: int


@dataclass(frozen=True)
class ExcludedOrder:
    row: int
    order_id: str
    reason: str


@dataclass
class CleaningResult:
    input_records: int
    clean: list[CleanOrder]
    excluded: list[ExcludedOrder]

    def summary(self) -> dict[str, object]:
        revenue_by_customer: dict[str, int] = defaultdict(int)
        for order in self.clean:
            # Khách có đơn hợp lệ bằng 0 vẫn phải xuất hiện trong tổng hợp.
            revenue_by_customer[order.customer_id] += order.revenue_vnd
        return {
            "valid_orders": len(self.clean),
            "revenue_vnd": sum(revenue_by_customer.values()),
            "revenue_by_customer": dict(revenue_by_customer),
        }


def read_orders(path: Path) -> Iterable[Order]:
    """Yield records with their starting physical CSV line (header is line 1)."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, None)
        # Phải đủ năm cột, không trùng tên; thứ tự cột có thể thay đổi.
        if (
            header is None
            or len(header) != len(INPUT_FIELDS)
            or set(header) != set(INPUT_FIELDS)
        ):
            raise InputDataError(f"Expected CSV columns: {', '.join(INPUT_FIELDS)}")
        previous_end = reader.line_num
        for fields in reader:
            # Lấy dòng bắt đầu thực tế, kể cả khi có dòng trống hoặc ô nhiều dòng.
            start_line = previous_end + 1
            previous_end = reader.line_num
            if not fields:
                continue
            if len(fields) != len(header):
                raise InputDataError(f"CSV line {start_line}: wrong number of columns")
            values = dict(zip(header, fields))
            if not values["order_id"].strip() or not values["customer_id"].strip():
                raise InputDataError(f"CSV line {start_line}: missing identifier")
            yield Order(row=start_line, **values)


def classify_order(order: Order, seen_ids: set[str]) -> CleanOrder | ExcludedOrder:
    """Return exactly one classification, following the mandated priority."""
    # Ưu tiên: trùng → trạng thái → thiếu tiền → tiền âm → tiền tệ.
    # return ngay khi gặp lỗi để mỗi dòng chỉ nhận một lý do.
    if order.order_id in seen_ids:
        return ExcludedOrder(order.row, order.order_id, "DUPLICATE")
    # Ghi nhận ID ngay lần đầu, dù dòng đó bị loại ở bước tiếp theo.
    seen_ids.add(order.order_id)
    if order.status != "COMPLETED":
        return ExcludedOrder(order.row, order.order_id, "STATUS")
    amount_text = order.amount.strip()
    # Kiểm tra chuỗi rỗng; không coi "0" là thiếu tiền.
    if not amount_text:
        return ExcludedOrder(order.row, order.order_id, "MISSING_AMOUNT")
    # Đề chưa có mã lý do cho tiền không nguyên: báo lỗi, không tự sửa.
    if re.fullmatch(r"[+-]?[0-9]+", amount_text) is None:
        raise InputDataError(f"CSV line {order.row}: amount must be an integer")
    amount = int(amount_text)
    if amount < 0:
        return ExcludedOrder(order.row, order.order_id, "NEGATIVE_AMOUNT")
    if order.currency not in ("VND", "USD"):
        return ExcludedOrder(order.row, order.order_id, "CURRENCY")
    # Quy đổi bằng số nguyên và tỷ giá cố định để không sai số tiền tệ.
    revenue_vnd = amount * USD_TO_VND if order.currency == "USD" else amount
    return CleanOrder(order.order_id, order.customer_id, revenue_vnd)


def clean_orders(orders: Iterable[Order]) -> CleaningResult:
    result = CleaningResult(input_records=0, clean=[], excluded=[])
    # set giúp tra cứu ID đã gặp với thời gian trung bình O(1).
    seen_ids: set[str] = set()
    for order in orders:
        result.input_records += 1
        classified = classify_order(order, seen_ids)
        if isinstance(classified, CleanOrder):
            result.clean.append(classified)
        else:
            result.excluded.append(classified)
    check_consistency(result)
    return result


def check_consistency(result: CleaningResult) -> None:
    # Đối chiếu số dòng, ID, lý do và doanh thu trước khi xuất kết quả.
    if result.input_records != len(result.clean) + len(result.excluded):
        raise ValueError("Input count does not reconcile")
    if len({order.order_id for order in result.clean}) != len(result.clean):
        raise ValueError("Duplicate ID in clean orders")
    if any(type(order.revenue_vnd) is not int or order.revenue_vnd < 0
           for order in result.clean):
        raise ValueError("Invalid clean revenue")
    if any(order.reason not in EXCLUSION_REASONS for order in result.excluded):
        raise ValueError("Unknown exclusion reason")
    if len({order.row for order in result.excluded}) != len(result.excluded):
        raise ValueError("CSV row excluded more than once")
    summary = result.summary()
    if sum(order.revenue_vnd for order in result.clean) != summary["revenue_vnd"]:
        raise ValueError("Revenue does not reconcile")


def write_outputs(result: CleaningResult, output_dir: Path) -> None:
    check_consistency(result)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Chỉ ghi các cột/trường mà đề yêu cầu, không thêm dữ liệu phụ.
    for filename, fields, records in (
        ("clean.csv", CLEAN_FIELDS, result.clean),
        ("excluded.csv", EXCLUDED_FIELDS, result.excluded),
    ):
        with (output_dir / filename).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(asdict(record) for record in records)
    (output_dir / "summary.json").write_text(
        json.dumps(result.summary(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def run_pipeline(input_path: Path, output_dir: Path) -> CleaningResult:
    # Chặn ghi đè đầu vào và ghi qua liên kết tượng trưng (symlink).
    for name in ("clean.csv", "excluded.csv", "summary.json"):
        target = output_dir / name
        if target.is_symlink() or target.resolve() == input_path.resolve():
            raise InputDataError("Output path must not overwrite or alias input")
    # Kiểm tra hết đầu vào rồi mới ghi để lỗi dữ liệu không thay output cũ.
    result = clean_orders(read_orders(input_path))
    write_outputs(result, output_dir)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = run_pipeline(args.input, args.output_dir)
    except (OSError, csv.Error, ValueError) as error:
        # Exit code 1 báo chạy thất bại; không dùng output cũ như kết quả mới.
        parser.exit(1, f"Error: {error}\n")
    print(json.dumps({
        "input_records": result.input_records,
        "excluded_records": len(result.excluded),
        **result.summary(),
    }, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
