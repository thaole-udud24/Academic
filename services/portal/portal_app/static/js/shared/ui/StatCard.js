import { esc } from "../../services/api.js";

const SPARK_COLORS = {
  blue: "#3F63B5",
  emerald: "#22C55E",
  sky: "#89AAEA",
  amber: "#f59e0b",
};

export function StatCard({ label, value, meta = "", iconSvg = "", tone = "blue" }) {
  const stroke = SPARK_COLORS[tone] || "#3F63B5";
  return `
    <div class="stat-card">
      <div class="stat-left">
        ${iconSvg ? `<div class="stat-icon ${tone}">${iconSvg}</div>` : `<div class="stat-icon ${tone}"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/></svg></div>`}
        <div>
          <div class="stat-label">${esc(label)}</div>
          <div class="stat-value">${esc(value)}</div>
          ${meta ? `<div class="stat-meta">${esc(meta)}</div>` : ""}
        </div>
      </div>
      <svg class="stat-spark" width="64" height="32" viewBox="0 0 64 32" fill="none">
        <path d="M2 26 C12 24, 18 14, 28 18 C38 22, 46 8, 62 6" stroke="${stroke}" stroke-width="2" stroke-linecap="round" opacity="0.75"/>
      </svg>
    </div>`;
}
