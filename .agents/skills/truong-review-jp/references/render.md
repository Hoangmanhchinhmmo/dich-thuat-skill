# Lồng tiếng cục bộ

Trên Windows, mở VOICEVOX và kiểm tra `Invoke-RestMethod http://127.0.0.1:50021/speakers`. Chọn style giọng nói có sẵn trên máy. Ở Truong Review, lấy thư mục cài từ shortcut hoặc vị trí EXE, đọc riêng `models_root_dir` từ Data/settings.json, mặc định là Data/xtrans_ai. Không in toàn bộ cấu hình. Kiểm tra Python của môi trường Demucs và checkpoint đã tải. Ví dụ PowerShell chạy tại thư mục skill sau khi gán `$ep` và `$models`:

```powershell
$video = (Get-Content -LiteralPath "$ep/input.json" -Raw -Encoding UTF8 | ConvertFrom-Json).video
$demucs = Join-Path $models 'venv/demucs/Scripts/python.exe'
$checkpoint = Join-Path $models 'models/torch-demucs/hub/checkpoints/955717e8-8726e21a.th'
python -X utf8 scripts/separate_audio.py "$video" "$ep/background.wav" --vocals "$ep/work/vocals.wav" --python "$demucs" --checkpoint "$checkpoint" --device cuda
python -X utf8 scripts/speak.py "$ep"
python -X utf8 scripts/render.py "$ep" --band 0.668 --credit-at 31
```

Chọn CPU khi cần. Chỉ dùng checkpoint tin cậy cài sẵn. Khi dùng lại nền có sẵn, kiểm tra đúng nguồn và thời lượng. Giữ track cũ ngoài bản mix, dùng nền Demucs và WAV lồng mới. Nếu còn thoại Trung, kiểm tra đoạn đó và giảm hoặc tắt riêng phần nền lỗi. Nếu cần bản chỉ có giọng, dùng WAV nền im lặng cùng thời lượng. Không tự trộn lại tiếng gốc.

Kiểm tra `voice_script.json` sau tổng hợp, nhất là kana của tên, số, trợ từ và từ đa âm. Đối chiếu cách đọc mong muốn, thay `reading` bằng chữ Hán hoặc katakana rõ nghĩa nếu kana bị phân tích sai. Đọc lại cảnh bằng tiếng Nhật để kiểm tra độ tự nhiên. Chạy lại speak và render sau khi sửa. Thư mục `voices/cache` dùng phiên bản engine, giọng, lời và cấu hình để tái sử dụng câu đã hoàn tất.

Lấy ảnh tại nhiều cảnh, đo tâm chữ Trung chia cho chiều cao hình để đặt `--band`. Trình dựng đặt chữ Nhật trên dải nền đậm. Chữ bên ngoài dải, logo hoặc nhãn nhân vật gốc vẫn có thể nhìn thấy. Kiểm tra từng vị trí nếu chữ di chuyển. Đặt `--credit-at` theo thời lượng thực tế thay vì sao chép mốc mẫu. Xem `credits.txt` và [quy định VOICEVOX](https://voicevox.hiroshiba.jp/term/) cùng quy định từng giọng khi phát hành.

Đọc `quality_report.json`, so với ffprobe nguồn. Tệp đầu ra phải giải mã được, có đúng một track âm thanh Nhật, không cắt hình, không vỡ tiếng. Dùng ASR trên nền và bản lồng để phát hiện sai sót, không coi nhận dạng tự động là nghe duyệt của người bản ngữ.
