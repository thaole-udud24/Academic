import { store } from "../../services/api.js";

export function WorkflowDiagram() {
  const h = store.health;
  const dot = (svc) => `<span class="status-dot ${h[svc] ? "ok" : "down"}" data-svc="${svc}"></span>`;

  return `
    <div class="workflow-card">
      <div class="card-header">
        <div>
          <h2>Luồng tích hợp Event-Driven (RabbitMQ + Outbox)</h2>
          <span class="muted">Trạng thái kết nối thời gian thực giữa 4 thành phần</span>
        </div>
        <span class="badge badge-info">AMQP · JSON Schema 2020-12</span>
      </div>
      <div class="workflow-track">
        <div class="wf-step">
          <div class="wf-step-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg>
          </div>
          <div>
            <div class="wf-step-title">${dot("academic")} Academic</div>
            <div class="wf-step-role">Đăng ký · Outbox Relay</div>
          </div>
        </div>

        <div class="wf-connector">
          <span>Registration*</span>
          <span>──▶</span>
        </div>

        <div class="wf-step">
          <div class="wf-step-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
          </div>
          <div>
            <div class="wf-step-title">${dot("integration")} Integration Layer</div>
            <div class="wf-step-role">Validate · Transform · Log</div>
          </div>
        </div>

        <div class="wf-connector">
          <span>TuitionCmd</span>
          <span>──▶</span>
        </div>

        <div class="wf-step">
          <div class="wf-step-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>
          </div>
          <div>
            <div class="wf-step-title">${dot("finance")} Finance</div>
            <div class="wf-step-role">Tính học phí · Khoản thu</div>
          </div>
        </div>

        <div class="wf-connector">
          <span>Receivable*</span>
          <span>──▶</span>
        </div>

        <div class="wf-step">
          <div class="wf-step-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
          </div>
          <div>
            <div class="wf-step-title">${dot("notification")} Notification</div>
            <div class="wf-step-role">Email Sandbox (Mailpit)</div>
          </div>
        </div>
      </div>
    </div>`;
}
