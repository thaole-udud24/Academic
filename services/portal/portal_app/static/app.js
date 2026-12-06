const state = {
  token: "",
  role: "STUDENT",
  sub: "SV001",
  page: "dashboard",
  courses: [],
  regs: [],
  receivables: [],
  notifications: [],
  transactions: [],
  pages: { courses: 1, staffCourses: 1, finance: 1, notification: 1, integration: 1 },
  lastTxId: null,
  pollTimer: null,
};

const PAGE_TITLES = {
  dashboard: "Dashboard",
  academic: "Academic · Quản lý đăng ký học phần",
  finance: "Finance · Quản lý khoản thu",
  notification: "Notification · Quản lý thông báo",
  integration: "Integration Monitor · Giám sát tích hợp",
};

const ROLE_DEFAULT_SUB = {
  STUDENT: "SV001",
  ACADEMIC_STAFF: "STAFF_ACAD_01",
  FINANCE_STAFF: "STAFF_FIN_01",
  INTEGRATION_ADMIN: "ADMIN_01",
};

// ---------------- UTILITIES & COMPONENTS ----------------
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function fmtVnd(n) {
  return new Intl.NumberFormat("vi-VN").format(Number(n || 0)) + " VND";
}

function fmtDate(iso) {
  if (!iso) return "—";
  return iso.replace("T", " ").slice(0, 19);
}

function badgeClass(status) {
  if (["NOTIFIED", "SENT", "PAID", "REGISTERED", "ACTIVE", "OK"].includes(status)) return "badge-success";
  if (["UNPAID", "APPLIED", "ACCEPTED", "MANUAL_REVIEW", "SKIPPED"].includes(status)) return "badge-warning";
  if (["IN_DLQ", "FAILED", "NOTIFICATION_FAILED", "CANCELLED", "ERROR", "REJECTED"].includes(status)) return "badge-error";
  return "badge-info";
}

function statusBadge(status) {
  return `<span class="badge ${badgeClass(status)}">${esc(status)}</span>`;
}

function showToast(msg, type = "info") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

function openModal(title, bodyHtml, footerHtml = "") {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = bodyHtml;
  document.getElementById("modal-footer").innerHTML = footerHtml || `<button class="btn btn-secondary btn-sm" onclick="closeModal()">Đóng</button>`;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

function closeModalOnBackdrop(e) {
  if (e.target.id === "modal-backdrop") closeModal();
}

function renderSkeleton(containerId) {
  document.getElementById(containerId).innerHTML = `<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>`;
}

function renderTable(containerId, { columns, rows, page = 1, pageSize = 10, onPageChange, onRowClick, emptyText = "Không có dữ liệu." }) {
  const el = document.getElementById(containerId);
  if (!rows.length) {
    el.innerHTML = `<div class="empty-state">${esc(emptyText)}</div>`;
    return;
  }
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const start = (safePage - 1) * pageSize;
  const slice = rows.slice(start, start + pageSize);

  const thead = `<thead><tr>${columns.map((c) => `<th>${esc(c.label)}</th>`).join("")}</tr></thead>`;
  const tbody = `<tbody>${slice.map((row, idx) => {
    const cls = onRowClick ? 'class="clickable"' : "";
    const click = onRowClick ? `data-row-idx="${start + idx}"` : "";
    return `<tr ${cls} ${click}>${columns.map((c) => `<td>${c.render(row)}</td>`).join("")}</tr>`;
  }).join("")}</tbody>`;

  const pagination = totalPages > 1 || rows.length > pageSize ? `
    <div class="pagination">
      <span>Hiển thị ${start + 1}–${Math.min(start + pageSize, rows.length)} / ${rows.length} bản ghi</span>
      <div class="pagination-controls">
        <button class="btn btn-secondary btn-xs" ${safePage <= 1 ? "disabled" : ""} data-pg="${safePage - 1}">Trước</button>
        <span>Trang ${safePage}/${totalPages}</span>
        <button class="btn btn-secondary btn-xs" ${safePage >= totalPages ? "disabled" : ""} data-pg="${safePage + 1}">Sau</button>
      </div>
    </div>` : `<div class="pagination"><span>Tổng cộng: ${rows.length} bản ghi</span></div>`;

  el.innerHTML = `<div class="table-wrap"><table>${thead}${tbody}</table></div>${pagination}`;

  if (onRowClick) {
    el.querySelectorAll("tr[data-row-idx]").forEach((tr) => {
      tr.addEventListener("click", (e) => {
        if (e.target.closest("button, input, a")) return;
        onRowClick(rows[Number(tr.dataset.rowIdx)]);
      });
    });
  }
  el.querySelectorAll("button[data-pg]").forEach((btn) => {
    btn.addEventListener("click", () => onPageChange(Number(btn.dataset.pg)));
  });
}

// ---------------- API CLIENT ----------------
async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { ...opts, headers });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const detail = data?.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : text;
    throw new Error(`${res.status} ${detail}`);
  }
  return { data, headers: res.headers };
}

