/* Administrator Dashboard: Aggregated Stats, Health, User Management, Logs & Educational Content */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  const user = window.BrailleAPI.getUser();
  if (!user || user.role !== "admin") {
    window.BrailleApp.toast("Administrator privileges required.", "error");
    window.location.href = "/dashboard.html";
    return;
  }
  window.BrailleApp.renderAppShell("admin", "Administrator Console");

  async function loadAdminData() {
    try {
      const [stats, health, usersRes, lessonsRes] = await Promise.all([
        window.BrailleAPI.request("/api/admin/statistics"),
        window.BrailleAPI.request("/api/admin/health"),
        window.BrailleAPI.request("/api/admin/users"),
        window.BrailleAPI.request("/api/admin/lessons")
      ]);

      const t = stats.totals;
      document.getElementById("adm-total-users").textContent = t.total_users;
      document.getElementById("adm-active-users").textContent = t.active_users;
      document.getElementById("adm-total-trans").textContent = t.total_translations;
      document.getElementById("adm-pdf-count").textContent = t.pdf_conversions;
      document.getElementById("adm-image-count").textContent = t.image_processing_count;
      document.getElementById("adm-voice-count").textContent = t.voice_usage_count;

      document.getElementById("adm-health-info").innerHTML = `
        <span class="badge badge-success">Status: ${health.status}</span>
        <span class="badge">Database: ${health.database}</span>
        <span class="badge ${health.tesseract_ocr_binary === "available" ? "badge-success" : "badge-warning"}">Tesseract OCR: ${health.tesseract_ocr_binary}</span>
        <span class="badge badge-success">Braille CV Pipeline: ${health.braille_cv_pipeline}</span>
      `;

      document.getElementById("adm-users-body").innerHTML = usersRes.users.map((u) => `
        <tr>
          <td>${u.id}</td>
          <td><strong>${escapeHtml(u.username)}</strong></td>
          <td>${escapeHtml(u.email)}</td>
          <td><span class="badge">${u.role}</span></td>
          <td><span class="badge ${u.is_active ? "badge-success" : "badge-danger"}">${u.is_active ? "Active" : "Disabled"}</span></td>
          <td>
            <div style="display:flex;gap:0.4rem;">
              <button type="button" class="btn btn-secondary btn-sm" data-toggle-role="${u.id}" data-cur-role="${u.role}">
                Make ${u.role === "admin" ? "User" : "Admin"}
              </button>
              <button type="button" class="btn btn-secondary btn-sm" data-toggle-active="${u.id}" data-cur-active="${u.is_active}">
                ${u.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          </td>
        </tr>
      `).join("");

      document.querySelectorAll("[data-toggle-role]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.getAttribute("data-toggle-role");
          const nextRole = b.getAttribute("data-cur-role") === "admin" ? "user" : "admin";
          await window.BrailleAPI.request(`/api/admin/users/${id}`, {
            method: "PUT",
            body: JSON.stringify({ role: nextRole })
          });
          window.BrailleApp.toast("User role updated.", "success");
          loadAdminData();
        });
      });

      document.querySelectorAll("[data-toggle-active]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.getAttribute("data-toggle-active");
          const cur = b.getAttribute("data-cur-active") === "true";
          try {
            await window.BrailleAPI.request(`/api/admin/users/${id}`, {
              method: "PUT",
              body: JSON.stringify({ is_active: !cur })
            });
            window.BrailleApp.toast("User status updated.", "success");
            loadAdminData();
          } catch (err) {
            window.BrailleApp.toast(err.message, "error");
          }
        });
      });

      document.getElementById("adm-logs-body").innerHTML = (stats.recent_logs || []).map((l) => `
        <tr>
          <td><span class="badge ${l.level === "ERROR" ? "badge-danger" : l.level === "WARNING" ? "badge-warning" : "badge-success"}">${l.level}</span></td>
          <td>${escapeHtml(l.module)}</td>
          <td>${escapeHtml(l.message)}</td>
          <td><small>${new Date(l.created_at).toLocaleString()}</small></td>
        </tr>
      `).join("") || `<tr><td colspan="4">No logs recorded yet.</td></tr>`;

      document.getElementById("adm-lessons-list").innerHTML = lessonsRes.lessons.map((ls) => `
        <li style="margin-bottom:0.4rem;">
          <strong>${escapeHtml(ls.title)}</strong> <span class="badge">${ls.category}</span>
          <span class="badge ${ls.is_published ? "badge-success" : "badge-warning"}">${ls.is_published ? "Published" : "Draft"}</span>
        </li>
      `).join("");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  }

  document.getElementById("adm-new-lesson-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await window.BrailleAPI.request("/api/admin/lessons", {
        method: "POST",
        body: JSON.stringify({
          slug: document.getElementById("adm-lesson-slug").value.trim(),
          title: document.getElementById("adm-lesson-title").value.trim(),
          category: document.getElementById("adm-lesson-category").value,
          description: document.getElementById("adm-lesson-desc").value.trim(),
          content_markdown: document.getElementById("adm-lesson-content").value.trim(),
          is_published: true
        })
      });
      window.BrailleApp.toast("Educational lesson created.", "success");
      e.target.reset();
      loadAdminData();
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  loadAdminData();
});
