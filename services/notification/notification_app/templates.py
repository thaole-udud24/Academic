"""Mẫu thông báo mặc định (nạp khi khởi động) và dựng nội dung."""
TEMPLATES = {
    "RECEIVABLE_CREATED": ("Thông báo học phí học kỳ {semester}",
                           "Bạn đã đăng ký học phần học kỳ {semester}. Số tiền phải đóng: {amount} VND. "
                           "Hạn nộp: {dueDate}. Cập nhật lúc: {updatedAt}."),
    "RECEIVABLE_UPDATED": ("Điều chỉnh học phí học kỳ {semester}",
                           "Học phí học kỳ {semester} đã được điều chỉnh. Số tiền phải đóng: {amount} VND. "
                           "Hạn nộp: {dueDate}. Cập nhật lúc: {updatedAt}."),
    "RECEIVABLE_REACTIVATED": ("Học phí học kỳ {semester} được kích hoạt lại",
                               "Bạn đã đăng ký lại học phần học kỳ {semester}. Số tiền phải đóng: {amount} VND. "
                               "Hạn nộp: {dueDate}. Cập nhật lúc: {updatedAt}."),
    "RECEIVABLE_CANCELLED": ("Hủy khoản thu học kỳ {semester}",
                             "Khoản thu học kỳ {semester} đã được hủy, số tiền phải đóng: {amount} VND. "
                             "Cập nhật lúc: {updatedAt}."),
}


def render(subject: str, body: str, *, semester: str, amount: int, due_date: str, updated_at: str) -> tuple[str, str]:
    values = {"semester": semester, "amount": f"{amount:,}".replace(",", "."), "dueDate": due_date,
              "updatedAt": updated_at}
    return subject.format(**values), body.format(**values)
