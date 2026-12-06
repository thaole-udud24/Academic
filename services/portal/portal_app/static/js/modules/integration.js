import { api, esc, fmtDate, store } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { DonutChart } from "../shared/ui/Charts.js";
import { WorkflowDiagram } from "../shared/ui/WorkflowDiagram.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { EmptyState, ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";
import { openModal } from "../shared/ui/Modal.js";
import { showToast } from "../shared/ui/Toast.js";

let state = { txs: [], dlqs: [], page: 1, selectedTx: null, statusFilter: "ALL", search: "" };

export async function renderIntegration(root, initialTxId = null) {
  if (initialTxId) state.selectedTx = initialTxId;

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Giám sát tích hợp</h1>
        <p class="page-desc">System Observability: truy vết TransactionLog đầu cuối (FR-05), cảnh báo và Dead Letter Queue.</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary btn-sm" id="int-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="int-stats">${LoadingSkeleton(2)}</div>
    <div id="int-workflow">${WorkflowDiagram()}</div>
    <div id="int-alerts" class="hidden"></div>
    <div class="charts-grid" id="int-charts">${LoadingSkeleton(2)}</div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3>Danh sách giao dịch</h3>
          <div class="toolbar-group">
            <input id="int-tx-q" class="input" style="height:30px;width:170px" placeholder="Tìm transactionId..." value="${esc(state.search)}" />
            <select id="int-st" class="select" style="height:30px">
              <option value="ALL">Tất cả</option>
              <option value="NOTIFIED">NOTIFIED</option>
              <option value="IN_DLQ">IN_DLQ</option>
            </select>
            <button class="btn btn-primary btn-sm" id="int-tx-go">Tra cứu</button>
          </div>
        </div>
        <div id="int-tx-table">${LoadingSkeleton(4)}</div>
      </div>
      <div class="stack">
        <div class="card">
          <div class="card-header"><h3>Timeline xử lý giao dịch</h3><span id="int-detail-badge"></span></div>
          <div id="int-detail-box">${EmptyState({ title: "Chưa chọn giao dịch", description: "Chọn một giao dịch bên trái hoặc nhập transactionId để xem timeline." })}</div>
        </div>
        <div class="card">
          <div class="card-header"><h3>Dead Letter Queues (DLQ)</h3></div>
          <div id="int-dlq-table">${LoadingSkeleton(2)}</div>
        </div>
      </div>
    </div>`;

  document.getElementById("int-refresh").onclick = () => renderIntegration(root);
  document.getElementById("int-tx-q").oninput = (e) => { state.search = e.target.value; state.page = 1; drawTxTable(); };
  document.getElementById("int-st").onchange = (e) => { state.statusFilter = e.target.value; state.page = 1; drawTxTable(); };
  document.getElementById("int-tx-go").onclick = () => {
    const id = document.getElementById("int-tx-q").value.trim();
    if (id) loadTxDetail(id);
  };

  if (store.role !== "INTEGRATION_ADMIN") {
    document.getElementById("int-stats").innerHTML = "";
    document.getElementById("int-charts").innerHTML = "";
    document.getElementById("int-tx-table").innerHTML = EmptyState({
      title: "Yêu cầu quyền Quản trị Tích hợp",
      description: "Hãy chọn Cổng Quản trị Tích hợp ở thanh trên.",
    });
    document.getElementById("int-dlq-table").innerHTML = "";
    return;
  }

  try {
    const [{ data: alertsData }, { data: txs }, { data: dlqs }] = await Promise.all([
      api("/api/integration/alerts"),
      api("/api/integration/transactions?limit=100"),
      api("/api/integration/dlq"),
    ]);
    state.txs = txs;
    state.dlqs = dlqs;
    const dlqTotal = dlqs.reduce((s, d) => s + Number(d.messages || 0), 0);
    const notified = txs.filter((t) => t.status === "NOTIFIED").length;
    const inDlq = txs.filter((t) => t.status === "IN_DLQ").length;

    document.getElementById("int-stats").innerHTML = [
      StatCard({ label: "Tổng giao dịch", value: txs.length, meta: "TransactionLog", tone: "blue" }),
      StatCard({ label: "Hoàn tất (NOTIFIED)", value: notified, meta: "Đã gửi thông báo", tone: "emerald" }),
      StatCard({ label: "Lỗi / DLQ", value: inDlq, meta: "Cần kiểm tra", tone: "amber" }),
      StatCard({ label: "Message trong DLQ", value: dlqTotal, meta: `${dlqs.length} hàng đợi DLQ`, tone: "sky" }),
    ].join("");

    document.getElementById("int-charts").innerHTML = [
      DonutChart({
        title: "Tỷ lệ trạng thái giao dịch",
        subtitle: "Tổng hợp TransactionLog",
        unit: "giao dịch",
        items: [
          { label: "NOTIFIED", value: notified, color: "var(--color-success)" },
          { label: "IN_DLQ", value: inDlq, color: "var(--color-error)" },
          { label: "Khác", value: Math.max(0, txs.length - notified - inDlq), color: "var(--color-info)" },
        ],
      }),
      DonutChart({
        title: "Phân bố loại sự kiện",
        subtitle: "RegistrationConfirmed vs Cancelled",
        unit: "sự kiện",
        items: [
          { label: "RegistrationConfirmed", value: txs.filter((t) => t.type === "RegistrationConfirmed").length, color: "var(--color-primary)" },
          { label: "RegistrationCancelled", value: txs.filter((t) => t.type === "RegistrationCancelled").length, color: "var(--color-warning)" },
        ],
      }),
    ].join("");

    const alerts = alertsData.alerts || [];
    const ab = document.getElementById("int-alerts");
    if (alerts.length) {
      ab.className = "card mb-16";
      ab.style.borderColor = "var(--color-error)";
      ab.innerHTML = `<strong>Cảnh báo hệ thống:</strong> ${alerts.map((a) => `${StatusBadge(a.code)} (${a.count})`).join(" ")}`;
    }
    drawTxTable();
    renderDataTable("int-dlq-table", {
      columns: [
        { label: "Queue", render: (d) => `<code>${esc(d.queue)}</code>` },
        { label: "Số lượng", render: (d) => `<strong>${d.messages}</strong>` },
        { label: "Thao tác", render: (d) => `
          <div class="toolbar-group">
            <button class="btn btn-secondary btn-xs" data-peek="${esc(d.queue)}">Xem</button>
            <button class="btn btn-primary btn-xs" data-replay="${esc(d.queue)}" ${d.messages === 0 ? "disabled" : ""}>Replay</button>
          </div>` },
      ],
      rows: dlqs,
    });
    document.querySelectorAll("[data-peek]").forEach((b) => { b.onclick = () => peekDlq(b.dataset.peek); });
    document.querySelectorAll("[data-replay]").forEach((b) => { b.onclick = () => replayDlq(b.dataset.replay, root); });
    if (state.selectedTx) loadTxDetail(state.selectedTx);
  } catch (e) {
    document.getElementById("int-tx-table").innerHTML = ErrorState(e.message);
  }
}

function drawTxTable() {
  const q = state.search.trim().toLowerCase();
  const rows = state.txs.filter((t) =>
    (!q || t.transactionId.toLowerCase().includes(q)) &&
    (state.statusFilter === "ALL" || t.status === state.statusFilter)
  );
  renderDataTable("int-tx-table", {
    columns: [
      { label: "Transaction ID", render: (t) => `<code>${esc(t.transactionId)}</code>` },
      { label: "Sự kiện", render: (t) => esc(t.type) },
      { label: "Trạng thái", render: (t) => StatusBadge(t.status) },
      { label: "Bước cuối", render: (t) => esc(t.lastStep) },
      { label: "Cập nhật", render: (t) => fmtDate(t.updatedAt) },
    ],
    rows, page: state.page, onPageChange: (p) => { state.page = p; drawTxTable(); },
    onRowClick: (t) => loadTxDetail(t.transactionId),
  });
}

async function loadTxDetail(txId) {
  state.selectedTx = txId;
  document.getElementById("int-tx-q").value = txId;
  try {
    const { data } = await api(`/api/integration/transactions/${encodeURIComponent(txId)}`);
    document.getElementById("int-detail-badge").innerHTML = StatusBadge(data.status);
    document.getElementById("int-detail-box").innerHTML = `
      <div style="margin-bottom:12px"><strong>Transaction ID:</strong> <code>${esc(data.transactionId)}</code></div>
      <div class="timeline">
        ${data.steps.map((s) => `
          <div class="timeline-item ${s.result === "ERROR" ? "err" : "ok"}">
            <div style="display:flex;justify-content:space-between;align-items:center;font-weight:600;font-size:13px">
              <span>${esc(s.step)} · ${esc(s.sourceSystem)}</span>
              <span>${StatusBadge(s.result)} ${s.errorCode ? StatusBadge(s.errorCode) : ""}</span>
            </div>
            <div class="muted" style="margin-top:4px">${fmtDate(s.loggedAt)} · eventId: <code>${esc(s.eventId)}</code> · attempt: ${s.attemptCount}</div>
          </div>`).join("")}
      </div>`;
  } catch (e) { showToast("Không tìm thấy giao dịch: " + e.message, "error"); }
}

async function peekDlq(queue) {
  try {
    const { data } = await api(`/api/integration/dlq/${encodeURIComponent(queue)}?limit=10`);
    openModal(`Nội dung DLQ · ${queue}`, `<pre style="overflow:auto;max-height:360px;font-size:12px">${esc(JSON.stringify(data, null, 2))}</pre>`);
  } catch (e) { showToast(e.message, "error"); }
}

async function replayDlq(queue, root) {
  try {
    const { data } = await api("/api/integration/dlq/replay", { method: "POST", body: JSON.stringify({ queue, count: 10 }) });
    showToast(`Đã replay ${data.replayed} message từ ${queue}`, "success");
    renderIntegration(root);
  } catch (e) { showToast(e.message, "error"); }
}
