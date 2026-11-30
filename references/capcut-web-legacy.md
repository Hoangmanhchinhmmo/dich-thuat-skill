# Quy trình CapCut web trước đây

Tài liệu lịch sử, chỉ dùng khi người dùng yêu cầu CapCut web rõ ràng. Mặc định dùng [CapCut PC](capcut-pc-timeline.md). Không tự upload hoặc export.

## Nhập timeline web (chỉ khi được yêu cầu)

`scripts/build_capcut_draft.py prepare config.json output_dir` chuẩn bị bundle, danh sách upload và metadata. Config gồm manifest mới ở gốc tập, timeline, dialogue đã cân với nhạc, arrangement.json, scrim PNG, builder_skill path và font vimo URI từ CapCut. Chỉ chạy sau QA tranh Z-Image mới. Ảnh phải16:9; shots dùng ảnh riêng và crop có thể sửa, giữ source→render warp. Không tải bản cũ/imagegen cũ thay cho tranh mới.

Uploader plugin nhận metadata completebatch, truyền credentials trực tiếp trong runtime vào stdin, không log/ghi plaintext. Backend hiện giới hạn **1–16 file mỗi credential request**, dù schema chỉ nói non-empty; chia batch tối đa16, giữ thứ tự và mapping chung. Lưu mapping sạch client_id→vid/tos và hash; không upload lại asset đã thành công hoặc kết quả chưa rõ. Chỉ coi audio/video sẵn sàng khi finalize thành công.

`scripts/build_capcut_draft.py build bundle.json upload-map.json` nhận mapping `[{client_id,success,uri}]`. Chỉ tạo DRAFT root thủ công; mọi hình, crop, thoại, nhạc và TEXT đi qua atomic public helpers của plugin. JA ở trên VI, hai lớp TEXT có thể chỉnh; giữ nhãn và hư cấu. Font tìm kiếm có thể thiếu Mincho/Japanese: kiểm thực tế preview, không tuyên bố giữ Mincho khi chỉ có fallback. Không thay phụ đề sạch bằng ASR cloud.

Kiểm builtin browser khả dụng trước session. Chuẩn bị mọi asset rồi `start_stdraft_session`, `check_stdraft_state`, lấy snapshot khi stale, build trên baseline đúng, `push_stdraft_snapshot`. Giữ session_id, base/server_package_id, JSON trước/sau, mapping và QA riêng. Sau push mở/reuse đúng embed_editor_url trả về, markDeliverable; kiểm hình, chữ Việt có dấu, kana/kanji, hai dòng phụ đề, crop, thời lượng và âm thanh. Không sửa timeline bằng browser khi atomic plugin hỗ trợ.

## Xuất web và series (chỉ khi được yêu cầu)

Tìm capability export thật của plugin/editor. Lưu draft KHÔNG có nghĩa đã xuất MP4. Hiện editor web có Export → Download → tên,1080p,25fps,High quality,MP4 → Export; dùng UI đã quan sát, không đoán selector. Nếu không có export API, thực hiện export UI hợp lệ khi có thể; nếu có bước chỉ user làm được, giao đúng draft đã lưu và nói rõ thao tác còn lại. Không hứa file MP4 khi chưa có và chưa ffprobe/QA đầu ra. Link editor dùng đúng URL/text tool trả về.

Font ZY Resolve mặc định có thể tạo hình chữ Việt hoa/thường không đều. Tập01 đã kiểm preview và đổi các TEXT Việt/nhãn Việt sang Inter-SemiBold (`vimo://7314592494006571522`, phải lấy từ kết quả search hiện có); Nhật vẫn dùng fallback có đủ glyph, không tuyên bố Mincho. Khi đổi font trên snapshot server, dùng update_material để đồng bộ các PATCH con, không sửa TEXT attributes trực tiếp. Config hỗ trợ font và font_vi riêng. Kiểm câu có dấu, chữ số, kana/kanji sau đồng bộ.

Với series: manifest mỗi tập, master mapping có phạm vi xác minh, sổ nguồn/ASR chưa kiểm riêng, cue sheet từng tập, asset registry và export status. Tập thử/QA đầu tiên không phải hoàn thành toàn bộ phim. Bản đầy đủ phải giữ đủ tập được yêu cầu; kiểm đoạn trùng có bằng chứng trước khi cắt, không lấy tên folder làm thời lượng thật. Không tự chạy ASR trùng job đang có.
