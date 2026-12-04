# Bài 2 · Tính tiền một đơn hàng

Em lấy ví dụ một đơn có tiền hàng 665.000 VND, phí giao hàng 30.000 VND và voucher hợp lệ. Theo quy tắc của đề, khách phải thanh toán **588.600 VND**. Với cùng đơn, starter ban đầu cộng tiền hàng với phí giao hàng rồi giảm 10% trên 695.000, cho ra **625.500 VND**. Sai khác bắt đầu ngay từ việc chọn số tiền làm cơ sở tính giảm. Ngoài ra, starter chỉ xuất tổng nên người đọc không biết khoản nào tạo ra chênh lệch.

## Tính lại đơn 665.000 VND

| Bước | Phép tính | Kết quả (VND) |
|---|---|---:|
| Giảm tự động | Tiền hàng vượt 420.000. Lấy 9% của 665.000, làm tròn xuống, tối đa 70.000. | 59.850 |
| Xác định phần còn dành cho voucher | Tổng ưu đãi tối đa bằng 16% của 665.000, tức 106.400. Trừ 59.850 đã cấp tự động. | 46.550 |
| Áp voucher | Có voucher, tiền hàng vừa đủ ngưỡng 665.000. Phần trần còn lại thấp hơn mức voucher tối đa 68.000. | 46.550 |
| Tính phí giao hàng | Tiền hàng trước giảm chưa đạt 930.000. | 30.000 |
| Thanh toán | 665.000 − 59.850 − 46.550 + 30.000 | **588.600** |

Thứ tự trên bảo đảm khi chạm trần thì khoản giảm tự động được giữ nguyên và chỉ cắt phần voucher. Nếu tắt voucher trên chính đơn này, giảm tự động vẫn là 59.850 VND và tổng phải trả tăng lên 635.150 VND. Trong mã, phép nhân rồi chia nguyên như `subtotal * 9 // 100` làm tròn xuống trực tiếp đến đồng. [Hàm tính tiền](../src/checkout_core.py)

## Từ phép tính một đơn đến chương trình xử lý cả mảng

`starter.py` gọi CLI V1. Với mỗi đơn, V1 kiểm tra `subtotal` và `shipping` là số nguyên từ 0 đến 1.000.000.000, và `voucher` là boolean. Việc kiểm đúng kiểu quan trọng vì Python có thể coi `true` như số 1 khi so sánh. Đơn hợp lệ trả ID cùng hai khoản giảm, phí thực thu và tổng. Đơn sai trả ID và `INVALID_INPUT` ngay ở vị trí của đơn đó. [Điểm chạy](../starter.py) · [Phần đọc và kiểm tra đơn](../src/checkout_v1.py)

Một trường hợp đã làm thay đổi cách đọc JSON là mảng có đơn A mang số tiền dài 4.301 chữ số, theo sau là đơn B hợp lệ. Trên Python 3.11, bộ đọc mặc định dừng trước khi kịp kiểm tra A. Bản hiện tại nhận diện số nguyên quá dài ngay khi đọc, nên A nhận lỗi còn B vẫn được tính. Nếu số đó ở trường dư, hóa đơn vẫn được xử lý bình thường.

## Các ca kiểm tra có thể phân biệt hai cách tính

- **420.000 và 420.001 VND:** tại đúng ngưỡng, giảm tự động bằng 0. Thêm 1 VND thì khoản giảm thành 37.800 VND. Cặp này bắt lỗi dùng điều kiện “từ 420.000”.
- **777.777 và 777.778 VND, cùng có voucher:** trần tổng sau làm tròn đều là 124.444 VND. Giảm tự động tăng từ 69.999 lên 70.000, còn voucher giảm từ 54.445 xuống 54.444. Chỉ so tổng tiền sẽ bỏ sót lỗi phân bổ giữa hai khoản.
- **929.999 và 930.000 VND, phí ban đầu 30.000:** đơn đầu còn thu phí, đơn sau miễn phí. Phép thử phân biệt xét tiền hàng trước giảm với xét tiền thanh toán sau ưu đãi.

Bộ mở rộng có 36 đơn, gồm 26 hợp lệ và 10 đơn lỗi. Cả đường đọc file và stdin đều khớp kết quả kỳ vọng ở từng trường. Bộ test còn tính độc lập bằng phân số để kiểm phép làm tròn và trần tổng. [Kiểm thử nghiệp vụ](../tests/test_checkout_v1.py) · [Kết quả 36 đơn](../outputs/result_v1_extended.json)

**Giả định về dữ liệu lỗi.** Nếu ID thiếu hoặc sai kiểu, kết quả lỗi mang `id: null`. Các phần tử có ID chuỗi trùng nhau vẫn được xử lý theo thứ tự. JSON sai cú pháp hoặc đầu vào không phải mảng là lỗi của cả tài liệu. Hai cách chạy từ file và stdin dùng chung quy ước này.
