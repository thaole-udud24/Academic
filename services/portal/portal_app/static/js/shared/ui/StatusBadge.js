import { esc } from "../../services/api.js";

const STATUS_LABELS = {
  UNPAID: "Chưa thanh toán",
  PAID: "Đã thanh toán",
  CANCELLED: "Đã hủy",
  MANUAL_REVIEW: "Cần xử lý thủ công",
  CONFIRMED: "Đã đăng ký",
  REGISTERED: "Đã đăng ký",
  THEORY: "Lý thuyết",
  PRACTICE: "Thực hành",
  OPEN: "Còn chỗ",
  FULL: "Hết chỗ",
  SENT: "Đã gửi",
  FAILED: "Gửi thất bại",
  NOTIFICATION_FAILED: "Gửi TB thất bại",
  NOTIFIED: "Hoàn tất",
  APPLIED: "Đã tạo khoản thu",
  ACCEPTED: "Đã tiếp nhận",
  IN_DLQ: "Lỗi (DLQ)",
  ACTIVE: "Đang hoạt động",
  OFF: "Ngưng hoạt động",
  OK: "Thành công",
  ERROR: "Lỗi",
  SKIPPED: "Bỏ qua",
  REJECTED: "Từ chối",
  ONLINE: "Trực tuyến",
  OFFLINE: "Ngoại tuyến",
};

export function badgeClass(status) {
  if (["NOTIFIED", "SENT", "PAID", "REGISTERED", "CONFIRMED", "ACTIVE", "OK", "ONLINE", "OPEN"].includes(status)) return "badge-success";
  if (["UNPAID", "APPLIED", "ACCEPTED", "MANUAL_REVIEW", "SKIPPED"].includes(status)) return "badge-warning";
  if (["IN_DLQ", "FAILED", "NOTIFICATION_FAILED", "CANCELLED", "ERROR", "REJECTED", "OFFLINE", "FULL", "OFF"].includes(status)) return "badge-error";
  return "badge-info";
}

export function StatusBadge(status) {
  const label = STATUS_LABELS[status] || status;
  return `<span class="badge ${badgeClass(status)}">${esc(label)}</span>`;
}
