# dich-thuat

Skill Codex cho dịch thuật, chuyển thể phụ đề Trung → Nhật, thoại VOICEVOX Nhật, phụ đề Nhật–Việt và dựng timeline CapCut PC bằng capcut-mate local.

## Nhánh thử Qwen Image 2.1 / RTX 3060

Nhánh `experiment/qwen-image-2.1-rtx3060` kế thừa `codex-imagegen`, thêm [profile Qwen Image 2.1 Turbo Q4_K_M](references/qwen-image21-rtx3060.md), tải model theo revision/SHA-256 và công cụ chạy thử có log thời gian/VRAM. Model, runtime và ảnh thử nằm ngoài Git. Đây là thử nghiệm local trên RTX 3060 **12 GB**; không áp cấu hình này cho bản 6 GB khi chưa đo lại.

## Nhánh Z-Image: nhân vật trước, nhiều góc máy sau

Nhánh `feature/zimage-character-consistency` bổ sung [quy trình thiết kế nhân vật và nhiều góc máy](references/zimage-character-first.md). Codex thiết kế hồ sơ/prompt và kiểm hình; **Z-Image Turbo local sinh toàn bộ ảnh**, gồm bộ mẫu nhân vật. Kiểm một nhóm góc thử trước khi sinh hàng loạt, giữ hồ sơ chung qua các tập và phân biệt góc nhìn mới với crop.

Đây là cập nhật hướng dẫn quy trình, chưa phải bộ ảnh nhân vật mới hay kết quả kiểm độ nhất quán trên một phim mới. Runtime/model không được bổ sung khả năng khóa danh tính chỉ bằng việc cập nhật skill; phải kiểm đầu vào ảnh tham chiếu và hình thực tế trước khi báo đạt. Các chế độ img2img/AnimeGAN/Filter D chỉ dùng khi người dùng chọn tương ứng.

## Quy tắc đầu ra

### Nhịp truyện tranh và Codex ImageGen

[Quy trình nhịp truyện tranh](references/nhip-truyen-tranh.md) bổ sung ảnh theo lượt thoại, phản ứng và hành động, giữ nguyên nội dung và thứ tự tiết lộ. Giữ công cụ ảnh người dùng đã chọn, gồm Codex ImageGen; không tính crop thành góc nhìn mới. `pacing.mode=manga` rút khoảng ngoài cue với ngoại lệ có lý do và dùng chung ánh xạ thời gian cho hình, phụ đề, nhạc. Không bật `pacing` thì giữ nhịp cũ.

Bản thử Tập 01 ngày 04/12/2026 tăng từ 9 lên 21 ảnh, 32 lên 38 cú cắt, giảm từ 215,12 xuống 133,08 giây; giữ nguyên 48 cue, 47 đoạn giọng và thứ tự sự kiện. Đã chạy 22 ca kiểm pacing/phối nhạc/MusicVAE, QA MP4/phụ đề và đối chiếu tín hiệu thoại cũ–mới; chưa nghe rà toàn tập độc lập. Phim và ảnh thử được giữ trong dự án local, không nằm trong repo skill.

- Mặc định tạo timeline chỉnh sửa được trên CapCut PC; chỉ render khi người dùng yêu cầu rõ ràng.
- Các tập của một phim nối theo thứ tự trong một timeline tổng. Giữ hình, thoại, nhạc và phụ đề trên các clip/track riêng.
- Bỏ thẻ cuối tập “Còn tiếp / つづく / 未完待续”, bảo toàn câu thoại cuối và ripple đồng bộ mọi track. Giữ kết phim.
- Giữ master cũ và các chỉnh sửa native; kiểm nguồn, media, timecode và giao diện trước khi bàn giao.

Hướng dẫn chính: [SKILL.md](SKILL.md). Quy trình PC: [timeline](references/capcut-pc-timeline.md), [master](references/capcut-pc-master.md), [MusicVAE](references/musicvae-capcut.md).

## Cài skill

Trên máy chưa có thư mục skill:

```powershell
git clone --branch experiment/qwen-image-2.1-rtx3060 https://github.com/Hoangmanhchinhmmo/dich-thuat-skill.git "$env:USERPROFILE\.codex\skills\dich-thuat"
```

Repo riêng tư cần quyền truy cập tài khoản GitHub. Nếu thư mục đã tồn tại, sao lưu/đối chiếu trước; không chép đè cấu hình hoặc thay đổi local.

Để dùng các script phim, sao chép `windows-runtime.example.json` thành `windows-runtime.json` rồi thay bằng đường dẫn thật. Tệp ví dụ không tự cài runtime và không tự mở rộng biến môi trường. `windows-runtime.json` được Git bỏ qua để giữ cấu hình riêng từng máy.

Các thành phần tùy chế độ gồm Python và thư viện cần cho script, FFmpeg/FFprobe, VOICEVOX, Node.js/Magenta MusicVAE, checkpoint và bộ mẫu nhạc, Z-Image runtime/model, capcut-mate local và compatibility deployer cho CapCut PC. Runtime/model và `pc-deployer.exe` không nằm trong repo này; cần cài hoặc build riêng theo môi trường. Một số deployer có giới hạn tiền tố tên project, cần kiểm tra bản đang dùng.

## Nội dung repo

- `agents/`: thông tin hiển thị skill.
- `references/`: hướng dẫn dịch, phụ đề, nhạc, xử lý hình và CapCut.
- `scripts/`: công cụ kiểm SRT, tạo âm thanh, phối nhạc, chuẩn bị media, dựng/ghép timeline và cắt thẻ kết.
- `assets/`: font, nền phụ đề và mẫu piano nhỏ đang dùng bởi chế độ nhạc cũ.
- `windows-runtime.example.json`: cấu hình mẫu không chứa đường dẫn tài khoản của máy phát triển.

Đây là bản lưu thư mục skill, không phải toàn bộ môi trường sản xuất phim. Model, media nguồn, checkpoint, project CapCut, bản backup và các script thử nghiệm AnimeGAN/Filter D riêng ở thư mục dự án không được đóng gói. Các đường dẫn dự án trong tài liệu là ghi chép môi trường tham khảo, cần điều chỉnh khi chuyển máy. Chưa xác minh cài mới toàn bộ trên máy sạch.

## Kiểm tra trước khi dùng

Ví dụ kiểm phụ đề (chỉ đọc):

```powershell
python scripts/validate_srt.py phim.vi.srt --source phim.srt
```

Với dựng/ghép CapCut, chạy `--check-only` của builder tương ứng trước khi deploy, rồi mở project để kiểm hình, phụ đề và phát thử. Kiểm số học không thay cho nghe/xem duyệt. Script render cũ vẫn có trong repo để tương thích, nhưng không được gọi trong chế độ chỉ timeline.

## Tài nguyên bên thứ ba

Font Noto Serif CJK đi kèm [SIL Open Font License](assets/fonts/OFL.txt). Các runtime/model và thư viện bên ngoài giữ giấy phép riêng; xem nguồn trong `references/`. Không áp một giấy phép chung lên các thành phần bên thứ ba. Hai WAV piano được giữ như tài nguyên local hiện có; chưa có hồ sơ nguồn/giấy phép riêng trong thư mục skill, không coi chúng là mẫu CC0 chỉ vì bộ mẫu MusicVAE khác dùng CC0.

## Đồng bộ thay đổi

Repo được quản lý ngay trong thư mục skill. Sau khi sửa, kiểm `git diff` và danh sách tệp trước khi commit/push. Không thêm `windows-runtime.json`, thông tin đăng nhập, phim nguồn, runtime hay model vào Git.