// ---------------- THEME & NAVIGATION ----------------
function toggleTheme() {
  const html = document.documentElement;
  const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
  html.setAttribute("data-theme", next);
  localStorage.setItem("thht_theme", next);
  document.getElementById("theme-icon-sun").classList.toggle("hidden", next === "light");
  document.getElementById("theme-icon-moon").classList.toggle("hidden", next === "dark");
}

function toggleSidebar(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
}

function navigate(page) {
  state.page = page;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === page));
  document.querySelectorAll(".page").forEach((p) => p.classList.toggle("active", p.id === `page-${page}`));
  document.getElementById("bc-current").textContent = PAGE_TITLES[page] || page;
  toggleSidebar(false);
  loadCurrentPage();
}

function loadCurrentPage() {
  if (state.page === "dashboard") loadDashboard();
  else if (state.page === "academic") loadAcademic();
  else if (state.page === "finance") loadFinance();
  else if (state.page === "notification") loadNotifications();
  else if (state.page === "integration") loadIntegration();
}

// ---------------- AUTH & HEALTH ----------------
async function refreshHealth() {
  try {
    const { data } = await api("/api/system/health");
    for (const [svc, ok] of Object.entries(data)) {
      const dot = document.querySelector(`.health-dot[data-svc="${svc}"]`);
      if (dot) dot.className = "health-dot " + (ok ? "ok" : "down");
    }
  } catch { /* ignore */ }
}

async function loginAs(role, sub) {
  const { data } = await api("/api/auth/token", {
    method: "POST",
    body: JSON.stringify({ role, sub }),
  });
  state.token = data.token;
  state.role = data.role;
  state.sub = data.sub;
  document.getElementById("role-select").value = role;
  document.getElementById("sub-input").value = sub;
  showToast(`Đã chuyển sang ${sub} (${role})`, "success");
  loadCurrentPage();
}

function switchIdentity() {
  const role = document.getElementById("role-select").value;
  const sub = document.getElementById("sub-input").value.trim() || ROLE_DEFAULT_SUB[role];
  loginAs(role, sub).catch((e) => showToast(e.message, "error"));
}

document.getElementById("role-select").addEventListener("change", (e) => {
  document.getElementById("sub-input").value = ROLE_DEFAULT_SUB[e.target.value];
});

