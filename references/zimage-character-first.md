# Z-Image Turbo: nhân vật trước, nhiều góc máy sau

Áp dụng khi dựng tranh mới bằng Z-Image Turbo local. Codex thiết kế hồ sơ, storyboard, prompt và kiểm hình; Z-Image sinh **tất cả** ảnh mẫu và ảnh cảnh. Không chuyển sang ảnh cloud. Chế độ chuyển khung hình nguồn/AnimeGAN/Filter D là lựa chọn riêng khi người dùng yêu cầu. Đầu ra vẫn là một timeline tổng CapCut PC chỉnh sửa được, không tự render.

## 1. Khóa thiết kế nhân vật trước khi chạy ảnh cảnh

Đối chiếu nguồn và bảng chuyển thể hiện có. Gán ID ổn định cho nhân vật; tên/giọng giữ theo mapping đã khóa. Codex thiết kế:

- Đặc điểm nhận diện: dáng mặt, mắt, mũi, tóc, vóc dáng, dấu hiệu riêng có căn cứ. Tách chi tiết hư cấu của thiết kế khỏi sự kiện nguồn.
- Biến thể tuổi/thời kỳ: hiện tại và hồi tưởng chỉ khi nguồn xác lập. Không dùng khuôn mặt tuổi 30 cho cảnh học sinh.
- Trang phục theo cảnh/ngày: mã bộ đồ, màu, phụ kiện, đạo cụ và tay sử dụng. Đổi trang phục không tạo nhân vật mới.
- Phong cách chung: nét vẽ, màu, mức đổ bóng, chất liệu, tỷ lệ nhân vật. Phong cảnh trống có prefix riêng, không chứa mô tả mặt/người.

Lưu `characters/bible-v1.json` và mô tả ngắn dễ đọc. Không tự đặt thêm quan hệ hay biến lời đồn thành sự thật chỉ để hoàn thiện hồ sơ.

Z-Image sinh một nhóm ứng viên chân dung; Codex xem ảnh thật và chọn một khuôn mặt gốc cho mỗi vai chính. Từ mẫu này, chuẩn bị các view cần dùng: chính diện, ba phần tư trái/phải, nghiêng và toàn thân; thêm biểu cảm/tư thế theo cảnh. Kiểm chúng như **cùng một người**, không chọn các khuôn mặt độc lập rồi gọi chung một bộ mẫu. Nhân vật phụ chỉ cần các view thực sự xuất hiện. Ghi trạng thái `candidate`, `reviewed` hoặc `rejected` và lý do.

Hồ sơ và ảnh đã chọn được lưu theo phiên bản, kèm SHA-256. Khi phải sửa nhận diện, tạo phiên bản mới và ghi các shot bị ảnh hưởng; không âm thầm thay file mẫu mà giữ nguyên phiên bản.

## 2. Kiểm khả năng tham chiếu của runtime

Đọc cấu hình/API/implementation đang cài trước khi quyết định cách sinh. Ghi model và hash, runtime, tham số, seed, đầu vào ảnh thực tế. Không tải lại model có sẵn hoặc khởi chạy nhiều worker cạnh tranh VRAM.

Phân biệt rõ:

- **Chỉ văn bản:** prompt mô tả nhận diện; không có điều kiện ảnh. Seed cố định giúp tái lập một lần chạy, không bảo đảm cùng khuôn mặt khi đổi góc/prompt.
- **img2img thực:** ảnh được truyền vào trường đầu vào được runtime hỗ trợ. Ghi hash ảnh và strength/denoise thực chạy. Mức 0,70 từng thử không phải khóa khuôn mặt; tăng mức biến đổi có thể đổi danh tính, giảm mức biến đổi có thể giữ nguyên tư thế.
- **Điều kiện danh tính/tham chiếu khác:** chỉ dùng khi implementation và model đang cài hỗ trợ thật, đã kiểm bằng nhóm ảnh thử. Không giả định có IP-Adapter, nhiều ảnh tham chiếu hoặc LoRA theo tên model.

Đường dẫn ảnh viết trong prompt không phải truyền ảnh cho model. Helper img2img hiện có là đường chạy chuyển ảnh, không tự chứng minh hỗ trợ bộ tham chiếu danh tính. Nếu runtime chỉ nhận một ảnh, chọn view phù hợp đã kiểm và ghi phương pháp; không báo đã dùng toàn bộ bộ mẫu.

