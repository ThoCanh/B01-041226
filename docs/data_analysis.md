# Bài 1 · 

**Doanh thu của 20 đơn hợp lệ là 10.146.100 VND. C07 đứng đầu với 2.086.100 VND.** Báo cáo nháp đếm đúng 50 dòng đầu vào nhưng cộng tiền của toàn bộ các dòng, kể cả đơn hủy và đơn trùng, trong khi cột `amount` chứa nhiều loại tiền. Vì vậy, cả con số doanh thu lẫn đề xuất dành toàn bộ ngân sách cho khách hàng đứng đầu đều cần xem lại. [Báo cáo nháp](../report.txt) · [Dữ liệu gốc](../orders.csv)

## Từ 22.120.142 trong báo cáo nháp đến 10.146.100 VND

Để giải thích chênh lệch, em bắt đầu từ cách báo cáo nháp cộng cột `amount`. Cộng tất cả các ô `amount` có số cho ra **22.120.142**. Riêng 22 dòng bị loại theo trạng thái đã đóng góp 11.110.000 vào phép cộng này. Còn ở dòng 22, O006 ghi 21 **USD**. Phép cộng thô chỉ cộng 21, và còn cộng lại 21 ở bản sao dòng 44. Hai sai sót tác động theo hai chiều khác nhau. Chỉ xóa dòng trùng hoặc chỉ quy đổi tiền tệ đều chưa sửa được báo cáo.

Việc lọc đi theo thứ tự xuất hiện của đơn. Mỗi ID được ghi nhận ngay lần đầu, sau đó mới xét trạng thái, số tiền và tiền tệ. Mỗi dòng bị loại mang lý do đầu tiên áp dụng theo thứ tự dưới đây. Header được tính là dòng 1.

| Lý do | Số dòng | Ví dụ và quyết định |
|---|---:|---|
| DUPLICATE | 5 | O012 lần đầu ở dòng 4 thiếu tiền. Dòng 18 vẫn là bản trùng dù lần đầu không tạo doanh thu. |
| STATUS | 22 | O021 ở dòng 5 có 160.000 VND nhưng còn PENDING. Chỉ đơn COMPLETED được tính. |
| MISSING_AMOUNT | 1 | O012 ở dòng 4 có ô tiền trống. Khác với trường hợp này, O030 ở dòng 17 ghi rõ 0 VND nên vẫn là một đơn hợp lệ. |
| NEGATIVE_AMOUNT | 1 | O018 ở dòng 48 có số tiền −100 VND. |
| CURRENCY | 1 | O024 ở dòng 50 ghi 200 EUR. Đề chỉ quy định cách tính cho VND và USD. |

Từ 50 dòng còn 20 đơn. Trong đó, **19 đơn VND cộng được 9.640.000 VND** và đơn O006 đóng góp **21 × 24.100 = 506.100 VND**. Cộng hai khoản cùng đơn vị cho kết quả **10.146.100 VND**. Chênh lệch số học với bản nháp là 11.974.042. Vì phép cộng ban đầu trộn đơn vị tiền tệ, chênh lệch này không thể diễn giải thành khoản tiền thất thoát. [20 đơn được tính](../outputs/clean.csv) · [30 dòng bị loại](../outputs/excluded.csv)

## C07 dẫn đầu về doanh thu. Có nên dành toàn bộ ngân sách cho C07?

| Khách hàng | Doanh thu (VND) |
|---|---:|
| C07 | 2.086.100 |
| C02 | 1.940.000 |
| C01 | 1.780.000 |
| C03 | 1.540.000 |
| C06 | 980.000 |
| C04 | 960.000 |
| C05 | 860.000 |

Có thể truy ngược doanh thu của C07 về ba đơn: O013 đóng góp 820.000, O006 đóng góp 506.100 sau quy đổi và O020 đóng góp 760.000 VND. Tổng này cao hơn C02 **146.100 VND**. Nếu chi phí gắn với các đơn của C07 cao hơn chi phí của C02 quá 146.100 VND, thứ tự lợi nhuận giữa hai khách sẽ đảo ngược. File hiện tại không có giá vốn, chi phí phục vụ hay số tiền ưu đãi do doanh nghiệp chịu để kiểm tra điều kiện đó. [Tổng theo khách hàng](../outputs/summary.json)

**Với dữ liệu hiện có, em chưa đề xuất dành toàn bộ ngân sách ưu đãi cho C07.** Ngay cả khi bổ sung chi phí và xác định được khách có lợi nhuận cao nhất, vẫn còn câu hỏi khác: nếu không có ưu đãi, khách có mua đơn ấy với cùng giá trị không? Một voucher cho giao dịch vốn sẽ xảy ra có thể chỉ làm giảm phần lợi nhuận giữ lại.

Để xếp hạng lợi nhuận, cần ghép từng đơn với giá vốn theo sản phẩm, phí thanh toán, giao hàng thực chịu, chiết khấu và hoàn trả. Cần biết `amount` đã trừ khoản nào để tránh trừ hai lần. Để phân bổ ngân sách, cần thêm lịch sử nhận ưu đãi, chi phí thực trả và kết quả mua trong cùng kỳ của nhóm nhận ưu đãi và nhóm đối chứng tương đương. Khi đó mới so được **lợi nhuận tăng thêm sau chi phí ưu đãi** giữa các phương án.

## Cách đối chiếu

Bước đầu kiểm tra số lượng: 50 dòng bằng 20 đơn hợp lệ cộng 30 dòng bị loại. Năm nhóm lý do cộng lại cũng bằng 30. Sau đó cộng doanh thu theo hai hướng, từ từng đơn và từ bảy tổng theo khách. Cả hai đều ra 10.146.100 VND. Tuy nhiên, hai phép cộng vẫn có thể khớp nếu cùng giữ nhầm một đơn.

Vì vậy có thêm một phép kiểm tra đọc lại CSV gốc, nhóm theo ID, chọn dòng có số thứ tự nhỏ nhất và tính lại bằng `Decimal`. Chương trình này đối chiếu từng đơn trong `clean.csv`, từng bộ số dòng–ID–lý do trong `excluded.csv` và cả ba trường của `summary.json`. Toàn bộ khớp. Có thể chạy lại bằng lệnh dưới đây. [Mã đối chiếu](../tests/verify_bai1.py) · [Kết quả chạy](../outputs/verification_bai1.txt)

```bash
python tests/verify_bai1.py --input orders.csv --output-dir outputs
```

**Giới hạn.** Doanh thu ở đây được tính theo tỷ giá cố định và quy tắc trạng thái của đề. Với CSV sai cấu trúc hoặc số tiền không nguyên mà đề chưa cấp mã loại, chương trình báo lỗi đầu vào. Chương trình đối chiếu độc lập dùng cho file mẫu có một bản ghi trên mỗi dòng vật lý.