// ---------------- 1. DASHBOARD ----------------
async function loadDashboard() {
  renderSkeleton("dash-tx-container");
  try {
    const { data: courses } = await api("/api/academic/courses");
    document.getElementById("kpi-courses").textContent = courses.length;
  } catch { document.getElementById("kpi-courses").textContent = "—"; }

  try {
    const recPath = state.role === "STUDENT"
      ? `/api/finance/receivables?studentId=${encodeURIComponent(state.sub)}`
      : "/api/finance/receivables";
    const { data: recs } = await api(recPath);
    const unpaid = recs.filter((r) => r.status === "UNPAID").length;
    document.getElementById("kpi-receivables").textContent = recs.length;
    document.getElementById("kpi-receivables-meta").textContent = `${unpaid} chưa thanh toán`;
  } catch {
    document.getElementById("kpi-receivables").textContent = "—";
    document.getElementById("kpi-receivables-meta").textContent = "Cần quyền Finance/Student";
  }

  try {
    const notifPath = state.role === "STUDENT"
      ? `/api/notification/notifications?studentId=${encodeURIComponent(state.sub)}`
      : "/api/notification/notifications";
    const { data: notifs } = await api(notifPath);
    const sent = notifs.filter((n) => n.status === "SENT").length;
    document.getElementById("kpi-notifications").textContent = sent;
    document.getElementById("kpi-notifications-meta").textContent = `Tổng ${notifs.length} lượt`;
  } catch {
    document.getElementById("kpi-notifications").textContent = "—";
  }

  try {
    const [{ data: alertsData }, { data: txs }] = await Promise.all([
      api("/api/integration/alerts"),
      api("/api/integration/transactions?limit=10"),
    ]);
    document.getElementById("kpi-alerts").textContent = (alertsData.alerts || []).length;
    renderTable("dash-tx-container", {
      columns: [
        { label: "Transaction ID", render: (r) => `<code>${esc(r.transactionId)}</code>` },
        { label: "Sự kiện", render: (r) => esc(r.type) },
        { label: "Trạng thái", render: (r) => statusBadge(r.status) },
        { label: "Bước cuối", render: (r) => `${esc(r.lastStep)} (${esc(r.lastResult)})` },
        { label: "Cập nhật", render: (r) => fmtDate(r.updatedAt) },
      ],
      rows: txs,
      pageSize: 10,
      onRowClick: (r) => { navigate("integration"); loadTxDetail(r.transactionId); },
      emptyText: "Chưa có giao dịch tích hợp nào.",
    });
  } catch {
    document.getElementById("kpi-alerts").textContent = "—";
    document.getElementById("dash-tx-container").innerHTML =
      `<div class="empty-state">Chuyển sang vai trò <strong>Quản trị Tích hợp (INTEGRATION_ADMIN)</strong> để xem nhật ký giao dịch toàn hệ thống.</div>`;
  }
}

// ---------------- 2. ACADEMIC ----------------
async function loadAcademic() {
  const isStudent = state.role === "STUDENT";
  document.getElementById("academic-student-view").classList.toggle("hidden", !isStudent);
  document.getElementById("academic-staff-view").classList.toggle("hidden", isStudent);

  if (isStudent) {
    renderSkeleton("acad-courses-table");
    renderSkeleton("acad-reg-table");
    const sem = document.getElementById("student-semester").value.trim() || "2026-1";
    try {
      const [{ data: stu }, { data: courses }, { data: regs }] = await Promise.all([
        api(`/api/academic/students/${encodeURIComponent(state.sub)}`),
        api("/api/academic/courses"),
        api(`/api/academic/registrations?studentId=${encodeURIComponent(state.sub)}&semester=${encodeURIComponent(sem)}`),
      ]);
      state.courses = courses;
      state.regs = regs;
      const comp = stu.completedCourses?.length ? stu.completedCourses.join(", ") : "Chưa có";
      document.getElementById("student-info-badge").textContent = `${stu.studentId} · Đã học: ${comp}`;
      renderAcademicCourses();
      renderStudentRegistrations();
    } catch (e) {
      document.getElementById("acad-courses-table").innerHTML = `<div class="error-state">${esc(e.message)}</div>`;
    }
  } else {
    renderSkeleton("staff-courses-table");
    try {
      const { data: courses } = await api("/api/academic/courses");
      state.courses = courses;
      renderStaffCourses();
    } catch (e) {
      document.getElementById("staff-courses-table").innerHTML = `<div class="error-state">${esc(e.message)}</div>`;
    }
  }
}

function renderAcademicCourses() {
  const q = document.getElementById("acad-search").value.trim().toLowerCase();
  const t = document.getElementById("acad-type-filter").value;
  const regIds = new Set((state.regs[0]?.items || []).filter((i) => i.status === "REGISTERED").map((i) => i.courseId));
  const filtered = state.courses.filter((c) => {
    if (t !== "ALL" && c.courseType !== t) return false;
    if (q && !c.courseId.toLowerCase().includes(q) && !c.courseName.toLowerCase().includes(q)) return false;
    return true;
  });
  renderTable("acad-courses-table", {
    columns: [
      { label: "Chọn", render: (c) => `<input type="checkbox" class="course-pick" value="${esc(c.courseId)}" ${regIds.has(c.courseId) ? "disabled" : ""} />` },
      { label: "Mã HP", render: (c) => `<strong>${esc(c.courseId)}</strong>` },
      { label: "Tên học phần", render: (c) => esc(c.courseName) },
      { label: "TC", render: (c) => c.credits },
      { label: "Loại", render: (c) => statusBadge(c.courseType) },
      { label: "Lịch", render: (c) => esc(c.scheduleSlot) },
      { label: "Chỗ", render: (c) => `${c.seatsTaken}/${c.capacity}` },
    ],
    rows: filtered,
    page: state.pages.courses,
    onPageChange: (p) => { state.pages.courses = p; renderAcademicCourses(); },
    emptyText: "Không tìm thấy học phần phù hợp.",
  });
}

