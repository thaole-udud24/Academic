import { api, esc, fmtDate, store } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { WorkflowDiagram } from "../shared/ui/WorkflowDiagram.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { EmptyState, LoadingSkeleton } from "../shared/ui/EmptyState.js";

export async function renderDashboard(root, { onNavigate, onInspectTx }) {
  const nowStr = new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Tổng quan hệ thống</h1>
        <p class="page-desc">Giám sát liên thông dữ liệu Academic → Finance → Notification · Cập nhật lúc ${nowStr}</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary btn-sm" id="dash-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="dash-stats">${LoadingSkeleton(2)}</div>
    <div id="dash-workflow">${WorkflowDiagram()}</div>
    <div class="card">
      <div class="card-header">
        <h2>Giao dịch tích hợp gần đây</h2>
        <button class="btn btn-ghost btn-sm" id="dash-open-monitor">Mở Integration Monitor →</button>
      </div>
      <div id="dash-tx-list">${LoadingSkeleton(3)}</div>
    </div>`;

  document.getElementById("dash-refresh").onclick = () => renderDashboard(root, { onNavigate, onInspectTx });
  document.getElementById("dash-open-monitor").onclick = () => onNavigate("integration");

  let coursesCount = "—", recCount = "—", recMeta = "Finance System", notifCount = "—", notifMeta = "Notification", alertCount = "—";
  let txs = null;

  await Promise.all([
    api("/api/academic/courses").then(({ data }) => { coursesCount = data.length; }).catch(() => {}),
    api(store.role === "STUDENT" ? `/api/finance/receivables?studentId=${encodeURIComponent(store.sub)}` : "/api/finance/receivables")
      .then(({ data }) => {
        recCount = data.length;
        recMeta = `${data.filter((r) => r.status === "UNPAID").length} chưa thanh toán`;
      }).catch(() => { recMeta = "Cần quyền Finance/Student"; }),
    api(store.role === "STUDENT" ? `/api/notification/notifications?studentId=${encodeURIComponent(store.sub)}` : "/api/notification/notifications")
      .then(({ data }) => {
        notifCount = data.filter((n) => n.status === "SENT").length;
        notifMeta = `Tổng ${data.length} lượt gửi`;
      }).catch(() => { notifMeta = "Cần quyền Admin/Student"; }),
    Promise.all([api("/api/integration/alerts"), api("/api/integration/transactions?limit=8")])
      .then(([a, t]) => {
        alertCount = (a.data.alerts || []).length;
        txs = t.data;
      }).catch(() => {}),
  ]);

  document.getElementById("dash-stats").innerHTML = [
    StatCard({ label: "Học phần đang mở", value: coursesCount, meta: "Academic System", tone: "blue",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/></svg>` }),
    StatCard({ label: "Khoản thu học kỳ", value: recCount, meta: recMeta, tone: "emerald",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>` }),
    StatCard({ label: "Thông báo đã gửi", value: notifCount, meta: notifMeta, tone: "sky",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/></svg>` }),
    StatCard({ label: "Cảnh báo tích hợp", value: alertCount, meta: "Integration Layer", tone: "amber",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>` }),
  ].join("");

  const txBox = document.getElementById("dash-tx-list");
  if (txs === null) {
    txBox.innerHTML = EmptyState({
      title: "Yêu cầu quyền Quản trị Tích hợp",
      description: "Chuyển vai trò sang INTEGRATION_ADMIN ở thanh trên để xem nhật ký giao dịch toàn hệ thống.",
    });
    return;
  }

  renderDataTable(txBox, {
    columns: [
      { label: "Transaction ID", render: (r) => `<code>${esc(r.transactionId)}</code>` },
      { label: "Sự kiện", render: (r) => esc(r.type) },
      { label: "Trạng thái", render: (r) => StatusBadge(r.status) },
      { label: "Bước cuối", render: (r) => `${esc(r.lastStep)} (${esc(r.lastResult)})` },
      { label: "Thời gian", render: (r) => fmtDate(r.updatedAt) },
    ],
    rows: txs,
    onRowClick: (r) => onInspectTx(r.transactionId),
    emptyTitle: "Chưa có giao dịch nào",
    emptyDesc: "Thực hiện đăng ký học phần ở mục Academic để tạo giao dịch tích hợp đầu tiên.",
  });
}
