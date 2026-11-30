# Chuyển video gốc thành tranh màu bằng model local

Áp dụng khi người dùng chọn dựng từ khung hình gốc. Đây là lựa chọn thay cho viết prompt dựng lại toàn bộ cảnh từ văn bản. Giữ yêu cầu CapCut PC, timeline chỉnh sửa được, không tự render. Không tự tiếp tục những tập đã dừng. Thử một tập là ngoại lệ hợp lệ của đầu ra master; không cập nhật master khi chưa chọn bản thử.

## Pipeline tiết kiệm xử lý Codex

1. Chuẩn hóa tín hiệu phát hiện cảnh về 25 fps, 48×27 RGB, chạy TransNetV2 ONNX trên CPU. Dùng cửa sổ 100 khung, lấy 50 khung giữa, 25 khung ngữ cảnh mỗi phía. Ngưỡng 0,5 là preset, không phải chân lý biên tập.
2. Trong cảnh dài, chọn thêm khung khi thay đổi hình ảnh đủ lớn hoặc giữ quá 4 giây. Tránh các khoảng cuối quá ngắn; chọn khung rõ trong phần giữa, không chọn vùng chuyển cảnh nhòe. Giữ khoảng không lời và toàn bộ thời lượng nguồn.
3. RapidOCR phát hiện chữ cháy trong ảnh; chỉ inpaint polygon chữ. **Chặn box chiếm trên 8% ảnh hoặc cao trên 18% ảnh; tổng vùng xóa trên 12% phải để lại ảnh và ghi kiểm tra.** OCR từng nhận nhầm toàn bộ nửa màn hình/bàn tay thành Q/P/C; điểm confidence cao không đủ bảo đảm là chữ. Nhãn nghệ thuật bỏ sót cần mask ngoại lệ theo từng khung, không hardcode S001 cho mọi phim.
4. Qwen3-VL-2B Instruct Q4 + projector Q8 chạy local, tự mô tả người, quần áo, hành động, đồ vật, số người và split-screen. Cache theo hash ảnh. Mô tả có thể sai, không dùng thay nguồn đã kiểm. Không gửi 80 ảnh về Codex để viết 80 prompt.
5. Dừng model VLM do pipeline sở hữu trước khi nạp Z-Image. Z-Image Turbo Q5_K_M + Qwen3-4B Q4 + ae.safetensors, CPU offload, giới hạn VRAM 6 GiB trên RTX 3060 12 GB. Một worker GPU tuần tự, server giữ model nạp sẵn. Preset: img2img 0,70, 8 bước, Euler, CFG1, seed37025; ngoại lệ seed/prompt được lưu rõ. Không gọi cloud.
6. Với nguồn dọc, giữ đầy đủ ảnh giữa canvas1920×1080, nền hai bên lấy từ chính ảnh đó làm mờ. Không kéo dãn người, không tự crop thành ngang mất hành động. Preset script hiện giới hạn nguồn dọc9:16; nguồn ngang cần cấu hình/kiểm riêng. Cắt viền đen thực sự trước chuyển ảnh nhưng giữ split-screen có nội dung.
7. Dùng cùng warp25fps như audio package đã giãn, không lấy mốc nguồn trực tiếp đặt trên timeline TTS. Ảnh, từng câu thoại, từng cue MusicVAE và JA/VI là các lớp riêng trên CapCut. Không tái tạo nhạc/thoại nếu bản chốt không đổi.
8. Kiểm bảng ảnh nguồn–tranh theo lô; sửa đúng khung lỗi, giữ bản loại và lý do. Cảnh trống dùng prompt môi trường riêng, tránh từ mô tả người. Soát số người, râu/tóc/trang phục, vật quan trọng, tư thế và split-screen. Không dùng seed cố định như bằng chứng đã khóa nhân vật.

## Công cụ dùng lại

`scripts/run_source_img2img.py CONFIG --stage preflight|prepare|caption|convert|build|all [--deploy]`.

Các helper trong `scripts/source_img2img/` được sao chép vào output riêng. Config mẫu đã chạy preflight trên máy này ở `E:/LAM HOANG FILM/TuyenDuongTroVe-ZImage-CapCut/Experiments/source-img2img-Tap01-v1/pipeline-config.json`. Chọn **thư mục output mới** cho lần chạy mới; thử nghiệm cũ giữ script/provenance riêng, không ép chuyển cache cũ sang fingerprint mới. Thay source_video, source_episode và audio_package đúng tập. `title_masks` và `frame_overrides` là ngoại lệ theo nguồn; xóa các giá trị mẫu khi dùng tập khác.

Pipeline xác minh file/runtime, hash nguồn/model/cấu hình, từ chối cache khác nội dung, kiểm cổng loopback và chỉ dừng child process chính nó tạo. Không tắt service CapCut hoặc process không thuộc pipeline. Nếu cổng đã có worker, kiểm danh tính/trạng thái thay vì chạy trùng. Không tải lại model mỗi tập. Helper convert resume được theo hash; sửa input/settings phải dùng phiên bản mới.

`all` chuẩn bị ảnh và preflight timeline rồi dừng trước native build khi chưa có `visual-review.json` với `status: reviewed_for_trial`. Đây là kiểm chất lượng nội bộ, **không yêu cầu xin phép người dùng lần nữa**; agent có thể xem contact sheets, sửa lỗi, ghi review rồi chạy build. Ghi cả hạn chế còn lại, không tự tạo báo cáo review đạt khi chưa xem ảnh. `--deploy` chỉ tạo draft phiên bản mới, tuyệt đối không export. Script không tự nối master; dùng quy trình master đã có sau khi chọn bản thử.

## Giới hạn và chứng cứ

- Img2img0,70 tăng độ vẽ màu nhưng có thể đổi nét mặt, chất liệu khăn/áo, tuổi và độ cách điệu giữa các khung. Chưa phải video stylization có ràng buộc thời gian hay khóa identity.
- Khi dùng nguồn gốc, bối cảnh/đồ vật vẫn thuộc hình gốc; không gọi là đã Nhật hóa hình hoàn toàn dù thoại Nhật được tái dùng.
- VLM dùng token trên máy; con số đó không phải token Codex/cloud. Chỉ báo tiết kiệm Codex đã đo hoặc mô tả cấu trúc, không bịa tỷ lệ tiết kiệm.
- Kiểm JSON/media không thay kiểm UI CapCut, nghe nhạc/thoại hoặc đánh giá chuyển động. Ghi rõ pending nếu chưa xem/nghe.
- Tập01 thử: nguồn179,88s,61cảnh phát hiện,80khung chọn, timeline thoại215,12s. Các sửa OCR/title/split-screen là bài học của mẫu, không phải bảo đảm mọi tập tự động đạt.

Nguồn kỹ thuật: [TransNetV2 chính thức](https://github.com/soCzech/TransNetV2), [bản ONNX cộng đồng đã dùng](https://huggingface.co/elya5/transnetv2), [Qwen3-VL GGUF chính thức](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF), [llama.cpp](https://github.com/ggml-org/llama.cpp), [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), [capcut-mate](https://github.com/Hommy-master/capcut-mate).