function renderStudentRegistrations() {
  const items = state.regs[0]?.items || [];
  renderTable("acad-reg-table", {
    columns: [
      { label: "Chọn", render: (i) => `<input type="checkbox" class="cancel-pick" value="${esc(i.courseId)}" ${i.status !== "REGISTERED" ? "disabled" : ""} />` },
      { label: "Mã HP", render: (i) => `<strong>${esc(i.courseId)}</strong>` },
      { label: "TC", render: (i) => i.credits },
      { label: "Loại", render: (i) => esc(i.courseType) },
      { label: "Trạng thái", render: (i) => statusBadge(i.status) },
    ],
    rows: items,
    emptyText: "Chưa có học phần nào được đăng ký trong học kỳ này.",
  });
}

function renderStaffCourses() {
  const q = document.getElementById("staff-acad-search").value.trim().toLowerCase();
  const filtered = state.courses.filter((c) => !q || c.courseId.toLowerCase().includes(q) || c.courseName.toLowerCase().includes(q));
  renderTable("staff-courses-table", {
    columns: [
      { label: "Mã HP", render: (c) => `<strong>${esc(c.courseId)}</strong>` },
      { label: "Tên học phần", render: (c) => esc(c.courseName) },
      { label: "TC", render: (c) => c.credits },
      { label: "Loại", render: (c) => statusBadge(c.courseType) },
      { label: "Lịch học", render: (c) => esc(c.scheduleSlot) },
      { label: "Sĩ số", render: (c) => `${c.seatsTaken}/${c.capacity}` },
      { label: "Tiên quyết", render: (c) => c.prerequisites?.length ? esc(c.prerequisites.join(", ")) : "—" },
    ],
    rows: filtered,
    page: state.pages.staffCourses,
    onPageChange: (p) => { state.pages.staffCourses = p; renderStaffCourses(); },
  });
}

async function submitRegistration() {
  const courseIds = Array.from(document.querySelectorAll(".course-pick:checked")).map((c) => c.value);
  if (!courseIds.length) return showToast("Vui lòng chọn ít nhất 1 học phần.", "error");
  const semester = document.getElementById("student-semester").value.trim() || "2026-1";
  try {
    const { data } = await api("/api/academic/registrations", {
      method: "POST",
      body: JSON.stringify({ studentId: state.sub, semester, courseIds }),
    });
    showToast(`Đăng ký thành công! Transaction: ${data.transactionId}`, "success");
    state.lastTxId = data.transactionId;
    document.getElementById("academic-student-banner").classList.remove("hidden");
    document.getElementById("live-tx-id").textContent = data.transactionId;
    loadAcademic();
  } catch (e) {
    showToast("Đăng ký bị từ chối: " + e.message, "error");
  }
}

async function cancelSelectedCourses() {
  const courseIds = Array.from(document.querySelectorAll(".cancel-pick:checked")).map((c) => c.value);
  if (!courseIds.length) return showToast("Vui lòng chọn học phần cần hủy.", "error");
  const semester = document.getElementById("student-semester").value.trim() || "2026-1";
  try {
    const { data } = await api("/api/academic/registrations/cancel", {
      method: "POST",
      body: JSON.stringify({ studentId: state.sub, semester, courseIds }),
    });
    showToast(`Đã gửi yêu cầu hủy! Transaction: ${data.transactionId}`, "success");
    state.lastTxId = data.transactionId;
    document.getElementById("academic-student-banner").classList.remove("hidden");
    document.getElementById("live-tx-id").textContent = data.transactionId;
    loadAcademic();
  } catch (e) {
    showToast("Hủy học phần thất bại: " + e.message, "error");
  }
}

