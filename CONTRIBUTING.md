# Quy tắc Push Git & Làm việc nhóm (THHT – Chủ đề 09)

## 1. Nguyên tắc bắt buộc trước khi push
1. **Không bao giờ commit file bí mật**: Tuyệt đối không push `.env`, API key, JWT secret, mật khẩu DB/RabbitMQ (`.env` đã nằm trong `.gitignore`).
2. **Luôn kéo code mới nhất trước khi làm và trước khi push**:
   ```bash
   git pull --rebase origin main
   ```
3. **Kiểm tra chạy được trước khi push**:
   - Kiểm tra cú pháp Python: `python -m py_compile services/...`
   - Kiểm tra Docker Compose: `docker compose config --quiet`
   - Nếu sửa giao diện hoặc service: chạy `docker compose up --build -d` và kiểm tra hoạt động thực tế.

## 2. Quy ước đặt tên nhánh (Branch)
Không code trực tiếp trên `main` khi làm tính năng lớn; tạo nhánh theo dạng:
- `feat/<ten-tinh-nang>` — Thêm tính năng mới (VD: `feat/portal-mailpit-ui`)
- `fix/<mo-ta-loi>` — Sửa lỗi (VD: `fix/validator-schema-path`)
- `docs/<noi-dung>` — Cập nhật tài liệu (VD: `docs/buoc-7-8`)

## 3. Quy ước Commit Message
Viết ngắn gọn, rõ ràng theo chuẩn Conventional Commits:
- `feat: ...` — Tính năng mới
- `fix: ...` — Sửa lỗi
- `refactor: ...` — Tối ưu/tổ chức lại code
- `docs: ...` — Tài liệu
- `chore: ...` — Cấu hình Docker, scripts, dependencies

Ví dụ:
```bash
git add -A
git commit -m "feat(portal): hoan thien giao dien 4 cong va tich hop Mailpit, RabbitMQ"
git push -u origin <ten-nhanh>
```

## 4. Quy trình gộp code (Merge / Pull Request)
1. Push nhánh cá nhân lên `origin`.
2. Tạo Pull Request vào `main`, mô tả rõ: **đã sửa file nào**, **đã test luồng nào**.
3. Sau khi có ít nhất 1 thành viên review và không xung đột (conflict), mới merge vào `main`.
