# Bài 3 

Ở V1, toàn bộ tiền hàng đều có thể hưởng ưu đãi. V2 bổ sung `eligible` để xử lý đơn có cả hàng được giảm và hàng bán nguyên giá. Một đơn trị giá 1.000.000 VND có thể chỉ có 700.000 VND đủ điều kiện. Khách vẫn mua đủ 1.000.000 VND hàng hóa và vẫn đạt ngưỡng miễn phí giao hàng.

## Theo dõi cùng một giỏ hàng qua hai phiên bản

Để minh họa thay đổi ở V2, em dùng cùng một giỏ hàng **1.000.000 VND**, có voucher và phí giao hàng ban đầu **30.000 VND**. Trong ví dụ này, em chỉ thay đổi phần tiền hàng được hưởng ưu đãi. Các số trong bảng tính bằng VND.

| Trường hợp | Giảm tự động | Voucher | Phí thực thu | Tổng thanh toán |
|---|---:|---:|---:|---:|
| V1, toàn bộ tiền hàng hưởng ưu đãi | 70.000 | 68.000 | 0 | 862.000 |
| V2, eligible = 1.000.000 | 70.000 | 68.000 | 0 | 862.000 |
| V2, eligible = 700.000 | 63.000 | 49.000 | 0 | 888.000 |
| V2, eligible = 0 | 0 | 0 | 0 | 1.000.000 |

Ở dòng thứ ba, 9% của 700.000 là 63.000. Trần tổng là 112.000 nên còn 49.000 cho voucher. Khách trả 888.000 VND, gồm **588.000 VND cho phần hàng được ưu đãi sau giảm và 300.000 VND cho phần hàng nguyên giá**. Nếu dùng `eligible` để tính cả hóa đơn, 300.000 VND này sẽ biến mất. Nếu dùng `eligible` để xét giao hàng, đơn sẽ bị thu thêm 30.000 VND dù đã đủ ngưỡng miễn phí.

Trong mã, V2 xác nhận các trường cũ hợp lệ rồi kiểm tra `eligible` có kiểu số nguyên và nằm trong khoảng từ 0 đến `subtotal`. Hàm tính tiền chung nhận `discount_base=eligible` cho ngưỡng giảm, mức giảm và trần 16%. Hai phép tính phí giao hàng và tổng tiếp tục nhận `subtotal` đầy đủ. V1 vẫn truyền `discount_base=subtotal`. [Mã V2](../src/checkout_v2.py) · [Hàm dùng chung](../src/checkout_core.py)

## Kiểm tra thay đổi ở V2

Với giỏ hàng 1.000.000 VND ở trên, khi `eligible` tăng từ 420.000 lên 420.001 VND, giảm tự động tăng từ 0 lên 37.800 VND. Phí giao hàng vẫn bằng 0 vì tổng tiền hàng đã đủ ngưỡng miễn phí. Ca thử này kiểm tra được hai quy tắc trên cùng một đơn. [Kiểm thử V2](../tests/test_checkout_v2.py)

Khi `eligible = subtotal`, toàn bộ tiền hàng đều được xét ưu đãi như ở V1. Bộ kiểm thử gửi kèm dùng **1.143 cặp đơn hợp lệ** để kiểm tra điều này. Cả hai phiên bản đều khớp với phép tính độc lập ở năm trường đầu ra gồm mã đơn, giảm tự động, voucher, phí giao hàng và tổng thanh toán. Bộ kiểm thử cũng so kết quả V1 với bản lưu trước khi bổ sung V2. [Mã kiểm thử hồi quy](../tests/test_regression.py)

Có thể chạy lại từ thư mục chứa README bằng lệnh sau. Kết quả hiển thị 7 phương thức kiểm thử đạt. Các cặp đơn được kiểm tra bên trong những phương thức này.

```bash
python -m unittest discover -s tests -p "test_regression.py" -v
```

Trong vòng rà soát riêng trước khi nộp, bộ đối chiếu nội bộ ghi nhận **1.468 cặp V1/V2** khớp khi `eligible = subtotal` và **1.660 trường hợp V2** khớp phép tính độc lập khi thay đổi `eligible`.

**Giới hạn.** V2 nhận số tiền đủ điều kiện do đầu vào cung cấp. File JSON không có danh sách sản phẩm để tự xác định mặt hàng được ưu đãi. Khi thiếu `eligible`, V2 trả lỗi cho đơn đó. Chỉ phép kiểm tra tương thích mới chủ động gán `eligible=subtotal`.
