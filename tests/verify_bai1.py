"""Independent reference check; deliberately imports no production code."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


def verify(input_path: Path, output_dir: Path) -> dict[str, object]:
    with input_path.open(encoding="utf-8-sig", newline="") as handle:
        source = list(csv.DictReader(handle))
    # Reference method: group all occurrences, then find the first index.
    groups: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(source):
        groups[row["order_id"]].append(index)
    expected_clean = []
    expected_excluded = []
    for index, row in enumerate(source):
        amount = Decimal(row["amount"]) if row["amount"] else None
        rules = (
            (index != min(groups[row["order_id"]]), "DUPLICATE"),
            (row["status"] != "COMPLETED", "STATUS"),
            (amount is None, "MISSING_AMOUNT"),
            (amount is not None and amount < 0, "NEGATIVE_AMOUNT"),
            (row["currency"] not in {"VND", "USD"}, "CURRENCY"),
        )
        reason = next((label for matches, label in rules if matches), None)
        if reason:
            expected_excluded.append({
                "row": str(index + 2), "order_id": row["order_id"], "reason": reason,
            })
        else:
            if amount is None or amount != amount.to_integral_value():
                raise ValueError("Reference data must have integer amounts")
            converted = amount * (Decimal(24100) if row["currency"] == "USD" else 1)
            expected_clean.append({
                "order_id": row["order_id"], "customer_id": row["customer_id"],
                "revenue_vnd": str(int(converted)),
            })
    with (output_dir / "clean.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["order_id", "customer_id", "revenue_vnd"]:
            raise ValueError("Wrong clean.csv schema")
        actual_clean = list(reader)
    with (output_dir / "excluded.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["row", "order_id", "reason"]:
            raise ValueError("Wrong excluded.csv schema")
        actual_excluded = list(reader)
    if sorted(actual_clean, key=lambda r: r["order_id"]) != sorted(
        expected_clean, key=lambda r: r["order_id"]
    ):
        raise ValueError("Clean rows differ from independent reference")
    if sorted(actual_excluded, key=lambda r: int(r["row"])) != expected_excluded:
        raise ValueError("Excluded rows/reasons differ from independent reference")
    customers = {}
    for customer in sorted({row["customer_id"] for row in expected_clean}):
        customers[customer] = sum(
            int(row["revenue_vnd"]) for row in expected_clean
            if row["customer_id"] == customer
        )
    expected_summary = {
        "valid_orders": len(expected_clean),
        "revenue_vnd": sum(int(row["revenue_vnd"]) for row in expected_clean),
        "revenue_by_customer": customers,
    }
    actual_summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    if actual_summary != expected_summary:
        raise ValueError("Summary differs from independent reference")
    if type(actual_summary["valid_orders"]) is not int or type(
        actual_summary["revenue_vnd"]
    ) is not int or any(type(v) is not int for v in actual_summary["revenue_by_customer"].values()):
        raise ValueError("Summary must contain integer counts and revenues")
    raw_sum = sum(Decimal(row["amount"]) for row in source if row["amount"])
    return {
        "status": "PASS",
        "input_records": len(source),
        "excluded_records": len(actual_excluded),
        "exclusion_counts": dict(Counter(row["reason"] for row in actual_excluded)),
        "raw_amount_sum_mixed_currencies": int(raw_sum),
        **expected_summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.input, args.output_dir), indent=2, sort_keys=True))
