# Kiểm toán kết nối DeepSeek trên Linux

Chạy từ gốc kho trên Debian hoặc Ubuntu có Python 3, Bubblewrap hỗ trợ `--disable-userns` và quyền tạo user, PID, mount và network namespace. Dùng tài khoản thông thường. Không cần Docker.

```sh
/usr/bin/python3 -I poc/connection-audit/audit.py
```

Mỗi lần chạy tạo một sandbox chỉ đọc. Probe chỉ phát một yêu cầu cố định qua stdout. Proxy một lần ở tiến trình cha kiểm tra nội dung và mã thoát trước khi quyết định có gọi mạng. Không mở cổng TCP, không chuyển tiếp URL tùy ý. Loopback trong namespace riêng không dùng chung với host.

Chế độ mặc định chỉ kiểm tra cách ly. Khi cần xác minh khóa, cấp DEEPSEEK_API_KEY qua môi trường riêng của tiến trình cha từ trình quản lý bí mật rồi chạy lệnh dưới đây. Không ghi khóa vào mã, lịch sử lệnh hoặc tệp nhật ký.

```sh
/usr/bin/python3 -I poc/connection-audit/audit.py --live
```

Proxy chỉ gửi GET /models đến api.deepseek.com qua HTTPS cổng 443, không theo chuyển hướng, không thử lại và không gọi chat. Sandbox nhận môi trường trống. Thư viện hệ thống được gắn chỉ đọc. Không gắn thư mục nhà, kho mã hay tệp cấu hình. Bài thử này không xác nhận hạn mức hoặc khả năng sinh văn bản.

| Kết quả | Ý nghĩa |
| --- | --- |
| isolated_only | Sandbox hoàn tất. Chưa gọi API. |
| available | API trả HTTP 200 với ít nhất một mã mô hình. |
| blocked busy | Có một lần kiểm tra đang giữ khóa tệp. |
| blocked sandbox_failed | Lỗi cách ly hoặc phản hồi probe sai. Không gọi API. |
| blocked audit_failed | Không thể bảo đảm ghi nhật ký. Kiểm tra quyền và dung lượng. |
| blocked khác | Thiếu khóa, lỗi mạng, phản hồi không hợp lệ hoặc lỗi HTTP. |

Nhật ký nằm tại `~/.artex-connection-audit/events.jsonl`, quyền 0600. Đối chiếu theo trường run. Bản ghi connecting là ý định kết nối, chưa xác nhận thành công. Nếu không có kết quả cuối, coi lần chạy là chưa xác minh. Dữ liệu không gồm khóa và nội dung trả về. Tài khoản chủ vẫn có thể sửa tệp. Khóa đồng thời chỉ có hiệu lực cho các lần chạy dùng chung tệp. Probe không tự mở quyền hay khởi động tác vụ ARTEX.

## Chính sách Guard

Khi bật trọng tài, Interceptor.Judge từ chối nếu hồ sơ mô hình không xác minh được, thiếu trọng tài, có cờ ModelFallback, quyết định sai định dạng hoặc ngữ cảnh bị hủy. Nhánh này ưu tiên hơn thiết lập cũ cho phép khi có lỗi. Các quyết định ask hợp lệ và việc chủ động tắt trọng tài vẫn giữ nguyên. Các đường xử lý riêng ngoài Judge không thuộc thay đổi này.

## Kiểm thử độc lập

```sh
(cd poc/connection-audit && /usr/bin/python3 -B -m unittest -v)
go test intercept/review_policy.go intercept/review_policy_test.go
```

Trong môi trường phát triển, kiểm thử độc lập đã đạt. Lần chạy Bubblewrap thật bị chặn ở NETLINK_ROUTE trước khi truy cập mạng. Không hạ mức cách ly để chạy tiếp. Chưa xác minh đường thành công trên máy Linux cho phép namespace, API thật hoặc toàn bộ gói Go của ARTEX.