Không tuyên bố đồng nhất chỉ vì request thành công. Nếu thử đổi góc làm sai mặt, dừng mở rộng lô, chỉnh thiết kế/đầu vào/phương pháp local có sẵn và thử lại. Tối đa hai lượt sửa cho cùng lỗi trước khi đổi phương án và báo giới hạn; không tạo hàng trăm ảnh lỗi. Không âm thầm chuyển cloud hoặc gọi mặt khác nhau là đã khóa nhân vật.

## 3. Storyboard có nhiều góc nhìn thật

### Khi sinh từng góc không giữ được nhận diện

Thử một bảng turnaround chung gồm chính diện, ba phần tư và nghiêng trong cùng ảnh. Codex kiểm từng panel; ghi **hướng nhìn thực tế**, vì model có thể vẽ nghiêng trái dù prompt yêu cầu phải. Nếu chọn bảng này thay chân dung đầu tiên, khóa thành phiên bản nhận diện mới, không trộn hai mẫu khác mặt. Tách panel để tham chiếu không được tính là thêm ảnh model sinh. Bảng chung vẫn cần QA, không phải cơ chế bảo đảm danh tính.

Với cảnh cận tĩnh, có thể thử: Z-Image sinh phông hoàn chỉnh không người → ghép **nguyên panel nhân vật** đã chọn vào bố cục bằng xử lý local → Z-Image img2img mức biến đổi thấp để hòa nét. Lưu hash cả phông/panel và phép crop, mask, scale, paste. Đây là điều kiện pixel từ ảnh ghép, không phải adapter khóa khuôn mặt, góc 3D mới hay cách giải quyết mọi hành động. Không thay đầu/mặt thủ công khi góc và mốc khuôn mặt lệch nhau.

Trong pilot local, bảng 1536×768 và hòa nét cảnh 1024×576 ở mức 0,40 cho kết quả cận tĩnh tốt hơn ảnh tham chiếu đặt trên nền trống. Đây chỉ là cấu hình thử: canvas trống có thể còn mảng trắng; mép bust có thể lơ lửng nếu không ra ngoài khung; đạo cụ/tay có thể sai. Kiểm đủ các lỗi này và sự thay đổi mặt/phông trước khi chọn. Chưa suy từ hai cảnh cận đạt sang toàn thân, đổi đồ, tương tác hai người hay cả series. Không đưa script hoặc manifest thử đã loại vào queue mặc định.

### Lập cú máy theo diễn biến

Chia cảnh theo thay đổi địa điểm, thời điểm, hành động và thông tin. Với mỗi cảnh, lập vị trí nhân vật, hướng nhìn và trục máy trước khi viết shot. Chọn các góc có tác dụng kể chuyện:

- Toàn cảnh xác lập không gian và vị trí.
- Trung cảnh người nói; góc đảo cho người nghe có phản ứng.
- Cận mặt ở thay đổi cảm xúc; đặc tả vật chứng, tay hoặc đạo cụ quyết định.
- Góc qua vai hoặc cảnh hai người khi tương tác cần thấy đồng thời.
- Toàn/trung hành động để thấy tư thế và kết quả, không dùng portrait thay cho đi, đứng, nằm hoặc cúi người.

Giữ trục 180 độ, eyeline, phía trái/phải, tay thuận, trang phục, ánh sáng và trạng thái đạo cụ liên tục. Không lật ngang để sửa bố cục nếu làm đảo chi tiết có ý nghĩa. Không tạo hành động/sự kiện chưa xuất hiện trong nguồn để tăng số tranh.

Nhịp thử có thể bắt đầu khoảng 3–6 giây/shot, rồi điều chỉnh theo lời và hành động: cảnh nhanh ngắn hơn, im lặng có chủ đích dài hơn. Đây là điểm xuất phát, không phải quota. Đánh giá lại trên thời lượng **sau giãn thoại**; không ép cắt mỗi vài giây nếu phá nhịp. Khi đổi vị trí máy/phối cảnh, sinh ảnh riêng. Crop, pan, zoom và biểu cảm thay đổi cùng góc phải được thống kê đúng loại, không đều tính là góc máy mới.

Prompt được ghép từ hồ sơ nhận diện + bộ đồ + bối cảnh + góc/cỡ cảnh + tư thế/hành động + phong cách. Mô tả số người cụ thể. Cận một người dùng `solo portrait, unobstructed foreground` và hướng nhìn, tránh nhắc người ngoài khung. Với hành động, dùng mô tả toàn thân/tư thế phù hợp thay portrait.

## 4. Dữ liệu và chạy lô tiết kiệm token

Các tệp dưới đây là hồ sơ thiết kế/provenance bên cạnh schema dựng hiện có; chúng **không tự tạo thành API hay script sinh ảnh mới**:

