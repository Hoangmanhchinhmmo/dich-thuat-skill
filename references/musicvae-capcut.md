# MusicVAE local và dựng CapCut

Lựa chọn hiện tại: Z-Image Turbo local → VOICEVOX Nhật → MusicVAE local → **CapCut PC timeline, không render**. Ưu tiên [quy trình PC](capcut-pc-timeline.md). Tài liệu nhập/xuất web lịch sử chỉ là tài liệu lịch sử và chỉ áp dụng khi người dùng yêu cầu web hoặc xuất video trở lại. Không chạy trình render FFmpeg cũ. Chỉ đọc các skill plugin web và dùng connector web khi người dùng yêu cầu chế độ web rõ ràng; quy trình PC local không cần upload, session web hoặc đăng nhập plugin.

## Chuẩn bị giọng và thời gian

`scripts/prepare_capcut_audio.py manifest.json output_dir --cache existing_voice_cache` dùng runtime Python của skill để tạo Dialogue.wav khô, timeline.json, JA_VI.srt/ass và credits. Không tạo video. Tái dùng cache có khóa nội dung/giọng/engine; không suy giọng từ MP4 đã trộn. Đối chiếu timeline và nội dung nguồn trước khi làm nhạc, vì TTS có thể kéo dài bản dựng. Các cue chỉ hiện chữ giữ role=null và không kích ducking.

## Sinh motif thật và phối nhạc

`scripts/musicvae_generate.cjs runtime_dir checkpoint_dir output.json [seed] [count]` chạy bằng Node>=18 với `@magenta/music@1.23.1`. Dùng entry Node music_vae, không nạp bundle trình duyệt có Tone OfflineAudioContext. HTTP chỉ lắng nghe loopback và chỉ phục vụ config, weights_manifest, shard của checkpoint được chỉ định. Giữ raw NoteSequence, seed, package version, SHA256 checkpoint và output; cache raw output là căn cứ tái tạo, không hứa seed giống hệt trên mọi backend.

Checkpoint mel-2bar-small đang cài chỉ sinh giai điệu đơn âm 2 ô nhịp. Không gọi kết quả đó là cả bản phối dàn nhạc. Pipeline sau đó chọn motif có tiết tấu và âm vực phù hợp, chuyển giọng, tạo câu đáp/biến thể, bè bass, hợp âm rải, dây dài, nhạc cụ điểm và cadence. Ghi rõ phần model và phần arranger. Không thay motif bằng oscillator rồi gắn nhãn MusicVAE.

`scripts/musicvae_arrange.py plan.json new_output_dir` chạy bằng Python có numpy. Plan gồm đường dẫn `timeline`, `dialogue`, `motifs`, `piano`, `samples`, `ffmpeg`; `cues` gồm `id, from, to, mood, motif_index, purpose` cùng tùy chọn bpm/intensity/target_rms_dbfs; `silence` gồm `from,to,purpose`. Mọi mốc plan là giây NGUỒN, tự warp theo timeline sau VOICEVOX. Không dùng mốc bản dựng làm mốc nguồn. Chọn cue theo sổ sự kiện và thông tin đã tiết lộ, không tự suy truyện từ từ khóa mood. Mẫu plan tập01 Tuyến đường trở về là ví dụ cấu trúc, không dùng lại thời gian/cảm xúc cho tập khác.

Moods hỗ trợ: anticipation, longing, memory, fragile, resolution, comedy, magic, mystery, threat, plan, suspicion, discovery, outro, sting. Dùng motif cố định cho nhân vật/quan hệ xuyên tập; đổi biến thể khi diễn biến thay đổi. Giữ khoảng lặng cho thông tin/câu chốt, không báo trước câu đáp bằng nhạc kết có hậu.

Sampler dùng WAV piano đã cài của Simon Dalzell/Ivy Audio/Versilian, cùng mẫu VSCO2 Community Edition CC0 từ repo chính thức sgossner/VSCO-2-CE. Giữ license, đường dẫn nguồn, pitch gốc và SHA256. Tên octave của VSCO dùng C3=middle C: cello-A2 MIDI57, violin-A3 MIDI69, pizz-C3 MIDI60, glock-C5 MIDI84. Piano Player012/014/...026 tương ứng MIDI45/49/...73. Không đoán octave chỉ từ tên file. Không tải cả thư viện khi chỉ cần vài mẫu.

Đầu ra gồm WAV phối từng cue, MIDI có nhiều bè, JSON note events và provenance, Dialogue.wav và Music.wav, Listening-preview.wav stereo, cue `*-capcut.wav` đã fade/duck. Nếu cue chồng nhau, nhập full Music.wav để tránh cộng nhạc hai lần; còn mỗi cue WAV phối gốc để chỉnh. QA bắt buộc: độ dài, cue trong timeline, motif thật, im nhạc tại vùng silence, không clip, margin RMS thoại/nhạc, tính liên tục. QA số không thay nghe duyệt nhạc/cảm xúc; ghi đúng tình trạng nghe thực tế.

## Dựng timeline CapCut PC

Chạy scripts/prepare_pc_audio_package.py với timeline.json, score_dir và thư mục package mới để giữ từng câu thoại chỉnh sửa được. Package ghi đúng tệp nhạc đã fade/duck hoặc full stem khi cần; không nhập đồng thời clip thành phần và stem tổng.

Sau khi QA tranh, chạy scripts/build_pc_timeline.py với thư mục tập, pc-audio-package.json và --check-only, rồi dựng/deploy theo [quy trình PC](capcut-pc-timeline.md). Giữ ảnh/thoại/nhạc/JA/VI thành các lớp native, font local và snapshot đầu vào. Không cần plugin upload hoặc tài khoản web cho bước này.

Kiểm peak, độ dài, khoảng lặng và margin thoại–nhạc ở nơi thực sự có chồng âm; margin=null khi không có chồng âm không phải lỗi ducking. Ghi riêng tình trạng nghe duyệt. Dự án lưu thành công không đồng nghĩa đã kiểm trong UI hoặc xuất MP4.

Hướng dẫn plugin web cũ nằm ở [CapCut web lịch sử](capcut-web-legacy.md), chỉ áp dụng khi được yêu cầu rõ ràng.
