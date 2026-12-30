# Kiểm tra DeepSeek Harness cục bộ

PoC độc lập chỉ gửi một yêu cầu JSON-RPC `initialize` qua stdio tới [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) với profile `sdk-minimal`. Bài thử kiểm tra tên runtime, không tạo phiên tác vụ, gửi prompt, chạy công cụ hay kết nối với bộ điều phối ARTEX. Không cần khóa API. Chuỗi khóa giả chỉ dùng để khởi tạo adapter.

## Chạy trên máy có Docker với Linux containers

Từ thư mục gốc của kho, chạy từng lệnh dưới đây trong PowerShell hoặc Bash. Chỉ bước dựng ảnh cần Internet. Bước này tải ảnh Node và gói npm, dùng dung lượng đĩa và cache Docker. Phiên bản dsh được ghim, các phụ thuộc gián tiếp có thể thay đổi.

```sh
docker build -t artex-harness-check ./poc/harness-check
docker run --rm --init --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777 --cpus=0.5 --memory=512m --memory-swap=512m --pids-limit=48 --cap-drop=ALL --security-opt=no-new-privileges --log-driver=none artex-harness-check
```

Giữ nguyên các giới hạn. Không gắn thư mục máy chủ, socket Docker hoặc khóa thật. Profile có khả năng chạy shell nên cần lớp cô lập bên ngoài. Xem [cảnh báo của DeepSeek](https://github.com/deepseek-ai/deepseek-harness/blob/master/SAFETY.md). Bước kiểm tra giao diện mạng trong mã chỉ giúp phát hiện cấu hình sai.

## Đọc kết quả

- Mã thoát 0 và `PASS initialize` xác nhận runtime trả lời đúng. Trường version là phiên bản runtime do SDK báo.
- Cảnh báo về `api.deepseek.com/models` là dự kiến khi bị chặn mạng. SDK dùng danh mục tích hợp. Kết quả không xác nhận xác thực, số dư hay suy luận trực tuyến.
- Mã khác 0 là lỗi. Kiểm tra thông báo về mạng, quyền ghi, phản hồi hoặc thời gian chờ. Giới hạn nhận là 64 KiB trên stdout của SDK, chờ phản hồi 25 giây và giới hạn ngoài 35 giây.
- Container và thư mục tạm tự xóa khi kết thúc. Xóa ảnh sau thử nghiệm bằng `docker image rm artex-harness-check` nếu không dùng nữa.
