import { api, esc, fmtDate } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { EmptyState, ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";

let state = { messages: [], unread: 0, total: 0, selectedId: null, detail: null, viewMode: "html", filter: "ALL", query: "" };

export async function renderMailpit(root) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Hộp thư thử nghiệm (Mailpit)</h1>
        <p class="page-desc">Kiểm tra email thông báo học phí được gửi từ Notification Service.</p>
      </div>
      <div class="page-actions">
        <a href="http://localhost:8025" target="_blank" rel="noreferrer" class="btn btn-secondary btn-sm">Mở Mailpit gốc (:8025)</a>
        <button class="btn btn-secondary btn-sm" id="mp-refresh">Làm mới</button>
      </div>
    </div>
    <div class="stat-grid" id="mp-stats">${LoadingSkeleton(2)}</div>
    <div class="mail-shell card" style="padding:0;overflow:hidden">
      <div class="mail-list-pane">
        <div class="mail-list-head">
          <input id="mp-search" class="input" style="width:100%" placeholder="Tìm người nhận, tiêu đề..." value="${esc(state.query)}" />
          <div class="sub-tabs" style="margin:8px 0 0;border:none">
            <button class="sub-tab ${state.filter === "ALL" ? "active" : ""}" data-f="ALL">Tất cả</button>
            <button class="sub-tab ${state.filter === "UNREAD" ? "active" : ""}" data-f="UNREAD">Chưa đọc</button>
            <button class="sub-tab ${state.filter === "READ" ? "active" : ""}" data-f="READ">Đã đọc</button>
          </div>
        </div>
        <div id="mp-list" class="mail-list-body">${LoadingSkeleton(4)}</div>
      </div>
      <div class="mail-detail-pane" id="mp-detail">
        ${EmptyState({ title: "Chọn một email", description: "Chọn email ở danh sách bên trái để xem nội dung HTML/Text." })}
      </div>
    </div>`;

  document.getElementById("mp-refresh").onclick = () => renderMailpit(root);
  document.getElementById("mp-search").onkeydown = (e) => {
    if (e.key === "Enter") { state.query = e.target.value.trim(); renderMailpit(root); }
  };
  document.querySelectorAll("[data-f]").forEach((b) => {
    b.onclick = () => { state.filter = b.dataset.f; drawList(); };
  });

  try {
    const q = state.query ? `&query=${encodeURIComponent(state.query)}` : "";
    const { data } = await api(`/api/infra/mailpit/messages?limit=50${q}`);
    state.messages = data.messages || [];
    state.total = data.total ?? state.messages.length;
    state.unread = data.unread ?? state.messages.filter((m) => !m.Read).length;

    document.getElementById("mp-stats").innerHTML = [
      StatCard({ label: "Tổng email", value: state.total, meta: "Mailpit Sandbox", tone: "blue" }),
      StatCard({ label: "Chưa đọc", value: state.unread, meta: "Unread", tone: "amber" }),
      StatCard({ label: "Đã đọc", value: Math.max(0, state.total - state.unread), meta: "Read", tone: "emerald" }),
      StatCard({ label: "Trạng thái kết nối", value: "Online", meta: "http://mailpit:8025", tone: "sky" }),
    ].join("");

    drawList();
    if (state.selectedId) loadDetail(state.selectedId);
  } catch (e) {
    document.getElementById("mp-stats").innerHTML = "";
    document.getElementById("mp-list").innerHTML = ErrorState(`Không kết nối được Mailpit (${e.message}).`);
  }
}

function drawList() {
  const rows = state.messages.filter((m) => {
    if (state.filter === "UNREAD") return !m.Read;
    if (state.filter === "READ") return m.Read;
    return true;
  });
  const el = document.getElementById("mp-list");
  if (!rows.length) {
    el.innerHTML = EmptyState({ title: "Hộp thư trống", description: "Chưa có email nào khớp bộ lọc." });
    return;
  }
  el.innerHTML = rows.map((m) => {
    const to = (m.To || []).map((x) => x.Address).join(", ");
    const active = m.ID === state.selectedId ? "active" : "";
    return `
      <div class="mail-item ${active} ${m.Read ? "" : "unread"}" data-mid="${esc(m.ID)}">
        <div class="mail-item-top">
          <strong>${esc(to || m.From?.Address || "—")}</strong>
          <span class="muted">${fmtDate(m.Created).slice(11, 16)}</span>
        </div>
        <div class="mail-item-subj">${esc(m.Subject || "(Không có tiêu đề)")}</div>
        <div class="mail-item-snip muted">${esc(m.Snippet || "")}</div>
      </div>`;
  }).join("");

  el.querySelectorAll("[data-mid]").forEach((item) => {
    item.onclick = () => loadDetail(item.dataset.mid);
  });
}

async function loadDetail(id) {
  state.selectedId = id;
  drawList();
  const pane = document.getElementById("mp-detail");
  pane.innerHTML = `<div style="padding:20px">${LoadingSkeleton(4)}</div>`;
  try {
    const { data: d } = await api(`/api/infra/mailpit/message/${encodeURIComponent(id)}`);
    state.detail = d;
    drawDetail();
  } catch (e) {
    pane.innerHTML = `<div style="padding:20px">${ErrorState(e.message)}</div>`;
  }
}

function drawDetail() {
  const d = state.detail;
  const pane = document.getElementById("mp-detail");
  const to = (d.To || []).map((x) => x.Address).join(", ");
  pane.innerHTML = `
    <div class="mail-detail-head">
      <div>
        <h3 style="margin:0 0 6px">${esc(d.Subject || "(Không có tiêu đề)")}</h3>
        <div class="muted"><strong>Từ:</strong> ${esc(d.From?.Address || "—")} · <strong>Đến:</strong> ${esc(to)}</div>
        <div class="muted"><strong>Thời gian:</strong> ${fmtDate(d.Date)} · <strong>Size:</strong> ${d.Size || 0} bytes</div>
      </div>
      <div class="toolbar-group">
        <button class="btn btn-xs ${state.viewMode === "html" ? "btn-primary" : "btn-secondary"}" id="mp-v-html">HTML</button>
        <button class="btn btn-xs ${state.viewMode === "text" ? "btn-primary" : "btn-secondary"}" id="mp-v-text">Text</button>
      </div>
    </div>
    <div class="mail-detail-body">
      ${state.viewMode === "html" && d.HTML
        ? `<iframe sandbox="" class="mail-iframe" srcdoc="${esc(d.HTML)}"></iframe>`
        : `<pre class="mail-text">${esc(d.Text || "(Không có nội dung)")}</pre>`}
    </div>`;

  document.getElementById("mp-v-html").onclick = () => { state.viewMode = "html"; drawDetail(); };
  document.getElementById("mp-v-text").onclick = () => { state.viewMode = "text"; drawDetail(); };
}
