# Phụ đề Nhật–Việt kiểu Mincho

1. Dịch từ cùng nguồn đã kiểm tra. Giữ số thứ tự và thời gian cue. Tạo SRT UTF-8 với đúng hai dòng nội dung mỗi cue, tiếng Nhật trước và tiếng Việt sau. Hai dòng diễn đạt cùng một lời thoại. Nếu đã có bản Nhật được duyệt, lấy bản đó làm dòng trên.
2. Kiểm tra cue, thời gian và dấu tiếng Việt trước khi kết xuất. Khi một dòng quá dài, biên tập cho vừa khung và giữ ý. Giữ hai dòng theo từng cue ngay cả ở đoạn kết.
3. Dùng script đi kèm để tạo ASS với font Noto Serif CJK JP Bold, hai dòng vàng viền đen và dải nền tối. Dải nền nằm ở y=1222 trên hệ tọa độ 1080×1920. Điều chỉnh `--band-top` theo vùng thoại trong video nguồn. Bố cục dành cho video dọc 9:16.

Để tạo ASS, dùng Python 3.10 trở lên và cài Pillow bằng `python -m pip install Pillow`. Để gắn phụ đề lên video, cần FFmpeg có bộ lọc ASS/libass và bộ mã hóa libx264. Có thể chỉ định đường dẫn FFmpeg bằng `--ffmpeg`.

Nếu có `windows-runtime.json` cạnh SKILL.md, đọc tệp đó. Dùng đường dẫn `python` trong tệp để chạy script, thay cho lệnh `python` ở ví dụ, và truyền đường dẫn `ffmpeg` bằng `--ffmpeg` khi xuất MP4. Dùng `python` từ cùng tệp để chạy công cụ kiểm tra SRT.

```text
python -X utf8 "<skill-dir>/scripts/render_ja_vi.py" "phim.ja-vi.srt" "phim.ja-vi.ass"
python -X utf8 "<skill-dir>/scripts/render_ja_vi.py" "phim.ja-vi.srt" "phim.ja-vi.ass" --video "phim.mp4" --mp4 "phim.ja-vi.mp4"
```

Hai lệnh là hai cách chạy riêng. Thay `<skill-dir>` bằng đường dẫn thật và chọn tên ASS mới. Lệnh thứ hai kết xuất từ video nguồn với bố cục ASS, sao chép luồng âm thanh và ghi MP4 mới. Dùng video nguồn trước khi gắn phụ đề để tránh chồng hai lớp chữ.

Xem mẫu ở đầu, giữa và cuối video kết xuất. Ưu tiên cue dài, cue có dấu tiếng Việt và đoạn cuối. Giao MP4 nếu được yêu cầu, cùng SRT và ASS để chỉnh sửa.