function inspectTxFromStudent() {
  if (!state.lastTxId) return;
  loginAs("INTEGRATION_ADMIN", "ADMIN_01").then(() => {
    navigate("integration");
    loadTxDetail(state.lastTxId);
  });
}

function openCourseModal() {
  openModal("Thêm / Cập nhật học phần", `
    <form id="course-modal-form" class="form-grid" onsubmit="saveCourse(event)">
      <label>Mã học phần <input name="courseId" class="input" required placeholder="VD: IT202" /></label>
      <label>Tên học phần <input name="courseName" class="input" required placeholder="VD: Mạng máy tính" /></label>
      <label>Số tín chỉ <input name="credits" type="number" min="1" value="3" class="input" required /></label>
      <label>Loại học phần
        <select name="courseType" class="select">
          <option value="THEORY">THEORY</option>
          <option value="PRACTICE">PRACTICE</option>
        </select>
      </label>
      <label>Sức chứa <input name="capacity" type="number" min="1" value="100" class="input" required /></label>
      <label>Khung giờ <input name="scheduleSlot" class="input" required placeholder="VD: T4-C1" /></label>
      <label class="full">Tiên quyết (cách nhau dấu phẩy) <input name="prerequisites" class="input" placeholder="VD: IT101" /></label>
    </form>`,
    `<button class="btn btn-secondary btn-sm" onclick="closeModal()">Hủy</button>
     <button class="btn btn-primary btn-sm" onclick="document.getElementById('course-modal-form').requestSubmit()">Lưu học phần</button>`
  );
}

async function saveCourse(e) {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = {
    courseId: String(f.get("courseId")).trim(),
    courseName: String(f.get("courseName")).trim(),
    credits: Number(f.get("credits")),
    courseType: String(f.get("courseType")),
    capacity: Number(f.get("capacity")),
    scheduleSlot: String(f.get("scheduleSlot")).trim(),
    prerequisites: String(f.get("prerequisites") || "").split(",").map((s) => s.trim()).filter(Boolean),
  };
  try {
    await api("/api/academic/courses", { method: "POST", body: JSON.stringify(body) });
    showToast(`Đã lưu học phần ${body.courseId}`, "success");
    closeModal();
    loadAcademic();
  } catch (err) {
    showToast("Lỗi lưu học phần: " + err.message, "error");
  }
}

async function syncContacts() {
  try {
    const { data: contacts } = await api("/api/academic/contacts/export");
    const { data: res } = await api("/api/notification/contacts/bulk", { method: "POST", body: JSON.stringify(contacts) });
    showToast(`Đã đồng bộ ${res.count} liên hệ sang Notification.`, "success");
  } catch (e) {
    showToast("Đồng bộ danh bạ lỗi: " + e.message, "error");
  }
}

// ---------------- 3. FINANCE ----------------
async function loadFinance() {
  document.getElementById("btn-manage-rates").classList.toggle("hidden", state.role !== "FINANCE_STAFF");
  renderSkeleton("finance-table-container");
  try {
    const path = state.role === "STUDENT"
      ? `/api/finance/receivables?studentId=${encodeURIComponent(state.sub)}`
      : "/api/finance/receivables";
    const { data } = await api(path);
    state.receivables = data;
    renderFinanceTable();
  } catch (e) {
    document.getElementById("finance-table-container").innerHTML = `<div class="error-state">Không thể tải khoản thu (${esc(e.message)}). Hãy chọn vai trò FINANCE_STAFF hoặc STUDENT.</div>`;
  }
}

