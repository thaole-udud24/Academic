import { esc } from "../../services/api.js";

export function EmptyState({ title = "Không có dữ liệu", description = "", actionHtml = "" }) {
  return `
    <div class="empty-state">
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity:0.45">
        <rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18"/>
      </svg>
      <div style="font-weight:600;color:var(--color-text-secondary)">${esc(title)}</div>
      ${description ? `<div class="muted">${esc(description)}</div>` : ""}
      ${actionHtml}
    </div>`;
}

export function ErrorState(message) {
  return `<div class="error-state">${esc(message)}</div>`;
}

export function LoadingSkeleton(rows = 3) {
  return Array.from({ length: rows }, () => `<div class="skeleton"></div>`).join("");
}
