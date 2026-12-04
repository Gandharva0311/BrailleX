/* Translation History Management: Search, Filter, Sort, Replay Audio, Download & Delete */
document.addEventListener("DOMContentLoaded", () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("history", "Translation History");

  const searchInput = document.getElementById("hist-search");
  const dirFilter = document.getElementById("hist-direction");
  const typeFilter = document.getElementById("hist-input-type");
  const sortOrder = document.getElementById("hist-sort");
  const tableBody = document.getElementById("hist-table-body");

  async function loadHistory() {
    const params = new URLSearchParams({
      direction: dirFilter.value,
      input_type: typeFilter.value,
      sort: sortOrder.value
    });
    if (searchInput.value.trim()) params.set("search", searchInput.value.trim());

    let items = [];
    if (navigator.onLine) {
      try {
        const res = await window.BrailleAPI.request(`/api/history?${params.toString()}`);
        items = res.items || [];
      } catch (err) {
        window.BrailleApp.toast(err.message, "error");
      }
    } else {
      items = await window.OfflineDB.getOfflineHistory();
    }

    if (!items.length) {
      tableBody.innerHTML = `<tr><td colspan="6">No translation history records found.</td></tr>`;
      return;
    }

    tableBody.innerHTML = items.map((item) => `
      <tr>
        <td><span class="badge">${item.direction === "en_to_braille" ? "EN → Braille" : "Braille → EN"}</span><br><small>${item.input_type || "text"}</small></td>
        <td style="max-width:240px;word-break:break-word;">${escapeHtml(item.original_input)}</td>
        <td style="max-width:240px;word-break:break-word;font-size:1.1rem;">${escapeHtml(item.translated_output)}</td>
        <td><span class="badge ${item.status === "success" ? "badge-success" : "badge-warning"}">${item.status || "saved"}</span></td>
        <td><small>${new Date(item.created_at).toLocaleString()}</small></td>
        <td>
          <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">
            <button type="button" class="btn btn-secondary btn-sm" data-speak="${escapeHtml(item.direction === "braille_to_en" ? item.translated_output : item.original_input)}">Listen</button>
            <button type="button" class="btn btn-secondary btn-sm" data-copy="${escapeHtml(item.translated_output)}">Copy</button>
            <button type="button" class="btn btn-secondary btn-sm" data-dl="${escapeHtml(item.translated_output)}">Download</button>
            ${item.id ? `<button type="button" class="btn btn-danger btn-sm" data-del="${item.id}">Delete</button>` : ""}
          </div>
        </td>
      </tr>
    `).join("");

    tableBody.querySelectorAll("[data-speak]").forEach((b) => b.addEventListener("click", () => window.BrailleApp.speakText(b.getAttribute("data-speak"))));
    tableBody.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", () => window.BrailleApp.copyToClipboard(b.getAttribute("data-copy"))));
    tableBody.querySelectorAll("[data-dl]").forEach((b) => b.addEventListener("click", () => window.BrailleApp.downloadTextFile("translation_record.txt", b.getAttribute("data-dl"))));
    tableBody.querySelectorAll("[data-del]").forEach((b) => {
      b.addEventListener("click", async () => {
        const id = b.getAttribute("data-del");
        await window.BrailleAPI.request(`/api/history/${id}`, { method: "DELETE" });
        window.BrailleApp.toast("Record deleted.", "success");
        loadHistory();
      });
    });
  }

  document.getElementById("btn-hist-filter").addEventListener("click", loadHistory);
  searchInput.addEventListener("input", () => loadHistory());
  dirFilter.addEventListener("change", loadHistory);
  typeFilter.addEventListener("change", loadHistory);
  sortOrder.addEventListener("change", loadHistory);

  document.getElementById("btn-hist-clear").addEventListener("click", async () => {
    if (!confirm("Delete all translation history records?")) return;
    await window.BrailleAPI.request("/api/history", { method: "DELETE" });
    window.BrailleApp.toast("All history cleared.", "success");
    loadHistory();
  });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  loadHistory();
});
