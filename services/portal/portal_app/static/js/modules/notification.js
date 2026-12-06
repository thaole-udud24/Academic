import { api, esc, fmtDate, store } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { DonutChart } from "../shared/ui/Charts.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";
import { openModal } from "../shared/ui/Modal.js";

let state = { rows: [], page: 1, search: "", status: "ALL" };

export async function renderNotification(root) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Thông báo sinh viên</h1>
        <p class="page-desc">Theo dõi kết quả gửi thông báo học phí qua Email Sandbox (Mailpit).</p>
      </div>
      <div class="page-actions">
        <a href="http://localhost:8025" target="_blank" rel="noreferrer" class="btn btn-secondary btn-sm">Mở Mailpit (:8025)</a>
        <button class="btn btn-secondary btn-sm" id="notif-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="notif-stats">${LoadingSkeleton(2)}</div>
    <div class="charts-grid" id="notif-charts">${LoadingSkeleton(2)}</div>
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="notif-q" class="input" placeholder="Tìm mã sinh viên..." value="${esc(state.search)}" />
          <select id="notif-st" class="select">
            <option value="ALL">Tất cả trạng thái</option>
            <option value="SENT">SENT (Đã gửi)</option>
            <option value="FAILED">FAILED (Thất bại)</option>
          </select>
          <button class="btn btn-ghost btn-sm" id="notif-clear">Xóa lọc</button>
        </div>
        <span class="muted" id="notif-count"></span>
      </div>
      <div id="notif-table">${LoadingSkeleton(4)}</div>
    </div>`;

  document.getElementById("notif-q").oninput = (e) => { state.search = e.target.value; state.page = 1; drawTable(); };
  document.getElementById("notif-st").onchange = (e) => { state.status = e.target.value; state.page = 1; drawTable(); };
  document.getElementById("notif-clear").onclick = () => { state.search = ""; state.status = "ALL"; state.page = 1; renderNotification(root); };
  document.getElementById("notif-refresh").onclick = () => renderNotification(root);

  try {
    const path = store.role === "STUDENT" ? `/api/notification/notifications?studentId=${encodeURIComponent(store.sub)}` : "/api/notification/notifications";
    const { data } = await api(path);
    state.rows = data;
    drawStatsAndCharts();
    drawTable();
  } catch (e) {
    document.getElementById("notif-table").innerHTML = ErrorState(`Không thể tải thông báo (${e.message}).`);
  }
}

function drawStatsAndCharts() {
  const rows = state.rows;
  const sent = rows.filter((n) => n.status === "SENT").length;
  const failed = rows.filter((n) => n.status === "FAILED").length;
  const rate = rows.length ? Math.round((sent / rows.length) * 100) + "%" : "—";

  document.getElementById("notif-stats").innerHTML = [
    StatCard({ label: "Tổng thông báo", value: rows.length, meta: "Email Sandbox", tone: "blue" }),
    StatCard({ label: "Đã gửi thành công", value: sent, meta: "Trạng thái SENT", tone: "emerald" }),
    StatCard({ label: "Gửi thất bại", value: failed, meta: "Trạng thái FAILED", tone: "amber" }),
    StatCard({ label: "Tỷ lệ thành công", value: rate, meta: "Trên tổng lượt gửi", tone: "sky" }),
  ].join("");

  document.getElementById("notif-charts").innerHTML = [
    DonutChart({
      title: "Tỷ lệ trạng thái gửi thông báo",
      subtitle: "SENT vs FAILED",
      unit: "lượt",
      items: [
        { label: "Thành công (SENT)", value: sent, color: "var(--color-success)" },
        { label: "Thất bại (FAILED)", value: failed, color: "var(--color-error)" },
      ],
    }),
    DonutChart({
      title: "Phân bố theo kênh gửi",
      subtitle: "Notification Channel",
      unit: "lượt",
      items: [
        { label: "EMAIL_SANDBOX", value: rows.filter((n) => n.channel === "EMAIL_SANDBOX").length, color: "var(--color-primary)" },
      ],
    }),
  ].join("");
}

function drawTable() {
  const q = state.search.trim().toUpperCase();
  const rows = state.rows.filter((n) => (!q || (n.studentId || "").toUpperCase().includes(q)) && (state.status === "ALL" || n.status === state.status));
  document.getElementById("notif-count").textContent = `${rows.length} kết quả`;

  renderDataTable("notif-table", {
    columns: [
      { label: "Sinh viên", render: (n) => `<strong>${esc(n.studentId)}</strong>` },
      { label: "Học kỳ", render: (n) => esc(n.semester) },
      { label: "Kênh", render: (n) => esc(n.channel) },
      { label: "Trạng thái", render: (n) => StatusBadge(n.status) },
      { label: "Thời gian", render: (n) => fmtDate(n.createdAt) },
      { label: "Thao tác", render: (n) => `<button class="btn btn-secondary btn-xs" data-nid="${esc(n.notificationId)}">Chi tiết</button>` },
    ],
    rows, page: state.page, onPageChange: (p) => { state.page = p; drawTable(); },
    emptyTitle: "Chưa có thông báo nào",
  });

  document.querySelectorAll("[data-nid]").forEach((b) => {
    b.onclick = () => {
      const n = state.rows.find((x) => x.notificationId === b.dataset.nid);
      if (n) openModal("Chi tiết thông báo", `
        <p><strong>Notification ID:</strong> <code>${esc(n.notificationId)}</code></p>
        <p><strong>Transaction ID:</strong> <code>${esc(n.transactionId)}</code></p>
        <p><strong>Sinh viên:</strong> ${esc(n.studentId)} · <strong>Học kỳ:</strong> ${esc(n.semester)}</p>
        <p><strong>Trạng thái:</strong> ${StatusBadge(n.status)} · <strong>Số lần thử:</strong> ${n.attemptCount}</p>
        ${n.failureReason ? `<div class="error-state">Lỗi: ${esc(n.failureReason)}</div>` : ""}`);
    };
  });
}
