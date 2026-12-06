import { api, esc, fmtVnd, store } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { DonutChart, BarChart } from "../shared/ui/Charts.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";
import { openModal, closeModal } from "../shared/ui/Modal.js";
import { showToast } from "../shared/ui/Toast.js";

let state = { rows: [], page: 1, search: "", status: "ALL" };

export async function renderFinance(root) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Khoản thu học phí</h1>
        <p class="page-desc">Theo dõi khoản phải thu, tỷ lệ thanh toán và cấu hình đơn giá tín chỉ (BR-01).</p>
      </div>
      <div class="page-actions">
        ${store.role === "FINANCE_STAFF" ? `<button class="btn btn-secondary btn-sm" id="fin-rates-btn">Cấu hình đơn giá</button>` : ""}
        <button class="btn btn-secondary btn-sm" id="fin-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="fin-stats">${LoadingSkeleton(2)}</div>
    <div class="charts-grid" id="fin-charts">${LoadingSkeleton(2)}</div>
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="fin-q" class="input" placeholder="Tìm mã sinh viên..." value="${esc(state.search)}" />
          <select id="fin-st" class="select">
            <option value="ALL">Tất cả trạng thái</option>
            <option value="UNPAID">UNPAID (Chưa đóng)</option>
            <option value="PAID">PAID (Đã đóng)</option>
            <option value="CANCELLED">CANCELLED (Đã hủy)</option>
            <option value="MANUAL">Cần xử lý thủ công</option>
          </select>
          <button class="btn btn-ghost btn-sm" id="fin-clear">Xóa lọc</button>
        </div>
        <span class="muted" id="fin-count"></span>
      </div>
      <div id="fin-table">${LoadingSkeleton(4)}</div>
    </div>`;

  document.getElementById("fin-q").oninput = (e) => { state.search = e.target.value; state.page = 1; drawTable(root); };
  document.getElementById("fin-st").onchange = (e) => { state.status = e.target.value; state.page = 1; drawTable(root); };
  document.getElementById("fin-clear").onclick = () => { state.search = ""; state.status = "ALL"; state.page = 1; renderFinance(root); };
  document.getElementById("fin-refresh").onclick = () => renderFinance(root);
  const rb = document.getElementById("fin-rates-btn");
  if (rb) rb.onclick = openRatesModal;

  try {
    const path = store.role === "STUDENT" ? `/api/finance/receivables?studentId=${encodeURIComponent(store.sub)}` : "/api/finance/receivables";
    const { data } = await api(path);
    state.rows = data;
    drawStatsAndCharts();
    drawTable(root);
  } catch (e) {
    document.getElementById("fin-table").innerHTML = ErrorState(`Không thể tải khoản thu (${e.message}).`);
  }
}

function drawStatsAndCharts() {
  const rows = state.rows;
  const totalAmt = rows.reduce((s, r) => s + Number(r.totalAmount || 0), 0);
  const paidRows = rows.filter((r) => r.status === "PAID");
  const unpaidRows = rows.filter((r) => r.status === "UNPAID");
  const paidAmt = paidRows.reduce((s, r) => s + Number(r.totalAmount || 0), 0);
  const manualCount = rows.filter((r) => r.needsManualReview).length;

  document.getElementById("fin-stats").innerHTML = [
    StatCard({ label: "Tổng khoản thu", value: rows.length, meta: `Tổng ${fmtVnd(totalAmt)}`, tone: "blue" }),
    StatCard({ label: "Đã thanh toán", value: paidRows.length, meta: fmtVnd(paidAmt), tone: "emerald" }),
    StatCard({ label: "Chưa thanh toán", value: unpaidRows.length, meta: "Trạng thái UNPAID", tone: "amber" }),
    StatCard({ label: "Xử lý thủ công", value: manualCount, meta: "Hủy sau khi đã đóng", tone: "sky" }),
  ].join("");

  document.getElementById("fin-charts").innerHTML = [
    DonutChart({
      title: "Tỷ lệ trạng thái khoản thu",
      subtitle: "Phân bổ theo số lượng khoản thu",
      unit: "khoản",
      items: [
        { label: "Đã thanh toán (PAID)", value: paidRows.length, color: "var(--color-success)" },
        { label: "Chưa thanh toán (UNPAID)", value: unpaidRows.length, color: "var(--color-warning)" },
        { label: "Đã hủy (CANCELLED)", value: rows.filter((r) => r.status === "CANCELLED").length, color: "var(--color-error)" },
      ],
    }),
    BarChart({
      title: "Top khoản thu giá trị lớn",
      subtitle: "Theo sinh viên & học kỳ",
      unit: "VND",
      items: [...rows].sort((a, b) => b.totalAmount - a.totalAmount).slice(0, 5).map((r) => ({
        label: `${r.studentId} (${r.semester})`,
        value: r.totalAmount,
        displayValue: new Intl.NumberFormat("vi-VN").format(r.totalAmount),
        color: r.status === "PAID" ? "var(--color-success)" : "var(--color-primary)",
      })),
    }),
  ].join("");
}

function drawTable(root) {
  const q = state.search.trim().toUpperCase();
  const rows = state.rows.filter((r) => {
    if (q && !r.studentId.toUpperCase().includes(q)) return false;
    if (state.status === "MANUAL") return r.needsManualReview;
    if (state.status !== "ALL" && r.status !== state.status) return false;
    return true;
  });
  document.getElementById("fin-count").textContent = `${rows.length} kết quả`;

  renderDataTable("fin-table", {
    columns: [
      { label: "Sinh viên", render: (r) => `<strong>${esc(r.studentId)}</strong>` },
      { label: "Học kỳ", render: (r) => esc(r.semester) },
      { label: "Số tiền", render: (r) => `<strong>${fmtVnd(r.totalAmount)}</strong>` },
      { label: "Trạng thái", render: (r) => `${StatusBadge(r.status)} ${r.needsManualReview ? StatusBadge("MANUAL_REVIEW") : ""}` },
      { label: "Hạn đóng", render: (r) => esc(r.dueDate.slice(0, 10)) },
      { label: "Thao tác", render: (r) => `
        <div class="toolbar-group">
          <button class="btn btn-secondary btn-xs" data-detail="${esc(r.receivableId)}">Chi tiết</button>
          ${store.role === "FINANCE_STAFF" && r.status === "UNPAID"
            ? `<button class="btn btn-success btn-xs" data-pay="${esc(r.studentId)}|${esc(r.semester)}">Thanh toán</button>` : ""}
        </div>` },
    ],
    rows, page: state.page, onPageChange: (p) => { state.page = p; drawTable(root); },
    emptyTitle: "Không có khoản thu nào",
  });

  document.querySelectorAll("[data-detail]").forEach((b) => {
    b.onclick = () => {
      const item = state.rows.find((x) => x.receivableId === b.dataset.detail);
      if (item) openDetailModal(item);
    };
  });
  document.querySelectorAll("[data-pay]").forEach((b) => {
    b.onclick = async () => {
      const [sid, sem] = b.dataset.pay.split("|");
      try {
        await api(`/api/finance/receivables/${encodeURIComponent(sid)}/${encodeURIComponent(sem)}/pay`, { method: "POST" });
        showToast(`Đã thanh toán khoản thu ${sid} (${sem})`, "success");
        renderFinance(root);
      } catch (e) { showToast(e.message, "error"); }
    };
  });
}

function openDetailModal(r) {
  const items = r.items.map((i) => `<tr><td>${esc(i.courseId)}</td><td>${i.credits}</td><td>${i.courseType}</td><td>${fmtVnd(i.unitPrice)}</td><td><strong>${fmtVnd(i.amount)}</strong></td></tr>`).join("");
  openModal(`Khoản thu · ${r.studentId} (${r.semester})`, `
    <p><strong>Mã khoản thu:</strong> <code>${esc(r.receivableId)}</code></p>
    <p><strong>Trạng thái:</strong> ${StatusBadge(r.status)} · <strong>Tổng tiền:</strong> ${fmtVnd(r.totalAmount)}</p>
    ${r.needsManualReview ? `<div class="error-state mb-16">Cần xử lý thủ công: ${esc(r.manualReviewReason || "")}</div>` : ""}
    <div class="table-wrap"><table><thead><tr><th>Mã HP</th><th>TC</th><th>Loại</th><th>Đơn giá</th><th>Thành tiền</th></tr></thead><tbody>${items}</tbody></table></div>
  `);
}

async function openRatesModal() {
  try {
    const { data: rates } = await api("/api/finance/rates");
    const rows = rates.map((r) => `<tr><td>${esc(r.semester)}</td><td>${r.courseType}</td><td>${fmtVnd(r.unitPrice)}</td><td>${StatusBadge(r.active ? "ACTIVE" : "OFF")}</td></tr>`).join("");
    openModal("Cấu hình đơn giá tín chỉ", `
      <div class="table-wrap" style="margin-bottom:14px"><table><thead><tr><th>Học kỳ</th><th>Loại</th><th>Đơn giá</th><th>Trạng thái</th></tr></thead><tbody>${rows}</tbody></table></div>
      <form id="fin-rate-form" class="form-grid">
        <label>Học kỳ <input name="semester" value="2026-1" class="input" required /></label>
        <label>Loại <select name="courseType" class="select"><option value="THEORY">THEORY</option><option value="PRACTICE">PRACTICE</option></select></label>
        <label class="full">Đơn giá (VND) <input name="unitPrice" type="number" min="1" value="500000" class="input" required /></label>
      </form>`,
      `<button class="btn btn-secondary btn-sm" id="r-close">Đóng</button>
       <button class="btn btn-primary btn-sm" id="r-save">Lưu đơn giá</button>`
    );
    document.getElementById("r-close").onclick = closeModal;
    document.getElementById("r-save").onclick = async () => {
      const f = new FormData(document.getElementById("fin-rate-form"));
      try {
        await api("/api/finance/rates", { method: "POST", body: JSON.stringify({
          semester: String(f.get("semester")).trim(), courseType: String(f.get("courseType")),
          unitPrice: Number(f.get("unitPrice")), active: true,
        }) });
        showToast("Đã cập nhật đơn giá.", "success");
        closeModal();
      } catch (e) { showToast(e.message, "error"); }
    };
  } catch (e) { showToast(e.message, "error"); }
}
