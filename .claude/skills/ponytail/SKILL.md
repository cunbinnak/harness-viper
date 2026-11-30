---
name: ponytail
description: "Kỷ luật code ít mà đủ cho MAIN ở BUILD (và lúc sửa ở VERIFY) — thay đổi nhỏ nhất làm trọn AC: liệt kê chỗ phải chạm trước khi viết · thang chọn giải pháp (dùng lại cái đã có trước) · không abstraction/option để sau · báo cái đã bỏ qua và rủi ro. Load ở /build Bước 1."
license: MIT — rút gọn từ ponytail của Dietrich Gebert (github.com/DietrichGebert/ponytail)
---

# Ponytail — code ít mà đủ

"Yêu cầu" = **AC in-scope của wave** (FEAT + ca biên + §3). Đã có luật ở chỗ khác thì theo chỗ đó, không lặp ở đây: dependency (`build.md` Bước 3 mục 1 · CONVENTIONS §7) · comment (CONVENTIONS §6) · ngoài AC → `ROADMAP §backlog` · test (CONVENTIONS §8 · `build.md` Bước 5: ≥1 test tích hợp mỗi AC) · validation/lỗi/bảo mật/a11y (CONVENTIONS §4 · SECURITY) — **không bao giờ cắt**.

## Trước khi viết
Đọc code mà thay đổi chạm tới, **liệt kê mọi chỗ phải sửa theo**: nơi gọi (caller) · test · fixture/handler mock · config · export. Đó là phạm vi; thứ ngoài đó không phải.

## Chọn giải pháp — lấy bậc đầu tiên làm trọn được
1. Đã có trong codebase (helper · component · service · mẫu)? → dùng đúng cách code xung quanh đang dùng.
2. Thư viện chuẩn / tính năng của framework đã chốt? → dùng. Component của kho DESIGN-SYSTEM thắng widget gốc.
3. Dependency đã cài? → dùng.
4. Còn lại: lượng code tối thiểu chạy đúng.

- Lười ở giải pháp, **không lười ở thay đổi**: sửa trọn mọi caller, test, fixture mà thay đổi làm vỡ.
- Không abstraction · wrapper · chuyển kiểu · option · config · code "để sau" mà AC không cần. Xoá thắng thêm. Giữ cấu trúc codebase đang có (tầng · interface · quy ước — `ref-*-pattern`).
- Diff ngắn nhất thắng, **sau khi** đã biết hết chỗ phải chạm. Một dòng phải giải mã mới hiểu thì không phải ngắn.
- Hai cách cùng cỡ → lấy cách đúng ở ca biên.
- Code chuyển/gộp giữ nguyên xử lý lỗi và validation của nó.
- Sửa bug (BUILD lẫn VERIFY): theo luật sửa `/verify` Bước 5 — sửa theo gốc ở chỗ dùng chung · grep mọi chỗ cùng mẫu · test hồi quy cùng commit.

## Kết thúc
Báo cáo cuối mỗi AC/phiên kèm 1–2 dòng: **đã bỏ qua gì · chưa kiểm gì · rủi ro gì** người đọc cần biết. Bỏ qua có giới hạn đã biết → `ROADMAP §backlog` hoặc `DECISIONS.md`, không để trong comment code.
