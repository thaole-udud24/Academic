import { api, esc, store } from "../services/api.js";
import { StatCard } from "../shared/ui/StatCard.js";
import { DonutChart, BarChart } from "../shared/ui/Charts.js";
import { StatusBadge } from "../shared/ui/StatusBadge.js";
import { renderDataTable } from "../shared/ui/DataTable.js";
import { ErrorState, LoadingSkeleton } from "../shared/ui/EmptyState.js";
import { openModal, closeModal } from "../shared/ui/Modal.js";
import { showToast } from "../shared/ui/Toast.js";

let state = {
  courses: [], regs: [], tab: "catalog", page: 1,
  search: "", type: "ALL", seatFilter: "ALL", semester: "2026-1",
};

export async function renderAcademic(root, { onInspectTx }) {
  const isStudent = store.role === "STUDENT";
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Đăng ký học phần</h1>
        <p class="page-desc">Tra cứu học phần, theo dõi đăng ký và quản lý kế hoạch học tập theo học kỳ (${esc(state.semester)}).</p>
      </div>
      <div class="page-actions">
        ${isStudent ? `<button class="btn btn-primary btn-sm" id="acad-submit">Đăng ký môn đã chọn</button>`
                    : `<button class="btn btn-secondary btn-sm" id="acad-sync">Đồng bộ danh bạ → Notification</button>
                       <button class="btn btn-primary btn-sm" id="acad-add">+ Thêm học phần</button>`}
      </div>
    </div>

    <div class="stat-grid" id="acad-stats">${LoadingSkeleton(2)}</div>
    <div class="charts-grid" id="acad-charts">${LoadingSkeleton(2)}</div>

    ${isStudent && store.lastTxId ? `
      <div class="card mb-16" style="border-color:var(--color-primary);background:var(--color-primary-subtle)">
        <div class="toolbar" style="margin:0">
          <div><strong>Giao dịch vừa phát sinh:</strong> <code>${esc(store.lastTxId)}</code></div>
          <button class="btn btn-secondary btn-sm" id="acad-tx-inspect">Theo dõi trên Monitor →</button>
        </div>
      </div>` : ""}

    <div class="card">
      ${isStudent ? `
        <div class="sub-tabs" id="acad-tabs">
          <button class="sub-tab ${state.tab === "catalog" ? "active" : ""}" data-tab="catalog">Danh mục học phần (<span id="tab-cnt-cat">0</span>)</button>
          <button class="sub-tab ${state.tab === "registered" ? "active" : ""}" data-tab="registered">Học phần đã đăng ký (<span id="tab-cnt-reg">0</span>)</button>
          <button class="sub-tab ${state.tab === "schedule" ? "active" : ""}" data-tab="schedule">Lịch học</button>
        </div>` : ""}
      <div class="toolbar" id="acad-toolbar">
        <div class="toolbar-group">
          <input id="acad-q" class="input" placeholder="Tìm mã hoặc tên học phần..." value="${esc(state.search)}" />
          <select id="acad-type" class="select">
            <option value="ALL" ${state.type === "ALL" ? "selected" : ""}>Tất cả loại</option>
            <option value="THEORY" ${state.type === "THEORY" ? "selected" : ""}>Lý thuyết</option>
            <option value="PRACTICE" ${state.type === "PRACTICE" ? "selected" : ""}>Thực hành</option>
          </select>
          <select id="acad-seat" class="select">
            <option value="ALL" ${state.seatFilter === "ALL" ? "selected" : ""}>Tất cả chỗ</option>
            <option value="OPEN" ${state.seatFilter === "OPEN" ? "selected" : ""}>Còn chỗ</option>
            <option value="FULL" ${state.seatFilter === "FULL" ? "selected" : ""}>Đã đầy</option>
          </select>
          <input id="acad-sem" class="input" style="width:92px" value="${esc(state.semester)}" title="Học kỳ" />
          <button class="btn btn-ghost btn-sm" id="acad-clear">Xóa lọc</button>
        </div>
        <span class="muted" id="acad-count"></span>
      </div>
      <div id="acad-main-table">${LoadingSkeleton(4)}</div>
    </div>`;

  // Bindings
  document.getElementById("acad-q").oninput = (e) => { state.search = e.target.value; state.page = 1; drawContent(root, { onInspectTx }); };
  document.getElementById("acad-type").onchange = (e) => { state.type = e.target.value; state.page = 1; drawContent(root, { onInspectTx }); };
  document.getElementById("acad-seat").onchange = (e) => { state.seatFilter = e.target.value; state.page = 1; drawContent(root, { onInspectTx }); };
  document.getElementById("acad-sem").onchange = (e) => { state.semester = e.target.value.trim() || "2026-1"; renderAcademic(root, { onInspectTx }); };
  document.getElementById("acad-clear").onclick = () => {
    state.search = ""; state.type = "ALL"; state.seatFilter = "ALL"; state.page = 1;
    renderAcademic(root, { onInspectTx });
  };

  if (isStudent) {
    document.getElementById("acad-submit").onclick = () => doRegister(root, { onInspectTx });
    const insp = document.getElementById("acad-tx-inspect");
    if (insp) insp.onclick = () => onInspectTx(store.lastTxId);
    document.querySelectorAll("#acad-tabs .sub-tab").forEach((t) => {
      t.onclick = () => { state.tab = t.dataset.tab; state.page = 1; renderAcademic(root, { onInspectTx }); };
    });
  } else {
    document.getElementById("acad-add").onclick = () => openCourseModal(root, { onInspectTx });
    document.getElementById("acad-sync").onclick = syncContacts;
  }

  try {
    const reqs = [api("/api/academic/courses")];
    if (isStudent) reqs.push(api(`/api/academic/registrations?studentId=${encodeURIComponent(store.sub)}&semester=${encodeURIComponent(state.semester)}`));
    const res = await Promise.all(reqs);
    state.courses = res[0].data;
    state.regs = isStudent ? res[1].data : [];
    drawStatsAndCharts(isStudent);
    drawContent(root, { onInspectTx });
  } catch (e) {
    document.getElementById("acad-main-table").innerHTML = ErrorState(e.message);
  }
}

function drawStatsAndCharts(isStudent) {
  const courses = state.courses;
  const regItems = (state.regs[0]?.items || []).filter((i) => i.status === "CONFIRMED" || i.status === "REGISTERED");
  const totalCredits = regItems.reduce((s, i) => s + Number(i.credits || 0), 0);
  const openCourses = courses.filter((c) => c.seatsTaken < c.capacity).length;
  const fullCourses = courses.length - openCourses;

  document.getElementById("acad-stats").innerHTML = [
    StatCard({ label: "Tổng học phần mở", value: courses.length, meta: `Học kỳ ${state.semester}`, tone: "blue",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>` }),
    StatCard({ label: isStudent ? "Học phần đã đăng ký" : "Học phần còn chỗ", value: isStudent ? regItems.length : openCourses, meta: isStudent ? `${totalCredits} tín chỉ` : `${fullCourses} lớp đã đầy`, tone: "emerald",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>` }),
    StatCard({ label: isStudent ? "Tổng tín chỉ đăng ký" : "Tổng sức chứa", value: isStudent ? totalCredits : courses.reduce((s, c) => s + c.capacity, 0), meta: isStudent ? "Tín chỉ tích lũy kỳ" : "Chỗ toàn hệ thống", tone: "sky",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>` }),
    StatCard({ label: "Học phần hết chỗ", value: fullCourses, meta: fullCourses ? "Cần theo dõi sĩ số" : "Tất cả đều còn chỗ", tone: "amber",
      iconSvg: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>` }),
  ].join("");

  const theoryCount = courses.filter((c) => c.courseType === "THEORY").length;
  const practiceCount = courses.filter((c) => c.courseType === "PRACTICE").length;
  const barItems = courses.slice(0, 5).map((c) => ({
    label: `${c.courseId} · ${c.courseName}`,
    value: c.seatsTaken,
    max: c.capacity,
    displayValue: `${c.seatsTaken}/${c.capacity}`,
    color: c.seatsTaken >= c.capacity ? "var(--color-error)" : "var(--color-primary)",
  }));

  document.getElementById("acad-charts").innerHTML = [
    DonutChart({
      title: "Phân bố học phần theo loại",
      subtitle: "Lý thuyết vs Thực hành",
      unit: "môn",
      items: [
        { label: "Lý thuyết (THEORY)", value: theoryCount, color: "var(--color-primary)" },
        { label: "Thực hành (PRACTICE)", value: practiceCount, color: "var(--color-success)" },
      ],
    }),
    BarChart({
      title: "Tỷ lệ lấp đầy sĩ số",
      subtitle: "5 học phần đầu tiên",
      unit: "chỗ",
      items: barItems,
    }),
  ].join("");
}

function drawContent(root, ctx) {
  const isStudent = store.role === "STUDENT";
  const allRegItems = state.regs[0]?.items || [];
  const activeRegItems = allRegItems.filter((i) => i.status === "CONFIRMED" || i.status === "REGISTERED");
  const regIds = new Set(activeRegItems.map((i) => i.courseId));

  if (isStudent) {
    const cCat = document.getElementById("tab-cnt-cat");
    const cReg = document.getElementById("tab-cnt-reg");
    if (cCat) cCat.textContent = state.courses.length;
    if (cReg) cReg.textContent = activeRegItems.length;
  }

  if (isStudent && state.tab === "registered") {
    document.getElementById("acad-count").textContent = `${allRegItems.length} kết quả`;
    renderDataTable("acad-main-table", {
      columns: [
        { label: "Mã học phần", render: (i) => `<strong>${esc(i.courseId)}</strong>` },
        { label: "Số tín chỉ", render: (i) => i.credits },
        { label: "Loại học phần", render: (i) => StatusBadge(i.courseType) },
        { label: "Trạng thái", render: (i) => StatusBadge(i.status) },
        { label: "Thao tác", render: (i) => (i.status === "CONFIRMED" || i.status === "REGISTERED")
          ? `<button class="btn btn-danger btn-xs" data-inline-cancel="${esc(i.courseId)}">Hủy đăng ký</button>` : "—" },
      ],
      rows: allRegItems, emptyTitle: "Chưa có học phần nào", emptyDesc: "Chuyển sang tab Danh mục học phần để đăng ký.",
    });
    document.querySelectorAll("[data-inline-cancel]").forEach((b) => {
      b.onclick = () => doCancelIds([b.dataset.inlineCancel], root, ctx);
    });
    return;
  }

  if (isStudent && state.tab === "schedule") {
    const myCourses = state.courses.filter((c) => regIds.has(c.courseId));
    document.getElementById("acad-count").textContent = `${myCourses.length} môn`;
    renderDataTable("acad-main-table", {
      columns: [
        { label: "Lịch học", render: (c) => `<strong>${esc(c.scheduleSlot)}</strong>` },
        { label: "Mã học phần", render: (c) => esc(c.courseId) },
        { label: "Tên học phần", render: (c) => esc(c.courseName) },
        { label: "Số tín chỉ", render: (c) => c.credits },
        { label: "Loại", render: (c) => StatusBadge(c.courseType) },
      ],
      rows: myCourses, emptyTitle: "Chưa có lịch học", emptyDesc: "Đăng ký học phần để xem lịch học trong kỳ.",
    });
    return;
  }

  const q = state.search.trim().toLowerCase();
  const rows = state.courses.filter((c) => {
    if (state.type !== "ALL" && c.courseType !== state.type) return false;
    if (state.seatFilter === "OPEN" && c.seatsTaken >= c.capacity) return false;
    if (state.seatFilter === "FULL" && c.seatsTaken < c.capacity) return false;
    if (q && !c.courseId.toLowerCase().includes(q) && !c.courseName.toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById("acad-count").textContent = `${rows.length} kết quả`;

  const cols = isStudent
    ? [{ label: "", render: (c) => `<input type="checkbox" class="course-pick" value="${esc(c.courseId)}" ${regIds.has(c.courseId) ? "disabled" : ""} />` }]
    : [];
  cols.push(
    { label: "Mã học phần", render: (c) => `<strong>${esc(c.courseId)}</strong>` },
    { label: "Tên học phần", render: (c) => esc(c.courseName) },
    { label: "Số tín chỉ", render: (c) => c.credits },
    { label: "Loại học phần", render: (c) => StatusBadge(c.courseType) },
    { label: "Lịch học", render: (c) => esc(c.scheduleSlot) },
    { label: "Sĩ số", render: (c) => `${c.seatsTaken}/${c.capacity}` },
    { label: "Trạng thái", render: (c) => StatusBadge(c.seatsTaken >= c.capacity ? "FULL" : "OPEN") },
  );
  if (isStudent) {
    cols.push({
      label: "Thao tác",
      render: (c) => regIds.has(c.courseId)
        ? StatusBadge("CONFIRMED")
        : `<button class="btn btn-primary btn-xs" data-inline-reg="${esc(c.courseId)}" ${c.seatsTaken >= c.capacity ? "disabled" : ""}>Đăng ký</button>`,
    });
  }

  renderDataTable("acad-main-table", {
    columns: cols,
    rows, page: state.page, onPageChange: (p) => { state.page = p; drawContent(root, ctx); },
    onRowClick: (c) => openModal(`Chi tiết học phần · ${c.courseId}`, `
      <p><strong>Tên học phần:</strong> ${esc(c.courseName)}</p>
      <p><strong>Tín chỉ:</strong> ${c.credits} · <strong>Loại:</strong> ${StatusBadge(c.courseType)}</p>
      <p><strong>Lịch học:</strong> ${esc(c.scheduleSlot)} · <strong>Sĩ số:</strong> ${c.seatsTaken}/${c.capacity}</p>
      <p><strong>Tiên quyết:</strong> ${c.prerequisites?.length ? esc(c.prerequisites.join(", ")) : "Không có"}</p>`),
  });

  if (isStudent) {
    document.querySelectorAll("[data-inline-reg]").forEach((b) => {
      b.onclick = () => doRegisterIds([b.dataset.inlineReg], root, ctx);
    });
  }
}

async function doRegisterIds(courseIds, root, ctx) {
  try {
    const { data } = await api("/api/academic/registrations", { method: "POST", body: JSON.stringify({ studentId: store.sub, semester: state.semester, courseIds }) });
    store.lastTxId = data.transactionId;
    showToast(`Đăng ký thành công! Tx: ${data.transactionId}`, "success");
    renderAcademic(root, ctx);
  } catch (e) { showToast(e.message, "error"); }
}

async function doCancelIds(courseIds, root, ctx) {
  try {
    const { data } = await api("/api/academic/registrations/cancel", { method: "POST", body: JSON.stringify({ studentId: store.sub, semester: state.semester, courseIds }) });
    store.lastTxId = data.transactionId;
    showToast(`Đã gửi yêu cầu hủy! Tx: ${data.transactionId}`, "success");
    renderAcademic(root, ctx);
  } catch (e) { showToast(e.message, "error"); }
}

async function doRegister(root, ctx) {
  const courseIds = Array.from(document.querySelectorAll(".course-pick:checked")).map((c) => c.value);
  if (!courseIds.length) return showToast("Vui lòng chọn ít nhất 1 học phần.", "error");
  try {
    const { data } = await api("/api/academic/registrations", { method: "POST", body: JSON.stringify({ studentId: store.sub, semester: state.semester, courseIds }) });
    store.lastTxId = data.transactionId;
    showToast(`Đăng ký thành công! Tx: ${data.transactionId}`, "success");
    renderAcademic(root, ctx);
  } catch (e) { showToast(e.message, "error"); }
}

async function doCancel(root, ctx) {
  const courseIds = Array.from(document.querySelectorAll(".cancel-pick:checked")).map((c) => c.value);
  if (!courseIds.length) return showToast("Vui lòng chọn học phần cần hủy.", "error");
  try {
    const { data } = await api("/api/academic/registrations/cancel", { method: "POST", body: JSON.stringify({ studentId: store.sub, semester: state.semester, courseIds }) });
    store.lastTxId = data.transactionId;
    showToast(`Đã gửi yêu cầu hủy! Tx: ${data.transactionId}`, "success");
    renderAcademic(root, ctx);
  } catch (e) { showToast(e.message, "error"); }
}

function openCourseModal(root, ctx) {
  openModal("Thêm / Cập nhật học phần", `
    <form id="acad-course-form" class="form-grid">
      <label>Mã học phần <input name="courseId" class="input" required placeholder="VD: IT202" /></label>
      <label>Tên học phần <input name="courseName" class="input" required placeholder="VD: Mạng máy tính" /></label>
      <label>Số tín chỉ <input name="credits" type="number" min="1" value="3" class="input" required /></label>
      <label>Loại <select name="courseType" class="select"><option value="THEORY">THEORY</option><option value="PRACTICE">PRACTICE</option></select></label>
      <label>Sức chứa <input name="capacity" type="number" min="1" value="100" class="input" required /></label>
      <label>Khung giờ <input name="scheduleSlot" class="input" required placeholder="VD: T4-C1" /></label>
      <label class="full">Tiên quyết (cách nhau dấu phẩy) <input name="prerequisites" class="input" placeholder="VD: IT101" /></label>
    </form>`,
    `<button class="btn btn-secondary btn-sm" id="m-cancel">Hủy</button>
     <button class="btn btn-primary btn-sm" id="m-save">Lưu học phần</button>`
  );
  document.getElementById("m-cancel").onclick = closeModal;
  document.getElementById("m-save").onclick = async () => {
    const f = new FormData(document.getElementById("acad-course-form"));
    try {
      await api("/api/academic/courses", { method: "POST", body: JSON.stringify({
        courseId: String(f.get("courseId")).trim(), courseName: String(f.get("courseName")).trim(),
        credits: Number(f.get("credits")), courseType: String(f.get("courseType")),
        capacity: Number(f.get("capacity")), scheduleSlot: String(f.get("scheduleSlot")).trim(),
        prerequisites: String(f.get("prerequisites") || "").split(",").map((s) => s.trim()).filter(Boolean),
      }) });
      showToast("Đã lưu học phần.", "success");
      closeModal();
      renderAcademic(root, ctx);
    } catch (e) { showToast(e.message, "error"); }
  };
}

async function syncContacts() {
  try {
    const { data: contacts } = await api("/api/academic/contacts/export");
    const { data: res } = await api("/api/notification/contacts/bulk", { method: "POST", body: JSON.stringify(contacts) });
    showToast(`Đã đồng bộ ${res.count} liên hệ sang Notification.`, "success");
  } catch (e) { showToast(e.message, "error"); }
}