function renderFinanceTable() {
  const q = document.getElementById("fin-filter-student").value.trim().toUpperCase();
  const st = document.getElementById("fin-filter-status").value;
  const rows = state.receivables.filter((r) => {
    if (q && !r.studentId.toUpperCase().includes(q)) return false;
    if (st === "MANUAL") return r.needsManualReview;
    if (st !== "ALL" && r.status !== st) return false;
    return true;
  });
  renderTable("finance-table-container", {
    columns: [
      { label: "Sinh viên", render: (r) => `<strong>${esc(r.studentId)}</strong>` },
      { label: "Học kỳ", render: (r) => esc(r.semester) },
      { label: "Số tiền", render: (r) => `<strong>${fmtVnd(r.totalAmount)}</strong>` },
      { label: "Trạng thái", render: (r) => `${statusBadge(r.status)} ${r.needsManualReview ? statusBadge("MANUAL_REVIEW") : ""}` },
      { label: "Hạn đóng", render: (r) => esc(r.dueDate.slice(0, 10)) },
      { label: "Thao tác", render: (r) => `
        <div class="inline-group">
          <button class="btn btn-secondary btn-xs" onclick='openReceivableDetail(${JSON.stringify(r)})'>Chi tiết</button>
          ${state.role === "FINANCE_STAFF" && r.status === "UNPAID"
            ? `<button class="btn btn-success btn-xs" onclick="payReceivable('${esc(r.studentId)}','${esc(r.semester)}')">Thanh toán</button>`
            : ""}
        </div>` },
    ],
    rows,
    page: state.pages.finance,
    onPageChange: (p) => { state.pages.finance = p; renderFinanceTable(); },
    emptyText: "Không có khoản thu nào phù hợp.",
  });
}

function openReceivableDetail(r) {
  const itemsHtml = r.items.map((i) =>
    `<tr><td>${esc(i.courseId)}</td><td>${i.credits}</td><td>${i.courseType}</td><td>${fmtVnd(i.unitPrice)}</td><td><strong>${fmtVnd(i.amount)}</strong></td></tr>`
  ).join("");
  openModal(`Khoản thu · ${r.studentId} (${r.semester})`, `
    <p><strong>Mã khoản thu:</strong> <code>${esc(r.receivableId)}</code></p>
    <p><strong>Trạng thái:</strong> ${statusBadge(r.status)} · <strong>Tổng tiền:</strong> ${fmtVnd(r.totalAmount)}</p>
    ${r.needsManualReview ? `<p class="error-state">Cần xử lý thủ công: ${esc(r.manualReviewReason || "")}</p>` : ""}
    <div class="table-wrap"><table>
      <thead><tr><th>Mã HP</th><th>TC</th><th>Loại</th><th>Đơn giá</th><th>Thành tiền</th></tr></thead>
      <tbody>${itemsHtml}</tbody>
    </table></div>`
  );
}

async function payReceivable(studentId, semester) {
  try {
    await api(`/api/finance/receivables/${encodeURIComponent(studentId)}/${encodeURIComponent(semester)}/pay`, { method: "POST" });
    showToast(`Đã xác nhận thanh toán cho ${studentId} (${semester})`, "success");
    loadFinance();
  } catch (e) {
    showToast("Thanh toán thất bại: " + e.message, "error");
  }
}

async function openRatesModal() {
  try {
    const { data: rates } = await api("/api/finance/rates");
    const rowsHtml = rates.map((r) => `<tr><td>${esc(r.semester)}</td><td>${r.courseType}</td><td>${fmtVnd(r.unitPrice)}</td><td>${statusBadge(r.active ? "ACTIVE" : "OFF")}</td></tr>`).join("");
    openModal("Cấu hình đơn giá tín chỉ", `
      <div class="table-wrap mb-16"><table>
        <thead><tr><th>Học kỳ</th><th>Loại</th><th>Đơn giá</th><th>Trạng thái</th></tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table></div>
      <form id="rate-modal-form" class="form-grid" onsubmit="saveRate(event)">
        <label>Học kỳ <input name="semester" value="2026-1" class="input" required /></label>
        <label>Loại HP <select name="courseType" class="select"><option value="THEORY">THEORY</option><option value="PRACTICE">PRACTICE</option></select></label>
        <label class="full">Đơn giá (VND) <input name="unitPrice" type="number" min="1" value="500000" class="input" required /></label>
      </form>`,
      `<button class="btn btn-secondary btn-sm" onclick="closeModal()">Đóng</button>
       <button class="btn btn-primary btn-sm" onclick="document.getElementById('rate-modal-form').requestSubmit()">Lưu đơn giá</button>`
    );
  } catch (e) {
    showToast("Không tải được đơn giá: " + e.message, "error");
  }
}

