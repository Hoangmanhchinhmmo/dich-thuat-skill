# Dịch phụ đề mà giữ đồng bộ

## Bảo toàn tệp

- SRT: giữ ID, thứ tự và dòng timestamp nếu không được yêu cầu retime; không gộp/tách cue. Dịch câu theo ngữ cảnh nhiều cue rồi phân bổ ý đúng cue tương ứng, không dời lời tiết lộ sang trước.
- VTT: giữ header, cue ID, setting, NOTE và khối STYLE/REGION; chỉ dịch văn bản hiển thị đúng phạm vi.
- ASS/SSA: giữ section, style, field, time, layer, override tag và `\N`; chỉ dịch trường Text. Không tách dòng Dialogue theo dấu phẩy trong nội dung.
- Giữ nhãn người nói, hiệu ứng âm thanh và chữ trên màn hình nếu có trong phạm vi. Không tự tạo SDH từ nguồn chỉ có thoại.
- Chưa có audio/video thì không đoán lip-sync, điểm cắt cảnh, người nói hoặc lỗi nghe. Không tăng tốc lời đọc chỉ để ép bản dịch khớp thời gian.

## Câu ngắn và tốc độ đọc

Theo profile người dùng/nền tảng. Với tiếng Việt chưa có profile, có thể dùng mốc tham khảo Netflix: 2 dòng, 42 ký tự/dòng; 17 ký tự/giây cho người lớn, 13 cho trẻ em. Đây không phải yêu cầu bắt buộc của SRT hay LHtrans.

Ngắt dòng theo ngữ nghĩa; tránh chia tên riêng, số–đơn vị và cụm từ gắn chặt. Rút gọn cách diễn đạt khi cần nhưng giữ phủ định, điều kiện, chủ thể, số tiền và tình tiết. Nếu không đạt mốc mà giữ ý, báo cue cần xem lại; không tự đổi thời gian.

## Kiểm tra SRT

Ví dụ profile tiếng Việt cho người lớn:

```text
python "<skill-dir>/scripts/validate_srt.py" "phim.vi.srt" --source "phim.zh.srt" --max-lines 2 --max-cpl 42 --max-cps 17
```

Thay `<skill-dir>` bằng thư mục thật. Script dùng Python 3 và stdlib, không chỉnh sửa tệp. Mặc định đọc UTF-8 có/không BOM. Với mã hóa khác, truyền `--encoding` hoặc `--source-encoding`; không giải mã bỏ ký tự lỗi.

JSON có `errors` cần sửa, `warnings` cần xem lại; exit 0 khi không có lỗi cấu trúc, kể cả còn warning; exit 1 khi có lỗi kiểm tra; exit 2 khi không thể đọc/parse. Warning không có nghĩa phụ đề đạt chuẩn. Tốc độ dùng ký tự Unicode NFC, gồm khoảng trắng, bỏ tag hỗ trợ và xuống dòng; là phép đo gần đúng, không thay kiểm tra bằng mắt.

Script so ID/thời gian với nguồn, kiểm một số HTML/ASS tag và placeholder. Không đánh giá đúng nghĩa, toàn bộ markup, độ khớp tiếng hay mọi từ chưa dịch. Khi được phép retime, `--allow-retime` bỏ so timestamp nhưng vẫn kiểm cue/ID. Khi được yêu cầu gộp/tách cue, kiểm đầu ra độc lập bằng cách bỏ `--source` và đối chiếu nội dung thủ công.
