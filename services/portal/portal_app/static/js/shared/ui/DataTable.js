import { esc } from "../../services/api.js";
import { EmptyState } from "./EmptyState.js";

export function renderDataTable(container, { columns, rows, page = 1, pageSize = 10, onPageChange, onRowClick, emptyTitle = "Không có dữ liệu", emptyDesc = "" }) {
  const el = typeof container === "string" ? document.getElementById(container) : container;
  if (!rows.length) {
    el.innerHTML = EmptyState({ title: emptyTitle, description: emptyDesc });
    return;
  }
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const start = (safePage - 1) * pageSize;
  const slice = rows.slice(start, start + pageSize);

  const thead = `<thead><tr>${columns.map((c) => `<th>${esc(c.label)}</th>`).join("")}</tr></thead>`;
  const tbody = `<tbody>${slice.map((row, idx) => {
    const cls = onRowClick ? 'class="clickable"' : "";
    const attr = onRowClick ? `data-row-idx="${start + idx}"` : "";
    return `<tr ${cls} ${attr}>${columns.map((c) => `<td>${c.render(row)}</td>`).join("")}</tr>`;
  }).join("")}</tbody>`;

  const pagination = totalPages > 1 || rows.length > pageSize
    ? `<div class="pagination">
         <span>Hiển thị ${start + 1}–${Math.min(start + pageSize, rows.length)} / ${rows.length} bản ghi</span>
         <div class="toolbar-group">
           <button class="btn btn-secondary btn-xs" ${safePage <= 1 ? "disabled" : ""} data-pg="${safePage - 1}">Trước</button>
           <span>Trang ${safePage}/${totalPages}</span>
           <button class="btn btn-secondary btn-xs" ${safePage >= totalPages ? "disabled" : ""} data-pg="${safePage + 1}">Sau</button>
         </div>
       </div>`
    : `<div class="pagination"><span>Tổng cộng: ${rows.length} bản ghi</span></div>`;

  el.innerHTML = `<div class="table-wrap"><table>${thead}${tbody}</table></div>${pagination}`;

  if (onRowClick) {
    el.querySelectorAll("tr[data-row-idx]").forEach((tr) => {
      tr.addEventListener("click", (e) => {
        if (e.target.closest("button, input, a")) return;
        onRowClick(rows[Number(tr.dataset.rowIdx)]);
      });
    });
  }
  if (onPageChange) {
    el.querySelectorAll("button[data-pg]").forEach((btn) => {
      btn.addEventListener("click", () => onPageChange(Number(btn.dataset.pg)));
    });
  }
}