async function saveRate(e) {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    await api("/api/finance/rates", {
      method: "POST",
      body: JSON.stringify({
        semester: String(f.get("semester")).trim(),
        courseType: String(f.get("courseType")),
        unitPrice: Number(f.get("unitPrice")),
        active: true,
      }),
    });
    showToast("Đã cập nhật đơn giá tín chỉ.", "success");
    closeModal();
  } catch (err) {
    showToast("Lỗi lưu đơn giá: " + err.message, "error");
  }
}

// ---------------- 4. NOTIFICATION ----------------
async function loadNotifications() {
  renderSkeleton("notification-table-container");
  try {
    const path = state.role === "STUDENT"
      ? `/api/notification/notifications?studentId=${encodeURIComponent(state.sub)}`
      : "/api/notification/notifications";
    const { data } = await api(path);
    state.notifications = data;
    renderNotificationsTable();
  } catch (e) {
    document.getElementById("notification-table-container").innerHTML = `<div class="error-state">Không thể tải thông báo (${esc(e.message)}).</div>`;
  }
}

function renderNotificationsTable() {
  const q = document.getElementById("notif-filter-student").value.trim().toUpperCase();
  const st = document.getElementById("notif-filter-status").value;
  const rows = state.notifications.filter((n) => {
    if (q && !(n.studentId || "").toUpperCase().includes(q)) return false;
    if (st !== "ALL" && n.status !== st) return false;
    return true;
  });
  renderTable("notification-table-container", {
    columns: [
      { label: "Sinh viên", render: (n) => `<strong>${esc(n.studentId)}</strong>` },
      { label: "Học kỳ", render: (n) => esc(n.semester) },
      { label: "Kênh", render: (n) => esc(n.channel) },
      { label: "Trạng thái", render: (n) => statusBadge(n.status) },
      { label: "Thời gian", render: (n) => fmtDate(n.createdAt) },
      { label: "Thao tác", render: (n) => `<button class="btn btn-secondary btn-xs" onclick='openNotifDetail(${JSON.stringify(n)})'>Chi tiết</button>` },
    ],
    rows,
    page: state.pages.notification,
    onPageChange: (p) => { state.pages.notification = p; renderNotificationsTable(); },
    emptyText: "Chưa có thông báo nào.",
  });
}

function openNotifDetail(n) {
  openModal("Chi tiết thông báo", `
    <p><strong>Notification ID:</strong> <code>${esc(n.notificationId)}</code></p>
    <p><strong>Transaction ID:</strong> <code>${esc(n.transactionId)}</code></p>
    <p><strong>Sinh viên:</strong> ${esc(n.studentId)} · <strong>Học kỳ:</strong> ${esc(n.semester)}</p>
    <p><strong>Trạng thái:</strong> ${statusBadge(n.status)} · <strong>Số lần thử:</strong> ${n.attemptCount}</p>
    ${n.failureReason ? `<p class="error-state">Lỗi: ${esc(n.failureReason)}</p>` : ""}
  `);
}

// ---------------- 5. INTEGRATION MONITOR ----------------
async function loadIntegration() {
  if (state.role !== "INTEGRATION_ADMIN") {
    document.getElementById("integration-tx-table").innerHTML = `<div class="empty-state">Hãy chọn vai trò <strong>INTEGRATION_ADMIN</strong> ở thanh trên để giám sát luồng tích hợp và DLQ.</div>`;
    document.getElementById("dlq-table-container").innerHTML = "";
    return;
  }
  renderSkeleton("integration-tx-table");
  try {
    const [{ data: alertsData }, { data: txs }, { data: dlqs }] = await Promise.all([
      api("/api/integration/alerts"),
      api("/api/integration/transactions?limit=100"),
      api("/api/integration/dlq"),
    ]);
    state.transactions = txs;
    const alerts = alertsData.alerts || [];
    const ab = document.getElementById("alerts-banner");
    if (alerts.length) {
      ab.classList.remove("hidden");
      ab.innerHTML = `<strong>Cảnh báo hệ thống:</strong> ${alerts.map((a) => `${statusBadge(a.code)} (${a.count})`).join(" ")}`;
    } else {
      ab.classList.add("hidden");
    }
    renderIntegrationTable();
    renderTable("dlq-table-container", {
      columns: [
        { label: "Queue", render: (d) => `<code>${esc(d.queue)}</code>` },
        { label: "Số lượng", render: (d) => `<strong>${d.messages}</strong>` },
        { label: "Thao tác", render: (d) => `
          <div class="inline-group">
            <button class="btn btn-secondary btn-xs" onclick="peekDlq('${esc(d.queue)}')">Xem</button>
            <button class="btn btn-primary btn-xs" onclick="replayDlq('${esc(d.queue)}')" ${d.messages === 0 ? "disabled" : ""}>Replay</button>
          </div>` },
      ],
      rows: dlqs,
    });
  } catch (e) {
    document.getElementById("integration-tx-table").innerHTML = `<div class="error-state">${esc(e.message)}</div>`;
  }
}