| Tệp | Nội dung tối thiểu |
| --- | --- |
| `characters/bible-v1.json` | style, character ID, mapping tên, age variant, đặc điểm cố định, wardrobe ID, reference path/hash/view/review |
| `storyboard.json` | shot ID, cảnh, mốc nguồn, nhân vật/variant/wardrobe, góc/cỡ cảnh, hướng nhìn, hành động, purpose |
| `prompts.json` | prompt đã ghép, seed, model, phương pháp, ảnh đầu vào thực tế và hash, tham số thực chạy |
| `art/provenance.json` | shot/output path/hash, phiên bản hồ sơ, fingerprint đầu vào, kết quả QA và lý do loại |

Giữ `episode.json` đúng các trường builder hỗ trợ (`shots.at/image/crop/purpose`, và trường tùy chọn đã được implementation xác minh). Dữ liệu bổ sung không thay đổi ý nghĩa `at`: đó là giây nguồn; builder dùng cùng ánh xạ TTS cho mọi track.

Codex thiết kế một lần theo cảnh và dùng ID tham chiếu, không chép toàn hồ sơ vào hội thoại cho từng ảnh. Script local ghép prompt, chạy queue, lưu log và tạo contact sheet; dùng runtime đang có. Kiểm helper hiện hữu trước khi bổ sung công cụ còn thiếu, không nói đã tự động hóa khi mới có tài liệu.

Cache theo toàn bộ đầu vào ảnh hưởng kết quả: model/hash, runtime/cấu hình, prompt, seed, tham số, reference hash và kích thước. Không bỏ qua job chỉ vì tên file đã tồn tại. Tái dùng ảnh đã kiểm khi đúng cảnh/tuổi/trang phục/trạng thái; không tái sinh thoại, MusicVAE hay phụ đề nếu nội dung/thời gian không đổi. Một worker GPU xử lý lô, giữ model trong bộ nhớ nếu runtime cho phép. Codex xem contact sheet trước, mở ảnh đầy đủ ở lỗi/điểm chuyển quan trọng; không gọi một lượt hội thoại cho mỗi ảnh.

## 5. Nhóm thử và QA trước khi mở rộng

Sau bộ mẫu, tạo 6–8 shot thử đại diện: cùng vai ở chính diện/ba phần tư/nghiêng, biểu cảm khác, toàn thân hành động và cảnh hai người nếu có trong phim. Dùng nguồn thật của phần được giao. Codex đối chiếu hình với mẫu và các shot liền nhau; đây là kiểm tra nội bộ, không tự thêm bước xin phép nếu người dùng đã cho dựng.

Kiểm khuôn mặt/tóc/vóc dáng, tuổi, trang phục, số người, tay/đạo cụ, hướng nhìn, tỷ lệ, màu và chỗ đặt phụ đề. Ảnh độc lập đẹp nhưng khác nhân vật vẫn không đạt. Đọc ảnh thực; tên file, prompt, hash và điểm tự động không chứng minh đồng nhất thị giác. Lưu contact sheet và kết quả từng shot, đánh dấu điểm chưa xác minh. Chỉ mở rộng sau khi nhóm thử đạt; nếu còn sai, bàn giao rõ giới hạn thay vì gắn nhãn đã đồng bộ.

Ghi riêng thời gian nạp model, inference, xử lý phụ, tổng wall time và số ảnh đạt/loại. Báo số ảnh mới, góc nhìn mới, ảnh tái dùng, clip crop; không lấy số clip làm số ảnh mới. Tốc độ hữu ích là số ảnh **đạt QA** trên tổng thời gian tạo và sửa, không chỉ tốc độ request thành công.

## 6. Lắp CapCut PC và bàn giao

Dùng [timeline PC](capcut-pc-timeline.md) và [master series](capcut-pc-master.md). Giữ hình, thoại VOICEVOX, cue MusicVAE, phụ đề JA/VI và keyframe riêng. Kiểm phụ đề/crop và phát thử trong CapCut; không render để thay bước QA. Bỏ thẻ Còn tiếp đúng quy tắc cuối tập, ripple đồng bộ và bảo toàn lời cuối.

Tập mới nối vào một master theo thứ tự. Bản dựng lại/thử nghiệm dùng phiên bản riêng, bảo toàn master native và chỉnh sửa cũ; không thay toàn bộ phim khi chỉ được giao một tập. Bàn giao project, media, phiên bản hồ sơ nhân vật, báo cáo QA và giới hạn thực tế. Yêu cầu sửa skill/tách nhánh Git chỉ cập nhật skill, không tự chạy lại các tập đã hoàn thành hoặc đang dừng.
