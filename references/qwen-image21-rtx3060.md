# Thử nghiệm Qwen Image 2.1 trên RTX 3060 12 GB

Nhánh: `experiment/qwen-image-2.1-rtx3060`, từ `codex-imagegen`.

## Phạm vi và lựa chọn

- Qwen Image 2.1 **Turbo** 7B, GGUF **Q4_K_M** của Unsloth, khoảng 4,20 GB.
- Qwen3-VL 8B Instruct **Q4_K_M** chính thức, khoảng 5,03 GB; vision projector F16 khoảng 1,16 GB cho ảnh tham chiếu.
- `qwen_image_2.1_vae_bf16.safetensors`, khoảng 0,68 GB. Không thay bằng VAE của Qwen Image cũ hoặc Wan.
- Euler, CFG 1, **8 bước**, sigma preset `qwen-image-2.1-turbo`. Không dùng lịch Turbo cho checkpoint base.
- Khởi đầu **1024×576**, batch 1; hai chiều chia hết cho 32. Offload RAM, flash attention, VAE tiling và ngân sách 9 GiB giúp dành dung lượng cho desktop. Đây là ngân sách runtime, không phải cam kết tổng VRAM luôn dưới 9 GiB.
- Máy thử: RTX 3060 12 GB, RAM 64 GB. Không kết luận tương thích cho RTX 3060 laptop 6 GB hoặc máy ít RAM.

[Manifest](../assets/qwen-image21-rtx3060.json) khóa repository, revision, tên, kích thước và SHA-256 từng model. Tổng weights khoảng 11,06 GB; tải từng đoạn cần thêm dung lượng tạm bằng một bộ weights trước khi kiểm hash và dọn các đoạn tải.

## Chạy trên Windows

Cần Python 3.11+ (chạy ảnh dùng stdlib), `curl.exe`, `nvidia-smi`, bản CUDA của stable-diffusion.cpp hỗ trợ `--max-vram`, `--flash-attn`, preset sigma 2.1 và ảnh tham chiếu. Runtime của lần thử được chép riêng từ bản local commit `3d0df00`; không cập nhật đè runtime Z-Image.

