# Buymed B01 · Bài làm và hướng dẫn chạy

Bài làm của em gồm ba phần. Ở Bài 1, em giải thích vì sao số doanh thu trong báo cáo nháp bị lệch. Bài 2 và Bài 3 dùng cùng cách tính tiền, với một thay đổi ở Bài 3 là mỗi đơn có thêm giá trị hàng được hưởng ưu đãi.

Để chạy lại, anh/chị mở terminal tại thư mục chứa README và chạy từng lệnh bên dưới.Dùng Python 3.10 trở lên. Kết quả đính kèm được chạy trên Windows với Python 3.11.9.

## Bài 1 · Kiểm tra báo cáo doanh thu

Đơn O006 là một ví dụ cho thấy vì sao cộng thẳng cột `amount` lại sai. Đơn này ghi 21 USD và xuất hiện hai lần. Sau khi giữ lần xuất hiện đầu tiên và đổi theo tỷ giá 24.100 VND/USD, O006 đóng góp 506.100 VND vào doanh thu.

```bash
python src/data_cleaning.py --input orders.csv --output-dir check_outputs
python tests/verify_bai1.py --input orders.csv --output-dir check_outputs
```

Lệnh đầu tạo kết quả mới trong `check_outputs/`. Lệnh thứ hai đọc lại `orders.csv` để đối chiếu. Trong 50 dòng ban đầu có 20 đơn hợp lệ, tổng doanh thu **10.146.100 VND**. C07 đứng đầu với 2.086.100 VND. Để đề xuất dành ngân sách ưu đãi cho C07, em còn cần biết chi phí phục vụ khách này và liệu ưu đãi có giúp khách mua thêm hay không. [Báo cáo Bài 1](docs/data_analysis.md)

3 tệp em nộp nằm trong `outputs/`. Anh/chị có thể xem doanh thu từng đơn, lý do loại từng dòng và tổng theo khách ở đây. [Đơn hợp lệ](outputs/clean.csv) · [Dòng bị loại](outputs/excluded.csv) · [Tổng hợp doanh thu](outputs/summary.json)

## Bài 2 · Tính tiền đơn hàng (V1)

```bash
python starter.py sample_v1.json
```

3 đơn trong mẫu có tiền hàng lần lượt là 0, 0 và 1 đồng, nên cả ba đều có mức giảm bằng 0. Để giải thích cách tính voucher, trong báo cáo em dùng một đơn 665.000 đồng. Đơn này được giảm tự động 59.850 đồng. Trần tổng ưu đãi là 106.400 đồng nên voucher chỉ giảm thêm được 46.550 đồng. Cộng 30.000 đồng phí giao hàng, khách trả **588.600 đồng**. [Cách tính Bài 2](docs/checkout_v1_notes.md) · [Kết quả mẫu V1](outputs/result_v1.json) · [Kết quả V1 với dữ liệu mở rộng](outputs/result_v1_extended.json)

## Bài 3 · Tính ưu đãi cho một phần giỏ hàng (V2)

```bash
python src/checkout_v2.py sample_v2.json
```

Ở V2, `eligible` là phần tiền hàng được hưởng ưu đãi. Ví dụ, giỏ hàng một triệu đồng có voucher và chỉ 700.000 đồng đủ điều kiện. Sau hai khoản giảm, phần này còn 588.000 đồng. Khách vẫn trả đủ 300.000 đồng cho phần hàng còn lại. Cả giỏ đạt ngưỡng miễn phí giao hàng nên tổng phải trả là **888.000 đồng**.

Khi `eligible = subtotal`, toàn bộ giỏ hàng được xét ưu đãi như ở V1. Em trình bày cách đối chiếu hai phiên bản và kết quả kiểm thử trong phần Bài 3. [Cách tính và kiểm thử Bài 3](docs/checkout_v2_notes.md) · [Kết quả mẫu V2](outputs/result_v2.json) · [Kết quả V2 với dữ liệu mở rộng](outputs/result_v2_extended.json)

## Kiểm thử và ghi chú

```bash
python -m unittest discover -s tests -v
```

Lần chạy trên Windows đạt **137/137 kiểm thử**. [Nhật ký kiểm thử](outputs/test_results_all.txt)

- Cả hai phiên bản nhận một mảng JSON từ file hoặc stdin. Trong CMD, có thể chạy `type sample_v2.json | python src\checkout_v2.py`. Với V1, `python src/checkout_v1.py sample_v1.json` cũng cho cùng kết quả như chạy `starter.py`.
- Tiền được tính bằng số nguyên VND. Với từng đơn hợp lệ, kết quả gồm `id`, `automatic_discount`, `voucher_discount`, `shipping` và `total`. Đơn sai dữ liệu trả `id` và lỗi `INVALID_INPUT`, các đơn sau vẫn được tính. Nếu cả file sai cú pháp JSON, chương trình báo lỗi qua stderr và trả mã thoát 1.
- V2 lấy `eligible` từ đầu vào. Khi thiếu trường này, chương trình trả lỗi cho đơn đó. Bài đã được kiểm tra trên Windows. Hai tệp CSV kết quả dùng LF, còn `summary.json` dùng kiểu xuống dòng của hệ điều hành (CRLF trên Windows).

Em dùng Codex trong quá trình phân tích đề, viết mã, chạy kiểm thử và soạn báo cáo. Phần ghi nhận AI mô tả cụ thể công việc Codex đã hỗ trợ và cách đối chiếu kết quả của từng bài. [Cách em sử dụng AI](docs/ai_usage.md)
