import { api, store } from "./services/api.js";
import { showToast } from "./shared/ui/Toast.js";
import { closeModal } from "./shared/ui/Modal.js";
import { renderDashboard } from "./modules/dashboard.js";
import { renderAcademic } from "./modules/academic.js";
import { renderFinance } from "./modules/finance.js";
import { renderNotification } from "./modules/notification.js";
import { renderIntegration } from "./modules/integration.js";
import { renderMailpit } from "./modules/mailpit.js";
import { renderRabbitmq } from "./modules/rabbitmq.js";

const PAGE_LABELS = {
  dashboard: "Tổng quan hệ thống",
  academic: "Đăng ký học phần",
  finance: "Khoản thu học phí",
  notification: "Thông báo",
  integration: "Giám sát tích hợp",
  mailpit: "Mailpit",
  rabbitmq: "RabbitMQ",
};

const ROLE_CONFIG = {
  STUDENT: {
    brand: "Cổng Sinh viên",
    subLabel: "Phân hệ Sinh viên",
    defaultSub: "SV001",
    defaultPage: "dashboard",
    allowedPages: ["dashboard", "academic", "finance", "notification"],
  },
  ACADEMIC_STAFF: {
    brand: "Cổng Đào tạo",
    subLabel: "Phòng Đào tạo",
    defaultSub: "STAFF_ACAD_01",
    defaultPage: "academic",
    allowedPages: ["dashboard", "academic"],
  },
  FINANCE_STAFF: {
    brand: "Cổng Tài chính",
    subLabel: "Phòng Kế hoạch – Tài chính",
    defaultSub: "STAFF_FIN_01",
    defaultPage: "finance",
    allowedPages: ["dashboard", "finance"],
  },
  INTEGRATION_ADMIN: {
    brand: "Quản trị Tích hợp",
    subLabel: "Trung tâm CNTT & Giám sát",
    defaultSub: "ADMIN_01",
    defaultPage: "integration",
    allowedPages: ["dashboard", "integration", "notification", "mailpit", "rabbitmq"],
  },
};

function navigate(page, txId = null) {
  store.page = page;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === page));
  document.getElementById("bc-current").textContent = PAGE_LABELS[page] || page;
  document.getElementById("sidebar").classList.remove("open");

  const root = document.getElementById("app-root");
  const ctx = {
    onNavigate: (p) => navigate(p),
    onInspectTx: (id) => {
      if (store.role !== "INTEGRATION_ADMIN") {
        loginAs("INTEGRATION_ADMIN", "ADMIN_01").then(() => navigate("integration", id));
      } else {
        navigate("integration", id);
      }
    },
  };

  if (page === "dashboard") renderDashboard(root, ctx);
  else if (page === "academic") renderAcademic(root, ctx);
  else if (page === "finance") renderFinance(root);
  else if (page === "notification") renderNotification(root);
  else if (page === "integration") renderIntegration(root, txId);
  else if (page === "mailpit") renderMailpit(root);
  else if (page === "rabbitmq") renderRabbitmq(root);
}

async function loginAs(role, sub) {
  const cfg = ROLE_CONFIG[role];
  const { data } = await api("/api/auth/token", { method: "POST", body: JSON.stringify({ role, sub }) });
  store.token = data.token;
  store.role = data.role;
  store.sub = data.sub;
  document.getElementById("role-select").value = role;
  document.getElementById("sub-input").value = sub;
  document.getElementById("portal-brand-title").textContent = cfg.brand;
  document.getElementById("portal-brand-sub").textContent = `${sub} · ${cfg.subLabel}`;

  // Phân quyền menu theo vai trò
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("hidden", !cfg.allowedPages.includes(btn.dataset.page));
  });
  document.getElementById("nav-group-ops").classList.toggle("hidden", !cfg.allowedPages.includes("integration"));
  document.getElementById("nav-group-infra").classList.toggle("hidden", !cfg.allowedPages.includes("mailpit"));

  showToast(`Đã chuyển sang ${cfg.brand} (${sub})`, "success");
  const targetPage = cfg.allowedPages.includes(store.page) ? store.page : cfg.defaultPage;
  navigate(targetPage);
}

async function refreshHealth() {
  try {
    const { data } = await api("/api/system/health");
    store.health = data;
    // Cập nhật mọi chấm trạng thái của dịch vụ: thanh trạng thái và sơ đồ luồng (sơ đồ có thể vẽ trước khi có kết quả).
    for (const [svc, ok] of Object.entries(data)) {
      document.querySelectorAll(`.status-dot[data-svc="${svc}"]`).forEach((dot) => {
        dot.className = "status-dot " + (ok ? "ok" : "down");
      });
    }
  } catch { /* ignore */ }
}

const THEMES = ["light", "mid", "dark"];

function setTheme(theme) {
  const t = THEMES.includes(theme) ? theme : "light";
  document.documentElement.setAttribute("data-theme", t);
  try { localStorage.setItem("thht_theme", t); } catch { /* ignore */ }
  document.querySelectorAll("#themes button").forEach((b) => b.classList.toggle("on", b.dataset.t === t));
}

// Bindings
document.querySelectorAll(".nav-item").forEach((b) => { b.onclick = () => navigate(b.dataset.page); });
document.getElementById("sidebar-collapse").onclick = () => document.getElementById("sidebar").classList.toggle("collapsed");
document.getElementById("mobile-menu-btn").onclick = () => document.getElementById("sidebar").classList.toggle("open");
document.getElementById("themes").onclick = (e) => {
  const b = e.target.closest("button[data-t]");
  if (b) setTheme(b.dataset.t);
};
document.getElementById("role-select").onchange = (e) => {
  const role = e.target.value;
  const sub = ROLE_CONFIG[role].defaultSub;
  loginAs(role, sub).catch((err) => showToast(err.message, "error"));
};
document.getElementById("sub-input").onkeydown = (e) => {
  if (e.key === "Enter") {
    const role = document.getElementById("role-select").value;
    const sub = e.target.value.trim() || ROLE_CONFIG[role].defaultSub;
    loginAs(role, sub).catch((err) => showToast(err.message, "error"));
  }
};
document.getElementById("modal-close-x").onclick = closeModal;
document.getElementById("modal-backdrop").onclick = (e) => { if (e.target.id === "modal-backdrop") closeModal(); };

setTheme(document.documentElement.getAttribute("data-theme"));
refreshHealth();
setInterval(refreshHealth, 10000);
loginAs("STUDENT", "SV001").catch((e) => showToast("Khởi tạo thất bại: " + e.message, "error"));
