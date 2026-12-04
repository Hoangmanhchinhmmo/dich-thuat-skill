# Nhiều góc nhìn, nhịp truyện tranh

Áp dụng khi dựng phim tranh hoặc người dùng muốn thêm ảnh, nhịp gọn hơn. Giữ công cụ tạo ảnh và loại đầu ra đã chọn trong chat; yêu cầu sửa nhịp không tự chuyển ImageGen sang Z-Image hay đổi MP4 sang timeline. Không tự khởi động các tập ngoài phạm vi được giao.

## Khóa nội dung trước khi đổi nhịp

Kế thừa source, ánh xạ và thoại đã kiểm. Giữ nguyên ID, thứ tự, ja/vi, vai, cách đọc và tốc độ giọng; không cắt câu lặp có chức năng, độc thoại, chữ/tin nhắn hay âm tiết. Timecode SRT nguồn bất biến; SRT của bản dựng có thể đổi theo cùng ánh xạ với hình, nhạc, nhãn và chương. Ghi riêng những bất định từ bản nguồn, không coi kiểm hash là chứng minh bản dịch đúng nghĩa.

Lập bảng nhịp nguồn → sự kiện/ý → người biết → hành động/đạo cụ → cú máy → thời điểm dựng. Giữ thứ tự tiết lộ, đặc biệt đáp án cuối/hồi tưởng. Không vẽ một hành động đã hoàn tất khi nguồn mới chỉ nghĩ, hỏi hoặc chờ. Mọi cảnh không lời có hành động/biểu cảm mang nghĩa phải có ít nhất một cú đủ thời gian nhận biết.

## Tạo ảnh theo nhu cầu kể chuyện

Chọn ảnh riêng cho lượt đổi người nói quan trọng, phản ứng nghe, đổi địa điểm, bước hành động và đạo cụ quyết định. Lập bộ toàn cảnh định vị, trung cảnh tương tác, đảo vai qua vai và cận phản ứng. Khi chỉ đổi cỡ khung, được crop; khi đổi vị trí máy/phối cảnh phải sinh ảnh mới. Không tính crop/pan hay bản sao là ảnh hoặc góc nhìn mới.

Với đối thoại truyện tranh, thử cú 2–5 giây trên timeline **sau giãn thoại**, rồi chỉnh theo câu và cảm xúc. Cú trên 6 giây là điểm cần xem lại, không phải lỗi buộc phải cắt. Nếu một câu dài cần nhiều ảnh, dùng góc người nói/người nghe/đạo cụ đã có trong sự kiện ấy; không thêm tình tiết để đạt chỉ tiêu ảnh. Chuyển cảnh/đặc tả có thể ngắn hơn; tránh chớp hình không đọc được. Tạo ảnh cận riêng khi crop làm mất mắt, tay, nội dung điện thoại hoặc độ nét.

Giữ hồ sơ mặt, trang phục, ánh sáng, hướng nhìn, trục 180 độ và tay cầm đồ. Mỗi prompt ghi tham chiếu và điều được phép đổi. Khi hồi tưởng, dùng phiên bản đúng thời điểm; không đưa nhân vật đã rời đi trở lại cảnh hiện tại. Kiểm bảng tranh trước khi dựng. Báo số file ảnh mới, ảnh tái dùng, góc nhìn thực và cú crop riêng; không đặt một số ảnh cố định cho mọi tập.

## Rút khoảng lặng có chủ đích

Đọc hành động trong khoảng không thoại trước khi rút. Khoảng chuyển lời thông thường có thể thử tối đa 0,6 giây, mở cảnh 1 giây, kết phản ứng 2 giây. Đây là điểm xuất phát, không phải cắt đồng loạt: cuộc tái ngộ, đi lại, nhận tin, thay không gian hay cú hé lộ cần override có lý do. Không kéo dài cảnh chỉ để dùng hết nhạc; cắt/fade nhạc theo nhịp mới. Khoảng nằm bên trong câu hoặc cue chữ chỉ hiện hình không bị cắt tự động.

`episode.json` hỗ trợ opt-in:

```json
"pacing": {
  "mode": "manga",
  "gap_max_seconds": 0.6,
  "opening_max_seconds": 1,
  "tail_max_seconds": 2,
  "gaps": [{"before":"10","seconds":8,"purpose":"Giữ bước đến gần, hai ánh nhìn và ngập ngừng của cuộc tái ngộ"}]
}
```

`before` là ID chuỗi của cue kế tiếp; `seconds` là trần khoảng nghỉ, không tự kéo dài nguồn. Không cấu hình `pacing` thì giữ hành vi cũ. `film_pacing.py` chỉ rút khoảng giữa các cue, không rút WAV hoặc thời gian đọc phụ đề. `film_picture.warp` nội suy cả khoảng nghỉ và đuôi; mọi consumer phải dùng cùng hàm. Các override phải tham chiếu cue có thật và có lý do. `pacing-QA.json` ghi phần đã rút. Nếu các cú trong một khoảng bị nén quá ngắn, bớt cú trùng nghĩa hoặc tăng thời gian override; không xóa hành động cần thiết.

## Kiểm bản thử

Lưu phiên bản thử riêng, không ghi đè bản đã duyệt. So ID/nội dung/vai/reading/tham số giọng với bản trước, kiểm đủ sự kiện và thứ tự tiết lộ. Kiểm map đơn điệu, toàn bộ cue/shot nằm trong thời lượng, không cắt đầu/cuối WAV, cue im tiếng vẫn im tiếng, nhãn/nhạc không tràn. So phụ đề nguồn timecode byte-for-byte; đo thời gian dựng và tổng khoảng lặng trước/sau.

Xem các góc mới và cắt nối, đầu/giữa/cuối, chữ Nhật–Việt, chi tiết điện thoại, phản ứng và câu kết. Đo phân bố độ dài cú, số ảnh thực dùng và cue đọc dày. Kiểm kỹ thuật và đối chiếu nội dung không thay nghiệm thu nghe/xem toàn tập; ghi rõ phần chưa làm.
