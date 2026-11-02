<!-- gate bỏ qua TEMPLATE.* — copy thành knowledge-base/<name>.md. Viết DẦN ở BUILD/VERIFY, không điền 1 lần. -->
# KG — {{name}}

> Bộ nhớ va vấp per-target. **MAIN ĐỌC file này TRƯỚC khi code/rebuild target này** (áp lại invariants/gotchas).
> KHÔNG phase-lock · sống sót qua mất code · viết dần ở BUILD/VERIFY (MAIN + review agent append learnings).
> **KG là bản CHẮT, không phải nhật ký lỗi** — chi tiết từng bug nằm ở `archive/wave-N/` (STATE §Findings · test-cases), cần thì grep ở đó.
> 1 dòng = 1 MẪU lỗi (không phải 1 bug); mẫu đã có → cập nhật dòng cũ (`lặp wave N`), không thêm dòng.
> Bài học đúng cho MỌI dự án cùng stack (không riêng target này) → gắn `[chung]` ở đầu dòng: người giữ khung gom vào `review-<kind>` rồi xoá dòng — MAIN không tự sửa skill khung giữa dự án.

<!-- bất biến không được phạm — phạm là bug nghiêm trọng. -->
## §Invariants
- {{vd: mọi query scope theo (tenantId, outletId) — không query xuyên tenant}}

<!-- đã va — cách tránh. -->
## §Gotchas
- {{vd: docker-compose YAML anchor merge nông → khai env tường minh REDIS_HOST/PORT per-service}}

<!-- lỗi từng xảy ra. Lỗi LỌT lớp review (/next-wave Bước 1 · Rà lớp kiểm) ghi đủ 2 vế cuối: lớp nào đáng lẽ bắt · đã chặn ở đâu (máy > §Invariants > §Review-notes). -->
## §Failure-modes
- {{lỗi · nguyên nhân gốc · cách vá · lớp đáng bắt: reviewer|bug-hunter|test BUILD · đã chặn ở: make check <test/lint> | §Invariants | §Review-notes}}

<!-- quyết định kỹ thuật per-target (link docs/DECISIONS.md). -->
## §Key-decisions
- {{vd: soft-delete thay hard-delete (DEC-0012)}}

<!-- REVIEW.md của target: reviewer/bug-hunter nạp ở /verify. TRẦN 15 dòng (cả 2 nhóm) — vượt thì /next-wave gấp: gộp mẫu gần nhau ·
     xoá mẫu đã có máy chặn · xoá mẫu 2 wave liền không lặp. Chỉ ghi mẫu CHỈ người đọc code mới thấy (máy chặn được → đặt ở máy, không ghi đây). -->
## §Review-notes
### Soi kỹ — mẫu từng LỌT review (chỗ + cách soi)
- {{vd: endpoint xuất file bỏ lọc outlet · soi: grep 'export' trong controller, mỗi query phải có outletId · lọt wave 2}}
### Đừng báo — mẫu từng bị BÁC lặp lại (lý do)
- {{vd: map tay ở OrderPricingMapper — cố ý, tính chéo field MapStruct không biểu diễn nổi (DEC-0031)}}