function renderIntegrationTable() {
  renderTable("integration-tx-table", {
    columns: [
      { label: "Transaction ID", render: (t) => `<code>${esc(t.transactionId)}</code>` },
      { label: "Sự kiện", render: (t) => esc(t.type) },
      { label: "Trạng thái", render: (t) => statusBadge(t.status) },
      { label: "Bước cuối", render: (t) => esc(t.lastStep) },
      { label: "Cập nhật", render: (t) => fmtDate(t.updatedAt) },
    ],
    rows: state.transactions,
    page: state.pages.integration,
    onPageChange: (p) => { state.pages.integration = p; renderIntegrationTable(); },
    onRowClick: (t) => loadTxDetail(t.transactionId),
    emptyText: "Chưa có giao dịch nào.",
  });
}

async function lookupTransaction() {
  const id = document.getElementById("tx-search-input").value.trim();
  if (id) await loadTxDetail(id);
}

async function loadTxDetail(txId) {
  document.getElementById("tx-search-input").value = txId;
  try {
    const { data } = await api(`/api/integration/transactions/${encodeURIComponent(txId)}`);
    const badge = document.getElementById("tx-detail-badge");
    badge.textContent = data.status;
    badge.className = "badge " + badgeClass(data.status);
    document.getElementById("tx-detail-box").innerHTML = `
      <div class="mb-16"><strong>Transaction ID:</strong> <code>${esc(data.transactionId)}</code></div>
      <div class="timeline">
        ${data.steps.map((s) => `
          <div class="timeline-item ${s.result === "ERROR" ? "err" : "ok"}">
            <div class="timeline-title">
              <span>${esc(s.step)} · ${esc(s.sourceSystem)}</span>
              <span>${statusBadge(s.result)} ${s.errorCode ? statusBadge(s.errorCode) : ""}</span>
            </div>
            <div class="timeline-meta">${fmtDate(s.loggedAt)} · eventId: <code>${esc(s.eventId)}</code> · attempt: ${s.attemptCount}</div>
          </div>`).join("")}
      </div>`;
  } catch (e) {
    showToast("Không tìm thấy giao dịch: " + e.message, "error");
  }
}

async function peekDlq(queue) {
  try {
    const { data } = await api(`/api/integration/dlq/${encodeURIComponent(queue)}?limit=10`);
    openModal(`Nội dung DLQ · ${queue}`, `<pre style="overflow:auto;max-height:360px;font-size:12px;">${esc(JSON.stringify(data, null, 2))}</pre>`);
  } catch (e) {
    showToast("Lỗi xem DLQ: " + e.message, "error");
  }
}

async function replayDlq(queue) {
  try {
    const { data } = await api("/api/integration/dlq/replay", { method: "POST", body: JSON.stringify({ queue, count: 10 }) });
    showToast(`Đã replay ${data.replayed} message từ ${queue}`, "success");
    loadIntegration();
  } catch (e) {
    showToast("Replay thất bại: " + e.message, "error");
  }
}

// ---------------- INIT ----------------
const savedTheme = localStorage.getItem("thht_theme");
if (savedTheme === "dark") toggleTheme();
refreshHealth();
setInterval(refreshHealth, 10000);
loginAs("STUDENT", "SV001").catch((e) => showToast("Khởi tạo thất bại: " + e.message, "error"));
