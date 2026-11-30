# Chọn và phối nhạc theo câu chuyện

Áp dụng khi dựng phim có nhạc nền hoặc cải thiện bản phối. Mục tiêu: nhạc hỗ trợ diễn biến, điểm nhìn và nhịp cảm xúc, đồng thời giữ rõ lời Nhật. Cường độ và số cue tùy tập; phim nhiều khoảng lặng vẫn có thể hiệu quả. Người dùng yêu cầu không nhạc thì giữ `music:[]`.

## Spotting trước khi chọn bản nhạc

Đọc các sự kiện E và thông tin mỗi nhân vật biết ở thời điểm đó. Chia nhịp theo thay đổi mục tiêu, mức nguy hiểm, phát hiện, hiểu lầm hoặc phản ứng. Ghi trong `Music-spotting.md`: khoảng nguồn, sự kiện/cue thoại liên quan, người dẫn điểm nhìn, trạng thái trước→sau, vai trò nhạc, motif/âm sắc, lý do vào/ra, chỗ im và nguồn WAV. Câu “cảnh này cần nhạc hay hơn” chưa đủ; ví dụ “chỉ vào nhịp trầm sau khi tin vàng công bố nguy cơ, dừng khi nhân vật bắt đầu tính kế”.

- **Thông tin và bí mật:** nhạc không tự kết tội một nhân vật hoặc tiết lộ tai họa trước nguồn, trừ khi nguồn đã tạo kịch tính biết trước. Lời dự báo tương lai không thành nhạc chiến thắng/sự kiện đã xảy ra. Tránh nhấn từng từ hoặc đổi nhạc theo mỗi cú cắt.
- **Hài và ngượng:** motif thưa, ngắn; chừa nhịp trước/sau câu chốt. Không phủ piano bi lụy lên lời nói nhầm. Dừng nhạc trước một câu hỏi có sức nặng thường hiệu quả hơn thêm tiếng nhấn.
- **Điều tra và tiết lộ:** nền ít nốt để nghe tên, số và nguyên nhân; tăng căng sau thông tin, không trước phần chưa biết. Điểm nhấn ngắn có thể dùng cho một phát hiện thật sự quan trọng, không bắt buộc cho mọi bảng chữ.
- **Nguy hiểm:** nhịp/pedal thấp hoặc hòa âm căng tăng theo mức đe dọa đã có. Cảnh suy nghĩ tìm kế thường cần bớt năng lượng so với cảnh truy đuổi. Không giữ một lớp cao trào liên tục xuyên tập.
- **Quan hệ và cảm xúc:** giữ motif cho quan hệ/ý niệm xuyên tập, đổi tiết tấu, hòa âm hoặc âm sắc khi trạng thái đổi. Sự nghi ngờ “hắn thích mình?” chưa phải xác nhận tình yêu; không áp nhạc tình cảm chắc chắn vào độc thoại nghi ngờ.
- **Khoảng lặng:** dành cho lời quyết định, phản ứng, chờ đợi, cú ngắt hài hoặc sau cú sốc. Ghi khoảng im cụ thể; không tự lấp vì hình tĩnh.

Nhạc và ambience/SFX có chức năng khác nhau. Không dùng nhạc để thêm sự kiện chưa xảy ra. Tiếng động theo hình chỉ thêm khi được yêu cầu hoặc phù hợp phạm vi dựng; giữ thành lớp riêng khi triển khai, không gọi tiếng động là một cue nhạc.

## Chọn/tạo âm nhạc

Ưu tiên nhạc người dùng cung cấp hoặc thư viện đã được phép sử dụng, phù hợp chất liệu series. Nếu có mô hình tạo nhạc local đã chạy được thì dùng theo lựa chọn người dùng; ghi model, prompt, seed và thông tin nguồn. Không tải/cài một mô hình lớn chỉ để đổi một cue nếu đã có tài nguyên phù hợp.

Giữ một bảng motif ngắn cho series: nhân vật/quan hệ/ý niệm, âm sắc, nhịp, màu hòa âm, các biến thể và thời điểm được phép xuất hiện. Chọn nhạc không lời, tiết chế vùng trung nơi giọng nói hoạt động; tránh giai điệu dày cùng lúc tên/số quan trọng. Chuẩn bị nhạc dài hơn **khoảng dựng đã giãn thoại** và đủ đuôi ngân. Ưu tiên kết câu nhạc hoặc fade theo nhịp; không tự tăng tốc nhạc cho vừa video.

Khi thiếu nhạc phù hợp, `scripts/score_sketch.py` tạo motif demo local bằng oscillator và nốt tự viết, không dùng mô hình nhạc hay bản thu bên ngoài:

```powershell
& $runtime.python -X utf8 -B "$skillDir\scripts\score_sketch.py" mystery .\music\mystery.wav --seconds 35 --seed 102
```

Các màu demo: `comedy`, `magic`, `mystery`, `discovery`, `threat`, `plan`, `suspicion`, `fragile`, `sting`, `outro`. Đây là bản nhạc phác để thử nhịp, không được giới thiệu là phối khí dàn nhạc, nhạc dân tộc thu thật hay model AI. WAV và JSON nguồn tạo được lưu cạnh nhau. Chỉ dùng màu hợp truyện, không cố dùng đủ danh sách. Bản phối hoàn thiện có thể thay WAV sau đó.

## Manifest và trộn

Ví dụ minh họa, thay mốc và lý do theo tập thực tế:

