# Kịch bản tiếng Nhật

Xác định người nói theo đoạn âm thanh, hình, khẩu hình và cảnh trước/sau. Giữ cùng giọng cho lời dẫn ngôi thứ nhất và nhân vật đó. Chỉ thay vai khi người nói thực sự đổi. Không suy ra người nói từ người đang xuất hiện trên màn hình nếu cảnh có lời ngoài hình. Với người chưa xác định, ghi tên vai trung tính và nêu điểm cần duyệt.

Giữ bối cảnh, quan hệ họ hàng, động cơ, số tiền, đơn vị và thời điểm. Tên Trung Quốc cần một cách đọc ổn định. Xưng hô tùy vai và vị thế, bỏ đại từ thừa, dùng câu ngắn nói được trong thời lượng. Khi lời dịch dài, viết lại theo ý và nhịp trước khi tăng tốc. Đối chiếu lại từng câu, kể cả mỉa mai, khoảng ngập ngừng và chuyển cảnh.

## Tệp dữ liệu UTF-8

- `series/characters.json` ánh xạ tên gốc với tên Nhật, vai, cách xưng hô và mô tả. `series/glossary.json` giữ tên riêng và thuật ngữ. Cập nhật `series/story_memory.md` sau tập đã duyệt. Đọc lại trước tập tiếp theo.
- `series/voice_cast.json` dùng cùng định danh vai với kịch bản. Lấy đúng tên và style ID từ `/speakers`. Khóa theo vai sau khi chọn giọng.

```json
{
  "主人公": {"name": "四国めたん", "style": 2, "speed": 1.08, "pitch": -0.02, "intonation": 1.1},
  "店員": {"name": "春日部つむぎ", "style": 8, "speed": 1.1}
}
```

- `EPxxx/dialogue.json` là mảng lời thoại sạch. Đơn vị giây, tăng dần, mỗi lượt một người, không chồng hoặc vượt hình. Trường `reading` tùy chọn dành cho phát âm. Câu dài có thể ngắt bằng `\n` trong `ja`. Tùy chỉnh `pitch`, `speed`, `intonation` trên từng câu khi cần. Không chèn chỉ dẫn cảm xúc vào lời đọc.

```json
[
  {"start": 0.2, "end": 2.4, "role": "主人公", "zh": "请给我发票。", "ja": "領収書をお願いします。"},
  {"start": 2.6, "end": 4.1, "role": "店員", "zh": "请稍等。", "ja": "少々お待ちください。"}
]
```

- `EPxxx/matched.json` là mảng theo đúng thứ tự từng mục của `raw.zh.srt`, thí dụ `[["主人公","領収書をお願いします。"],["店員","少々お待ちください。"]]`. Kiểm tra số và thời gian tệp xuất bằng trình nhập Dịch ngoài. Nếu bản gốc thiếu hẳn một lượt, bổ sung vào dialogue và chỉ rõ hạn chế của bản nhập. Không nhét hai nhãn vào một mốc.
- `EPxxx/cards.json` tùy chọn cho mốc thời gian trên hình, địa điểm hoặc kết thúc tập. Mẫu `[{"start": 4.3, "end": 6.1, "ja": "前日"}]`. Đây là phụ đề hình, không phát giọng.