Đặt `sd-cli.exe` và các DLL CUDA/phụ thuộc trong `<root>/runtime/`. Kiểm `sd-cli.exe --version`, `--help` và `--list-devices` trước khi tải. Bản Windows CUDA có tại [stable-diffusion.cpp releases](https://github.com/leejet/stable-diffusion.cpp/releases); phải lưu phiên bản thực tế vì CLI có thể thay đổi.

Ví dụ từ thư mục skill, thay `python` bằng Python của máy:

```powershell
python scripts/setup_qwen_image21.py --root 'E:\LAM HOANG FILM\Qwen-Image-2.1-ThuNghiem'
python scripts/qwen_image21.py --root 'E:\LAM HOANG FILM\Qwen-Image-2.1-ThuNghiem' --prompt-file 'prompt.txt' --output 'E:\LAM HOANG FILM\Qwen-Image-2.1-ThuNghiem\output\sample.jpg'
```

Để thử giữ nhân vật/góc máy, thêm `--reference 'anh-da-duyet.png'`; có thể lặp cờ để truyền nhiều ảnh. Không chỉ dựa vào seed/prompt để tuyên bố giữ được danh tính. Mỗi lần thử dùng tên output mới; script không ghi đè ảnh hoặc báo cáo cũ. `--width`, `--height`, `--max-vram`, `--seed` là tùy chọn thử, không tăng tất cả cùng lúc.

Ảnh toàn khung dùng cho phim nên xuất `.jpg` trực tiếp bằng runtime để không có alpha. Model 2.1 có thể xuất PNG RGBA với điểm bán trong suốt dù prompt không yêu cầu: hai PNG thử có alpha tối thiểu 175 và 56. Nếu cần PNG hoặc lớp trong suốt, giữ bản gốc và kiểm alpha trước khi dựng; không tự coi PNG là ảnh nền đục hoàn toàn.

Downloader tải từng đoạn có thể tiếp tục ở lần chạy sau, ghép rồi kiểm SHA-256 trước khi đổi sang tên cuối. Nếu hash sai, dừng và giữ file để kiểm; không dùng file hỏng. Không tải weights/runtime vào repo skill.

## Kiểm và quyết định dùng

1. Thử một ảnh từ prompt để xác nhận load/giải mã model, rồi một ảnh với reference và góc máy mới.
2. Đọc `.log`, `.metrics.json`, mở PNG kiểm hình và kích thước. Bộ nhớ là **tổng GPU**, lấy mẫu khoảng 2 giây, gồm ứng dụng khác; không gọi đây là VRAM riêng chính xác của model. Thời gian gồm nạp model, encode, denoise và decode; không gồm tải weights.
3. So mặt, tóc, trang phục, đạo cụ/tay cầm, hướng nhìn và bố cục với ảnh mẫu. Không thêm người, sự kiện hoặc biểu cảm trái câu chuyện. Lỗi thì sửa prompt/reference và sinh lại riêng cảnh đó.
4. Chỉ sau khi nhóm góc thử đạt mới cân nhắc tạo hàng loạt. Kế thừa [nhịp truyện tranh](nhip-truyen-tranh.md), thoại, ánh xạ và thứ tự tiết lộ; không thay master hiện tại hoặc render video vì một yêu cầu thử model.
5. Nếu thiếu VRAM, ghi mức trống và giảm độ phân giải/ngân sách; không tắt tiến trình GPU không thuộc lần thử. Không tự chuyển sang API cloud hoặc model phiên bản khác.

## Nguồn và giấy phép

- [Qwen Image 2.1 / Turbo chính thức](https://github.com/QwenLM/Qwen-Image-2.1): kiến trúc, checkpoint, lịch Turbo 8 bước.
- [stable-diffusion.cpp: Qwen 2.1](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/qwen_image_2.1.md): bộ model, VAE riêng, sigma và vision projector cho GGUF.
- [Unsloth Turbo GGUF](https://huggingface.co/unsloth/Qwen-Image-2.1-Turbo-GGUF): weights Turbo lượng tử.
- [Qwen3-VL GGUF](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct-GGUF), [Comfy-Org weights](https://huggingface.co/Comfy-Org/Qwen-Image-2.1).
- [Qwen Research License](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE): model dành cho nghiên cứu/đánh giá phi thương mại; sử dụng thương mại cần giấy phép riêng của Qwen. Nhánh này không phân phối weights hoặc thay đổi giấy phép của model.

## Kết quả thử ngày 10/12/2026

Runtime CUDA commit `3d0df00`, driver NVIDIA 595.79, Xeon E5-2680 v4, RAM 64 GB, RTX 3060 12 GB. SHA-256 `sd-cli.exe`: `8901910a9d769f96cc41fccbc0fa588702f76bce850518d011c02c32793f141d`. Cả bốn model đã kiểm khớp SHA-256 manifest. Ba lượt riêng, 1024×576, seed 42, 8 bước, cấu hình phía trên:

| Lượt thử | Tổng thời gian | Đỉnh tổng GPU lấy mẫu | Kết quả |
| --- | ---: | ---: | --- |
| Tạo cảnh từ prompt | 31,94 giây | 10.766 MiB | PNG thành công, exit 0 |
| Góc qua vai từ một ảnh tham chiếu | 36,03 giây | 10.843 MiB | PNG thành công, exit 0 |
| Cùng góc tham chiếu, xuất JPG | 36,17 giây | 10.970 MiB | JPG RGB 1024×576 không alpha, exit 0 |

Đã mở xem cả ba ảnh. Ảnh prompt thể hiện đúng hai người, trạm xăng đêm tuyết, trang phục và chai nước. Ảnh reference tạo được góc qua vai khác bố cục gốc, giữ hướng nhìn trái–phải, tóc đen dài, áo camel, khăn ngà và không thêm người. Khuôn mặt đã được cách điệu manga; chưa chứng minh khóa danh tính chính xác qua cả tập. Đây là **hai ca tạo ảnh và một lần lặp kiểm định dạng JPG**, không phải tốc độ trung bình hay bảo đảm cho mọi prompt/độ phân giải.

Thư mục máy thử: `E:\LAM HOANG FILM\Qwen-Image-2.1-ThuNghiem`. `output/01-reunion-t2i.png`, `output/02-haruka-reference.png`, `output/03-haruka-reference-opaque.jpg` và `.log`/`.metrics.json` cùng tên lưu ảnh, lệnh thực tế, prompt, hash reference và mẫu GPU. Đã xác minh JPG là RGB không alpha. Cấu trúc skill đạt validator; script chặn kích thước không chia hết cho 32 và chặn ghi đè output đã có. Ảnh/phim không được đẩy vào repo. Chưa dựng lại tập hoặc thay master phim.
