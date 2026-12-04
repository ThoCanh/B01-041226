# Cách em sử dụng AI và kiểm tra kết quả

## 4. Phương pháp sử dụng AI

### 4.1. Phân tích yêu cầu và chọn cách giải

Em chia B01 thành ba nhiệm vụ. Với mỗi bài, em yêu cầu Codex làm rõ dữ liệu đầu vào, kết quả cần nộp và những quy tắc dễ hiểu sai trước khi viết mã. Ở Bài 1, một câu hỏi quan trọng là xử lý thế nào khi lần đầu xuất hiện của một mã đơn đã thiếu tiền, rồi mã đó lại xuất hiện ở dòng sau. Đề yêu cầu giữ lần xuất hiện đầu tiên, nên chương trình phải ghi nhận mã đơn ngay khi đọc, kể cả khi dòng đó bị loại.

### 4.2. Triển khai từng bài

Em dùng Codex để viết mã Python, xây dựng kiểm thử, chạy chương trình và hỗ trợ soạn báo cáo bằng tiếng Việt. Với phần thanh toán, em yêu cầu tách phép tính tiền khỏi việc đọc JSON và kiểm tra từng đơn. Khi chuyển sang Bài 3, V2 có thể dùng lại hàm tính của V1 và truyền `eligible` làm cơ sở giảm giá. V1 vẫn chạy riêng bằng `starter.py`. [Hàm tính tiền chung](../src/checkout_core.py)

### 4.3. Rà soát và sửa lỗi

Sau khi có đủ ba bài, em yêu cầu một vòng rà soát riêng dựa trên đề, mã nguồn và kết quả chạy. Khi ấy, cả 133 kiểm thử đều đạt nhưng chạy trực tiếp `starter.py` mới thấy cả ba đơn mẫu đều thiếu trường giảm tự động, voucher và phí giao hàng. Một ca khác đặt số nguyên dài 4.301 chữ số ở đơn đầu tiên. Bộ đọc JSON dừng ngay tại đó, khiến đơn hợp lệ phía sau cũng mất kết quả.

Từ hai trường hợp này, em yêu cầu sửa `starter.py` để gọi trực tiếp V1, xử lý số vượt miền theo từng đơn và thêm kiểm thử qua cả file lẫn stdin. Codex cũng bổ sung kiểm tra kiểu tiền để phát hiện trường hợp chương trình trả `30000.0` thay cho số nguyên `30000`. [Kiểm thử cho các lỗi đã gặp](../tests/test_checkout_fixes.py)

## 5. Phương pháp kiểm tra và đối chiếu kết quả

### 5.1. Bài 1 — Tính lại từ dữ liệu gốc

Em dùng một chương trình đối chiếu riêng để đọc lại `orders.csv`, nhóm các dòng theo mã đơn, chọn dòng đầu tiên và quy đổi USD theo tỷ giá 24.100 VND/USD. Chương trình so từng đơn trong `clean.csv`, từng số dòng, mã đơn và lý do trong `excluded.csv`, rồi cộng lại doanh thu theo khách để so với `summary.json`. Nhờ vậy, nếu hai tệp đầu ra cùng giữ nhầm một đơn thì vẫn phát hiện được, dù tổng của chúng khớp nhau.

Kết quả tái tạo từ 50 dòng nguồn gồm **20 đơn hợp lệ và 30 dòng bị loại**. Tổng doanh thu là **10.146.100 VND**. C07 đứng đầu với **2.086.100 VND**. [Mã đối chiếu](../tests/verify_bai1.py) · [Kết quả chạy](../outputs/verification_bai1.txt)

### 5.2. Bài 2 — Kiểm tra từng khoản trên hóa đơn

Em chọn các giá trị ngay dưới, bằng và ngay trên ngưỡng để phân biệt hai cách hiểu quy tắc. Chẳng hạn, tiền hàng đúng 420.000 VND chưa được giảm tự động, còn 420.001 VND được giảm 37.800 VND. Với đơn 665.000 VND có voucher, giảm tự động là 59.850 VND. Trần tổng 106.400 VND chỉ còn 46.550 VND cho voucher.

Các mức kỳ vọng được tính riêng từ quy tắc của đề. Bộ kiểm thử so từng khoản giảm, phí giao hàng và tổng tiền, đồng thời kiểm tra biên miễn phí giao hàng, kiểu dữ liệu, trường thiếu và mảng có cả đơn đúng lẫn đơn sai. [Kiểm thử V1](../tests/test_checkout_v1.py)

### 5.3. Bài 3 — Kiểm tra phần thay đổi và hành vi cũ

Em dùng điều kiện `eligible = subtotal` để kiểm tra V2 có giữ cách tính của V1 khi toàn bộ giỏ hàng đều được xét ưu đãi. Bộ kiểm thử gửi kèm đối chiếu **1.143 cặp đơn hợp lệ**. Vì hai phiên bản dùng chung hàm tính tiền, mỗi kết quả còn được so với một phép tính độc lập. Báo cáo Bài 3 ghi riêng kết quả của lượt rà soát nội bộ và lệnh để chạy lại bộ kiểm thử gửi kèm. [Kiểm thử hồi quy](../tests/test_regression.py) · [Báo cáo Bài 3](checkout_v2_notes.md)

### 5.4. Căn cứ xác nhận kết quả

Với mỗi lỗi, em yêu cầu giữ lại đầu vào tái hiện được lỗi, xác định kết quả đúng theo đề rồi chạy lại cùng tình huống sau khi sửa. Kết quả cuối do Codex thực thi trên Windows với Python 3.11.9 là **137/137 kiểm thử đạt**. Em ghi rõ cách chạy lại để người nhận có thể kiểm tra trực tiếp từng kết quả trong bài. [Hướng dẫn chạy](../README.md) · [Nhật ký kiểm thử](../outputs/test_results_all.txt)