```json
{
  "music": [
    {
      "id": "M01",
      "from": 79.5,
      "to": 92.5,
      "file": "music/threat.wav",
      "purpose": "Nguy cơ vừa được tiết lộ; giữ căng qua phản ứng rồi rút trước lúc nghĩ kế.",
      "mood": "threat",
      "kind": "bed",
      "target_rms_dbfs": -28,
      "gain_db": 0,
      "fade_in": 0.6,
      "fade_out": 1.2,
      "duck_db": -12,
      "duck_attack": 0.12,
      "duck_release": 0.65
    }
  ],
  "music_silence": [
    {"from": 77.3, "to": 79.5, "purpose": "Chừa khoảng cho câu mở tin trước khi biết nguy cơ."}
  ],
  "music_dialogue_margin_db": 12,
  "mix_peak_dbfs": -2.5,
  "audio_stems": true
}
```

- `from/to`: giây **video nguồn**, cùng hệ mốc `shots`. Bộ dựng ánh xạ sau khi tạo TTS. Không nhập giây MP4 đã kéo dài vào đây. Ranh giới nằm trong cue được giãn theo tỷ lệ của cue; nếu cần nhấn đúng một âm tiết, phải kiểm audio và đặt lại mốc thay vì cho rằng đầu cue là thời điểm từ đó được đọc.
- `file`: tương đối trong dự án. Có thể dùng một `preset` piano thay `file`, nhưng không đồng thời. `purpose` bắt buộc cho nhạc cảnh. `id` duy nhất, `mood/kind` giúp đọc cue sheet; không tự chọn âm nhạc chỉ vì một nhãn.
- `target_rms_dbfs`: mức RMS toàn đoạn nhạc trước fade/duck, mặc định−28. `gain_db`: chỉnh thêm, mặc định0. Đây là điểm khởi đầu của bộ trộn, **không phải tiêu chuẩn LUFS hay mức bắt buộc của điện ảnh**. Bộ chuẩn hóa tăng tối đa24dB để tránh khuếch đại file gần im vô hạn.
- `duck_db`: giảm nhạc khi có WAV thoại, mặc định−12dB. `duck_attack/release` tính bằng giây; bắt đầu hạ trước câu và phục hồi êm sau phần có tiếng. Cue chỉ có chữ không kích duck. Bộ trộn đo tổng nhạc sau chồng lớp để bảo vệ câu nhỏ tiếng, với `music_dialogue_margin_db` mặc định10dB RMS. Chỉ số này không bảo đảm mọi phụ âm đều rõ; vẫn cần nghe.
- `fade_in/out`: giây **bản dựng**, tối thiểu0,01. Hai cue có thể chồng một đoạn ngắn để crossfade; dùng đầu/cuối có hòa âm tương thích. Các lớp được cộng, không ghi đè. Đừng chồng nhiều nền chỉ để tăng độ “điện ảnh”.
- `offset`: lấy nhạc từ giây này trong file. Mặc định0. File thiếu thời lượng sau retime gây lỗi rõ ràng; kéo dài asset hoặc chọn `loop:true` có chủ đích. `loop_crossfade` mặc định0,3 giây giảm tiếng nối; loop không tự bảo đảm đúng ô nhịp/hòa âm, nên chỉ dùng với bed đủ ổn định và nghe kiểm điểm nối.
- `music_silence`: tắt toàn bộ nhạc trong khoảng nguồn; fade ở bên ngoài ranh giới. Thoại không bị tắt. Không đặt sting vào vùng đã yêu cầu im.
- `mix_peak_dbfs`: trần sample peak mặc định−2dBFS; giảm cả thoại và nhạc cùng hệ số để giữ tỷ lệ. Không tự ép LUFS khiến mất động học. `audio_stems:true` xuất WAV thoại/nhạc mono24kHz như engine hiện tại; không tuyên bố stereo/surround.
- Dạng cũ `{"after":"23","preset":"piano1","gain":0.45}` tiếp tục chèn trong khoảng nghỉ. Không trộn `after` với `from/to` trong cùng mục; `gain` thuộc dạng cũ, nhạc cảnh dùng `gain_db`. Manifest v1 vẫn dùng được.

## Nghiệm thu và bàn giao

Render vào thư mục mới. Giữ `music-cues.json` đã retime, `QA.json`, cue sheet, manifest và nguồn WAV. QA âm thanh gồm: không mất/cắt thoại, tương quan AAC với mix, sample peak/clipping, chênh RMS thoại–nhạc theo cue, LUFS/LRA/true peak của file AAC. Bộ đo dùng phần `input_*` của [FFmpeg loudnorm](https://ffmpeg.org/ffmpeg-filters.html#loudnorm); kết quả xử lý của filter bị bỏ, không tự sửa audio đã xuất. Với mono, báo cáo đo native mono, chưa bù dual-mono. True peak trên0dBTP làm kiểm định lỗi; trên−1dBTP ghi cảnh báo cân nhắc thêm headroom. LUFS được báo, không coi một con số là chuẩn chung cho mọi nền tảng.

Nghe so sánh trước/sau bằng cùng mức giọng nói: đầu cảnh, vào nhạc sau tiết lộ, câu nhỏ, câu tên/số dài, chỗ crossfade/loop, khoảng lặng và kết. Kiểm nhạc có khiến người xem hiểu sai động cơ hoặc thời điểm không; có lấn tiếng, “thở” theo từng âm tiết hoặc đều đều suốt tập không. Chỉ nói đã nghe duyệt khi thực sự có khả năng nghe; nếu mới kiểm dữ liệu, giao bản nghe thử và nêu phần còn cần duyệt. Không dùng “QA đạt” để khẳng định hiệu quả cảm xúc đã đạt.

Khi sửa mixer, chạy `scripts/test_film_music.py` bằng Python runtime: kiểm retime, cộng lớp, ducking câu nhỏ, cue không giọng, im nhạc, loop, clipping và manifest cũ; sau đó dựng một tập thật. Không cần chạy lại bộ kiểm mã khi chỉ đổi lựa chọn nhạc trong một dự án.
