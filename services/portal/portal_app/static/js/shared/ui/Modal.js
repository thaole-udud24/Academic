export function openModal(title, bodyHtml, footerHtml = "") {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = bodyHtml;
  document.getElementById("modal-footer").innerHTML =
    footerHtml || `<button class="btn btn-secondary btn-sm" id="modal-close-default">Đóng</button>`;
  document.getElementById("modal-backdrop").classList.remove("hidden");
  const defBtn = document.getElementById("modal-close-default");
  if (defBtn) defBtn.onclick = closeModal;
}

export function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}
