/* Dashboard Overview & Real-Time Canvas Statistics Chart */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("dashboard", "Dashboard");

  function drawUsageChart(labels, enSeries, brSeries) {
    const canvas = document.getElementById("usage-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const width = canvas.clientWidth || 640;
    const height = 240;
    canvas.width = width;
    canvas.height = height;

    ctx.clearRect(0, 0, width, height);
    const padL = 40, padR = 20, padT = 20, padB = 38;
    const chartW = width - padL - padR;
    const chartH = height - padT - padB;
    const maxVal = Math.max(4, ...enSeries, ...brSeries);

    ctx.strokeStyle = "#cbd5e1";
    ctx.lineWidth = 1;
    ctx.font = "12px sans-serif";
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--text-secondary").trim() || "#475569";

    for (let i = 0; i <= 4; i++) {
      const y = padT + (chartH / 4) * i;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(width - padR, y);
      ctx.stroke();
      const val = Math.round(maxVal - (maxVal / 4) * i);
      ctx.fillText(String(val), 8, y + 4);
    }

    const n = labels.length || 1;
    const groupW = chartW / n;
    const barW = Math.max(8, Math.min(24, groupW * 0.3));

    labels.forEach((lbl, idx) => {
      const gx = padL + idx * groupW + groupW * 0.2;
      const h1 = (enSeries[idx] / maxVal) * chartH;
      const h2 = (brSeries[idx] / maxVal) * chartH;

      ctx.fillStyle = "#1d4ed8";
      ctx.fillRect(gx, padT + chartH - h1, barW, h1);

      ctx.fillStyle = "#0284c7";
      ctx.fillRect(gx + barW + 4, padT + chartH - h2, barW, h2);

      ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--text-secondary").trim() || "#475569";
      ctx.fillText(lbl.slice(5), gx, height - 12);
    });
  }

  try {
    const [overview, stats] = await Promise.all([
      window.BrailleAPI.request("/api/dashboard/overview"),
      window.BrailleAPI.request("/api/dashboard/statistics?days=7")
    ]);

    const user = overview.user;
    document.getElementById("welcome-heading").textContent = `Welcome, ${user.full_name || user.username}`;
    document.getElementById("profile-summary").textContent = `${user.email} · Role: ${user.role.toUpperCase()}`;

    const m = overview.metrics;
    document.getElementById("stat-total-translations").textContent = m.total_translations;
    document.getElementById("stat-en-braille").textContent = m.en_to_braille;
    document.getElementById("stat-braille-en").textContent = m.braille_to_en;
    document.getElementById("stat-docs").textContent = m.documents_processed;
    document.getElementById("stat-voice").textContent = m.voice_interactions;
    document.getElementById("stat-lessons").textContent = m.lessons_completed;

    const histEl = document.getElementById("recent-translations-list");
    if (overview.recent_translations.length === 0) {
      histEl.innerHTML = `<p class="text-muted">No translations yet. Try the Text Translator to get started.</p>`;
    } else {
      histEl.innerHTML = overview.recent_translations.map((t) => `
        <div style="padding:0.65rem 0;border-bottom:1px solid var(--border-subtle);">
          <div style="display:flex;justify-content:space-between;gap:0.5rem;">
            <span class="badge">${t.direction === "en_to_braille" ? "EN → Braille" : "Braille → EN"}</span>
            <small>${new Date(t.created_at).toLocaleString()}</small>
          </div>
          <div style="margin-top:0.35rem;font-weight:600;">${escapeHtml(t.original_input)}</div>
          <div style="margin-top:0.2rem;color:var(--brand-primary);font-size:1.1rem;">${escapeHtml(t.translated_output)}</div>
        </div>
      `).join("");
    }

    const actEl = document.getElementById("recent-activities-list");
    if (overview.recent_activities.length === 0) {
      actEl.innerHTML = `<p>No recent activities recorded yet.</p>`;
    } else {
      actEl.innerHTML = overview.recent_activities.map((a) => `
        <div style="padding:0.55rem 0;border-bottom:1px solid var(--border-subtle);">
          <strong>${escapeHtml(a.title)}</strong>
          <div style="font-size:0.86rem;color:var(--text-secondary);">${escapeHtml(a.preview)}</div>
          <small>${new Date(a.timestamp).toLocaleString()}</small>
        </div>
      `).join("");
    }

    drawUsageChart(stats.labels, stats.en_to_braille_series, stats.braille_to_en_series);
    window.addEventListener("resize", () => drawUsageChart(stats.labels, stats.en_to_braille_series, stats.braille_to_en_series));
  } catch (err) {
    window.BrailleApp.toast(err.message || "Could not load dashboard metrics.", "error");
  }

  function escapeHtml(str) {
    return String(str || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }
});
