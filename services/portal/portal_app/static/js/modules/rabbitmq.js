import { api, esc } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { BarChart, DonutChart } from "../shared/ui/Charts.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";
import { openModal } from "../shared/ui/Modal.js";

let state = { tab: "queues", queues: [], exchanges: [], connections: [], search: "", page: 1 };

export async function renderRabbitmq(root) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Hàng đợi sự kiện (RabbitMQ)</h1>
        <p class="page-desc">Giám sát Queue, Exchange, Connections và thông lượng message của hệ thống.</p>
      </div>
      <div class="page-actions">
        <a href="http://localhost:15672" target="_blank" rel="noreferrer" class="btn btn-secondary btn-sm">Mở RabbitMQ gốc (:15672)</a>
        <button class="btn btn-secondary btn-sm" id="rmq-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="rmq-stats">${LoadingSkeleton(2)}</div>
    <div class="charts-grid" id="rmq-charts">${LoadingSkeleton(2)}</div>

    <div class="sub-tabs">
      <button class="sub-tab ${state.tab === "queues" ? "active" : ""}" data-rtab="queues">Queues</button>
      <button class="sub-tab ${state.tab === "exchanges" ? "active" : ""}" data-rtab="exchanges">Exchanges</button>
      <button class="sub-tab ${state.tab === "connections" ? "active" : ""}" data-rtab="connections">Connections</button>
    </div>

    <div class="card">
      <div class="toolbar">
        <input id="rmq-q" class="input" placeholder="Tìm theo tên..." value="${esc(state.search)}" />
        <span class="muted" id="rmq-count"></span>
      </div>
      <div id="rmq-table">${LoadingSkeleton(4)}</div>
    </div>`;

  document.getElementById("rmq-refresh").onclick = () => renderRabbitmq(root);
  document.getElementById("rmq-q").oninput = (e) => { state.search = e.target.value; state.page = 1; drawTab(); };
  document.querySelectorAll("[data-rtab]").forEach((b) => {
    b.onclick = () => { state.tab = b.dataset.rtab; state.page = 1; renderRabbitmq(root); };
  });

  try {
    const [{ data: ov }, { data: qs }, { data: exs }, { data: conns }] = await Promise.all([
      api("/api/infra/rabbitmq/overview"),
      api("/api/infra/rabbitmq/queues"),
      api("/api/infra/rabbitmq/exchanges"),
      api("/api/infra/rabbitmq/connections"),
    ]);
    state.queues = qs || [];
    state.exchanges = exs || [];
    state.connections = conns || [];

    const obj = ov.object_totals || {};
    const msg = ov.queue_totals || {};
    document.getElementById("rmq-stats").innerHTML = [
      StatCard({ label: "Tổng Queues", value: obj.queues ?? state.queues.length, meta: `${obj.consumers ?? 0} consumers`, tone: "blue" }),
      StatCard({ label: "Messages Ready", value: msg.messages_ready ?? 0, meta: `${msg.messages_unacknowledged ?? 0} unacked`, tone: "emerald" }),
      StatCard({ label: "Exchanges", value: obj.exchanges ?? state.exchanges.length, meta: "Routing topology", tone: "sky" }),
      StatCard({ label: "Connections", value: obj.connections ?? state.connections.length, meta: `${obj.channels ?? 0} channels`, tone: "amber" }),
    ].join("");

    const topQueues = [...state.queues].sort((a, b) => (b.messages || 0) - (a.messages || 0)).slice(0, 5);
    const exTypes = {};
    state.exchanges.forEach((e) => { exTypes[e.type] = (exTypes[e.type] || 0) + 1; });

    document.getElementById("rmq-charts").innerHTML = [
      BarChart({
        title: "Số lượng Message theo Queue",
        subtitle: "Top 5 queues",
        unit: "msg",
        items: topQueues.map((q) => ({ label: q.name, value: q.messages || 0, color: q.name.includes("dlq") ? "var(--color-error)" : "var(--color-primary)" })),
      }),
      DonutChart({
        title: "Phân bố loại Exchange",
        subtitle: "RabbitMQ Topology",
        unit: "exchanges",
        items: Object.entries(exTypes).map(([k, v], i) => ({
          label: k, value: v,
          color: ["var(--color-primary)", "var(--color-success)", "var(--color-warning)", "var(--color-info)"][i % 4],
        })),
      }),
    ].join("");

    drawTab();
  } catch (e) {
    document.getElementById("rmq-stats").innerHTML = "";
    document.getElementById("rmq-charts").innerHTML = "";
    document.getElementById("rmq-table").innerHTML = ErrorState(`Không kết nối được RabbitMQ Management API (${e.message}).`);
  }
}

function drawTab() {
  const q = state.search.trim().toLowerCase();
  if (state.tab === "queues") {
    const rows = state.queues.filter((x) => !q || x.name.toLowerCase().includes(q));
    document.getElementById("rmq-count").textContent = `${rows.length} queues`;
    renderDataTable("rmq-table", {
      columns: [
        { label: "Queue Name", render: (r) => `<code>${esc(r.name)}</code>` },
        { label: "Ready", render: (r) => r.messages_ready ?? 0 },
        { label: "Unacked", render: (r) => r.messages_unacknowledged ?? 0 },
        { label: "Total", render: (r) => `<strong>${r.messages ?? 0}</strong>` },
        { label: "Consumers", render: (r) => r.consumers ?? 0 },
        { label: "State", render: (r) => StatusBadge((r.state || "running").toUpperCase() === "RUNNING" ? "ACTIVE" : r.state) },
      ],
      rows, page: state.page, onPageChange: (p) => { state.page = p; drawTab(); },
      onRowClick: (r) => openModal(`Queue · ${r.name}`, `
        <p><strong>VHost:</strong> ${esc(r.vhost)} · <strong>State:</strong> ${esc(r.state)}</p>
        <p><strong>Ready:</strong> ${r.messages_ready ?? 0} · <strong>Unacked:</strong> ${r.messages_unacknowledged ?? 0} · <strong>Consumers:</strong> ${r.consumers ?? 0}</p>`),
    });
  } else if (state.tab === "exchanges") {
    const rows = state.exchanges.filter((x) => x.name && (!q || x.name.toLowerCase().includes(q)));
    document.getElementById("rmq-count").textContent = `${rows.length} exchanges`;
    renderDataTable("rmq-table", {
      columns: [
        { label: "Exchange Name", render: (r) => `<code>${esc(r.name)}</code>` },
        { label: "Type", render: (r) => StatusBadge(r.type) },
        { label: "Durable", render: (r) => r.durable ? "Yes" : "No" },
        { label: "Auto Delete", render: (r) => r.auto_delete ? "Yes" : "No" },
      ],
      rows, page: state.page, onPageChange: (p) => { state.page = p; drawTab(); },
    });
  } else {
    const rows = state.connections.filter((x) => !q || (x.name || "").toLowerCase().includes(q));
    document.getElementById("rmq-count").textContent = `${rows.length} connections`;
    renderDataTable("rmq-table", {
      columns: [
        { label: "Connection", render: (r) => `<code>${esc(r.name)}</code>` },
        { label: "User", render: (r) => esc(r.user) },
        { label: "Channels", render: (r) => r.channels ?? 0 },
        { label: "State", render: (r) => StatusBadge((r.state || "running").toUpperCase() === "RUNNING" ? "ACTIVE" : r.state) },
      ],
      rows, page: state.page, onPageChange: (p) => { state.page = p; drawTab(); },
    });
  }
}
