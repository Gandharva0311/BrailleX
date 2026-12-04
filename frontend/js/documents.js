/* Document Library: Upload, View Preview, Rename, Download & Delete */
document.addEventListener("DOMContentLoaded", () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("documents", "Document Library");

  const fileInput = document.getElementById("doc-file-input");
  const uploadBtn = document.getElementById("doc-upload-btn");
  const tableBody = document.getElementById("doc-table-body");
  const previewCard = document.getElementById("doc-preview-card");
  const previewTitle = document.getElementById("doc-preview-title");
  const previewOrig = document.getElementById("doc-preview-original");
  const previewConv = document.getElementById("doc-preview-converted");

  async function loadDocuments() {
    try {
      const res = await window.BrailleAPI.request("/api/documents");
      const docs = res.documents || [];
      if (!docs.length) {
        tableBody.innerHTML = `<tr><td colspan="6">No documents uploaded yet. Upload a TXT, BRF, or PDF file above.</td></tr>`;
        return;
      }
      tableBody.innerHTML = docs.map((d) => `
        <tr>
          <td><strong>${escapeHtml(d.display_name)}</strong></td>
          <td><span class="badge">${d.file_type.toUpperCase()}</span></td>
          <td>${(d.file_size / 1024).toFixed(1)} KB</td>
          <td><span class="badge ${d.status === "completed" ? "badge-success" : "badge-warning"}">${d.status}</span></td>
          <td><small>${new Date(d.created_at).toLocaleString()}</small></td>
          <td>
            <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">
              <button type="button" class="btn btn-secondary btn-sm" data-view-doc="${d.id}">View</button>
              <button type="button" class="btn btn-secondary btn-sm" data-rename-doc="${d.id}" data-cur-name="${escapeHtml(d.display_name)}">Rename</button>
              ${d.has_converted ? `<button type="button" class="btn btn-primary btn-sm" data-dl-conv="${d.id}" data-fname="${escapeHtml(d.display_name)}">Download Converted</button>` : ""}
              <button type="button" class="btn btn-secondary btn-sm" data-dl-orig="${d.id}" data-fname="${escapeHtml(d.display_name)}">Original</button>
              <button type="button" class="btn btn-danger btn-sm" data-del-doc="${d.id}">Delete</button>
            </div>
          </td>
        </tr>
      `).join("");

      tableBody.querySelectorAll("[data-view-doc]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.getAttribute("data-view-doc");
          const data = await window.BrailleAPI.request(`/api/documents/${id}`);
          previewTitle.textContent = data.document.display_name;
          previewOrig.textContent = data.original_preview || "(Empty)";
          previewConv.textContent = data.converted_preview || "(Not converted)";
          previewCard.style.display = "block";
        });
      });

      tableBody.querySelectorAll("[data-rename-doc]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.getAttribute("data-rename-doc");
          const cur = b.getAttribute("data-cur-name");
          const nextName = prompt("Enter new document display name:", cur);
          if (!nextName || !nextName.trim()) return;
          await window.BrailleAPI.request(`/api/documents/${id}`, {
            method: "PATCH",
            body: JSON.stringify({ display_name: nextName.trim() })
          });
          window.BrailleApp.toast("Document renamed.", "success");
          loadDocuments();
        });
      });

      tableBody.querySelectorAll("[data-dl-conv]").forEach((b) => {
        b.addEventListener("click", () => {
          const id = b.getAttribute("data-dl-conv");
          const name = b.getAttribute("data-fname");
          window.BrailleAPI.downloadWithAuth(`/api/documents/${id}/download?kind=converted`, `converted_${name}`);
        });
      });

      tableBody.querySelectorAll("[data-dl-orig]").forEach((b) => {
        b.addEventListener("click", () => {
          const id = b.getAttribute("data-dl-orig");
          const name = b.getAttribute("data-fname");
          window.BrailleAPI.downloadWithAuth(`/api/documents/${id}/download?kind=original`, name);
        });
      });

      tableBody.querySelectorAll("[data-del-doc]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.getAttribute("data-del-doc");
          if (!confirm("Delete this document permanently?")) return;
          await window.BrailleAPI.request(`/api/documents/${id}`, { method: "DELETE" });
          window.BrailleApp.toast("Document deleted.", "success");
          loadDocuments();
        });
      });
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  }

  uploadBtn.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) return window.BrailleApp.toast("Select a PDF, TXT, or BRF file.", "warning");
    const fd = new FormData();
    fd.append("file", file);
    uploadBtn.disabled = true;
    uploadBtn.textContent = "Uploading...";
    try {
      await window.BrailleAPI.request("/api/documents/upload?auto_convert=true", {
        method: "POST",
        body: fd
      });
      window.BrailleApp.toast("Document uploaded and converted!", "success");
      fileInput.value = "";
      loadDocuments();
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    } finally {
      uploadBtn.disabled = false;
      uploadBtn.textContent = "Upload & Convert";
    }
  });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  loadDocuments();
});
