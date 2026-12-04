"""Pure checkout calculations for B01; callers validate inputs first."""

from __future__ import annotations


def calculate_checkout(
    subtotal: int, shipping: int, voucher: bool, discount_base: int
) -> dict[str, int]:
    # V1 dùng discount_base = subtotal; tách riêng để dễ nâng cấp sau này.
    # Nhân rồi chia nguyên: làm tròn xuống, không dùng float để tính tiền.
    automatic_discount = (
        min(discount_base * 9 // 100, 70_000)
        if discount_base > 420_000
        else 0
    )

    voucher_discount = 0
    if voucher and discount_base >= 665_000:
        combined_cap = discount_base * 16 // 100
        # Giữ nguyên giảm tự động; voucher chỉ được dùng phần trần còn lại.
        remaining_discount = max(0, combined_cap - automatic_discount)
        voucher_discount = min(68_000, remaining_discount)

    # Miễn phí giao hàng luôn dựa trên toàn bộ tiền hàng TRƯỚC giảm.
    final_shipping = 0 if subtotal >= 930_000 else shipping
    total = subtotal - automatic_discount - voucher_discount + final_shipping
    return {
        "automatic_discount": automatic_discount,
        "voucher_discount": voucher_discount,
        "shipping": final_shipping,
        "total": total,
    }
