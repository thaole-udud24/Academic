import { esc } from "../../services/api.js";

/**
 * Clean SVG Donut Chart with legend & center total.
 * items: [{ label, value, color }]
 */
export function DonutChart({ title, subtitle = "", items = [], unit = "" }) {
  const total = items.reduce((s, i) => s + Number(i.value || 0), 0);
  if (!total) {
    return `
      <div class="card chart-card">
        <div class="chart-head"><h3>${esc(title)}</h3>${subtitle ? `<span class="muted">${esc(subtitle)}</span>` : ""}</div>
        <div class="empty-state" style="padding:24px 12px">Chưa có dữ liệu để vẽ biểu đồ.</div>
      </div>`;
  }

  const r = 42;
  const c = 2 * Math.PI * r;
  let offset = 0;
  const segments = items.map((item) => {
    const val = Number(item.value || 0);
    const dash = (val / total) * c;
    const seg = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${item.color}" stroke-width="14"
      stroke-dasharray="${dash} ${c - dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 60 60)">
      <title>${esc(item.label)}: ${val} ${esc(unit)}</title></circle>`;
    offset += dash;
    return seg;
  }).join("");

  const legend = items.map((i) => {
    const pct = Math.round((Number(i.value || 0) / total) * 100);
    return `<div class="legend-row">
      <span class="legend-dot" style="background:${i.color}"></span>
      <span class="legend-label">${esc(i.label)}</span>
      <span class="legend-val"><strong>${i.value}</strong> ${esc(unit)} (${pct}%)</span>
    </div>`;
  }).join("");

  return `
    <div class="card chart-card">
      <div class="chart-head">
        <h3>${esc(title)}</h3>
        ${subtitle ? `<span class="muted">${esc(subtitle)}</span>` : ""}
      </div>
      <div class="donut-wrap">
        <svg width="120" height="120" viewBox="0 0 120 120" class="donut-svg">
          <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--color-surface-subtle)" stroke-width="14" />
          ${segments}
          <text x="60" y="57" text-anchor="middle" class="donut-total">${total}</text>
          <text x="60" y="73" text-anchor="middle" class="donut-unit">${esc(unit || "Tổng")}</text>
        </svg>
        <div class="chart-legend">${legend}</div>
      </div>
    </div>`;
}

/**
 * Clean Horizontal Bar Chart.
 * items: [{ label, value, max, color, displayValue? }]
 */
export function BarChart({ title, subtitle = "", items = [], unit = "" }) {
  if (!items.length) {
    return `
      <div class="card chart-card">
        <div class="chart-head"><h3>${esc(title)}</h3>${subtitle ? `<span class="muted">${esc(subtitle)}</span>` : ""}</div>
        <div class="empty-state" style="padding:24px 12px">Chưa có dữ liệu để vẽ biểu đồ.</div>
      </div>`;
  }
  const maxVal = Math.max(1, ...items.map((i) => Number(i.max || i.value || 0)));
  const bars = items.map((i) => {
    const pct = Math.min(100, Math.round((Number(i.value || 0) / maxVal) * 100));
    return `
      <div class="bar-row" title="${esc(i.label)}: ${esc(i.displayValue ?? i.value)} ${esc(unit)}">
        <div class="bar-meta">
          <span>${esc(i.label)}</span>
          <span><strong>${esc(i.displayValue ?? i.value)}</strong> ${esc(unit)}</span>
        </div>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:${i.color || "var(--color-primary)"}"></div></div>
      </div>`;
  }).join("");

  return `
    <div class="card chart-card">
      <div class="chart-head">
        <h3>${esc(title)}</h3>
        ${subtitle ? `<span class="muted">${esc(subtitle)}</span>` : ""}
      </div>
      <div class="bar-list">${bars}</div>
    </div>`;
}
