"""Tính học phí và cập nhật khoản thu (thuần, không I/O): BR-01, BR-03, BR-04, BR-06, BR-07, BR-11, BR-12."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

ICT = timezone(timedelta(hours=7))


class MissingRate(Exception):
    """BR-06: không có đơn giá hiệu lực cho một dòng cần tính."""

    def __init__(self, course_type: str) -> None:
        super().__init__(course_type)
        self.course_type = course_type


@dataclass
class Line:
    courseId: str
    credits: int
    courseType: str
    unitPrice: int
    amount: int


@dataclass
class State:
    """Trạng thái khoản thu (hiện có hoặc kết quả)."""
    status: str
    totalAmount: int
    dueDate: date
    lines: list[Line] = field(default_factory=list)
    needsManualReview: bool = False
    manualReviewReason: str | None = None


@dataclass
class Result:
    state: State
    changeType: str | None  # None khi không phát ReceivableCreated
    manual_review: bool = False

    @property
    def should_notify(self) -> bool:  # BR-05, BL-14
        return self.changeType is not None


def due_date(now: datetime, days: int) -> date:
    """BR-12, CFG-03: ngày tạo hoặc kích hoạt (giờ UTC+07:00) cộng số ngày."""
    return now.astimezone(ICT).date() + timedelta(days=days)


def apply_snapshot(existing: State | None, snapshot: list[dict], rates: dict[str, int], now: datetime,
                   due_days: int = 15) -> Result:
    """snapshot: [{courseId, credits, courseType}] là toàn bộ học phần đang đăng ký (BL-15)."""
    if existing is not None and existing.status == "PAID":  # BR-07
        kept = State("PAID", existing.totalAmount, existing.dueDate, list(existing.lines), True,
                     "Thay đổi đăng ký sau khi đã thanh toán")
        return Result(kept, None, manual_review=True)
    kept_lines = {line.courseId: line for line in (existing.lines if existing else [])}
    lines: list[Line] = []
    for item in sorted(snapshot, key=lambda x: x["courseId"]):
        old = kept_lines.get(item["courseId"])
        if old is not None:  # BR-11: dòng còn nguyên giữ unitPrice đã áp dụng
            unit = old.unitPrice
        else:
            if item["courseType"] not in rates:  # BR-06
                raise MissingRate(item["courseType"])
            unit = rates[item["courseType"]]
        lines.append(Line(item["courseId"], item["credits"], item["courseType"], unit, item["credits"] * unit))
    total = sum(line.amount for line in lines)  # BR-01
    if not lines:
        due = existing.dueDate if existing else due_date(now, due_days)
        return Result(State("CANCELLED", 0, due, [], False, None), "CANCELLED")
    if existing is None:
        return Result(State("UNPAID", total, due_date(now, due_days), lines), "CREATED")
    if existing.status == "CANCELLED":  # BR-03, BR-12: kích hoạt lại cùng bản ghi, đặt lại hạn
        return Result(State("UNPAID", total, due_date(now, due_days), lines), "REACTIVATED")
    return Result(State("UNPAID", total, existing.dueDate, lines), "UPDATED")
