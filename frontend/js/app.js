/* Shared Application Shell, Accessibility Controls, Notifications, TTS & Sidebar */
window.BrailleApp = (function () {
  const SIDEBAR_ITEMS = [
    { href: "/dashboard.html", label: "Dashboard", key: "dashboard" },
    { href: "/translator.html", label: "Text Translator", key: "translator" },
    { href: "/keyboard.html", label: "Braille Keyboard", key: "keyboard" },
    { href: "/pdf_converter.html", label: "PDF Converter", key: "pdf" },
    { href: "/image_recognition.html", label: "Image Recognition", key: "image" },
    { href: "/voice_assistant.html", label: "Voice Assistant", key: "voice" },
    { href: "/learning.html", label: "Braille Learning", key: "learning" },
    { href: "/history.html", label: "Translation History", key: "history" },
    { href: "/documents.html", label: "Document Library", key: "documents" },
    { href: "/settings.html", label: "Settings", key: "settings" },
    { href: "/index.html#help-section", label: "Help and Support", key: "help" }
  ];

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/service-worker.js").catch(() => {});
    }
  }

  function ensureToastHost() {
    let host = document.getElementById("toast-container");
    if (!host) {
      host = document.createElement("div");
      host.id = "toast-container";
      host.className = "toast-container";
      host.setAttribute("aria-live", "polite");
      host.setAttribute("aria-atomic", "true");
      document.body.appendChild(host);
    }
    return host;
  }

  function toast(message, type = "info") {
    const host = ensureToastHost();
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.setAttribute("role", "status");
    el.textContent = message;
    host.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function applyAccessibilitySettings(s) {
    if (!s) return;
    document.documentElement.setAttribute("data-theme", s.theme || "light");
    const fontSize = Math.max(12, Math.min(28, Number(s.font_size || 16)));
    document.documentElement.style.setProperty("--font-base", `${fontSize}px`);
    window.BrailleAPI.setCachedSettings(s);
  }

  async function loadAndApplySettings() {
    const cached = window.BrailleAPI.getCachedSettings();
    if (cached) applyAccessibilitySettings(cached);

    if (window.BrailleAPI.getToken() && navigator.onLine) {
      try {
        const data = await window.BrailleAPI.request("/api/settings");
        if (data && data.settings) applyAccessibilitySettings(data.settings);
      } catch { /* fallback to cached */ }
    }
  }

  function speakText(text, customOpts = {}) {
    const clean = (text || "").trim();
    if (!clean) {
      toast("Nothing to read aloud.", "warning");
      return;
    }
    const s = window.BrailleAPI.getCachedSettings() || {};
    if (s.voice_enabled === false) {
      toast("Voice output is currently disabled in Settings.", "warning");
      return;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      utter.rate = Number(customOpts.rate || s.speech_rate || 1.0);
      utter.volume = Number(customOpts.volume ?? s.speech_volume ?? 1.0);
      window.speechSynthesis.speak(utter);
    } else {
      toast("Browser speech synthesis not available.", "warning");
    }
  }

  function requireAuth() {
    if (!window.BrailleAPI.getToken()) {
      window.location.href = "/login.html";
      return false;
    }
    return true;
  }

  function renderAppShell(activeKey, pageTitle) {
    const shell = document.getElementById("app-shell");
    if (!shell) return;
    const user = window.BrailleAPI.getUser();
    const isAdmin = user && user.role === "admin";

    const sidebar = document.createElement("aside");
    sidebar.className = "sidebar";
    sidebar.id = "app-sidebar";
    sidebar.setAttribute("aria-label", "Main Navigation");

    const navHtml = SIDEBAR_ITEMS.map((item) => {
      const cls = item.key === activeKey ? "active" : "";
      return `<li><a href="${item.href}" class="${cls}" ${cls ? 'aria-current="page"' : ""}>${item.label}</a></li>`;
    }).join("");

    const adminLink = isAdmin
      ? `<li><a href="/admin.html" class="${activeKey === "admin" ? "active" : ""}">Admin Console</a></li>`
      : "";

    sidebar.innerHTML = `
      <div class="sidebar-brand">
        <img src="/assets/logo.svg" alt="BrailleX logo">
        <span>BrailleX</span>
      </div>
      <ul class="sidebar-nav">
        ${navHtml}
        ${adminLink}
        <li style="margin-top:auto;padding-top:0.75rem;border-top:1px solid rgba(255,255,255,0.1)">
          <button type="button" id="sidebar-logout-btn">Logout</button>
        </li>
      </ul>
    `;

    const mainArea = document.createElement("div");
    mainArea.className = "main-area";
    const existingMain = document.getElementById("page-main-content");

    const topbar = document.createElement("header");
    topbar.className = "topbar";
    topbar.innerHTML = `
      <div class="topbar-left">
        <button type="button" class="mobile-menu-btn" id="mobile-menu-toggle" aria-expanded="false" aria-controls="app-sidebar">Menu</button>
        <h1 style="margin:0;font-size:1.25rem;">${pageTitle}</h1>
      </div>
      <div class="topbar-right">
        <span id="connectivity-badge" class="badge ${navigator.onLine ? "badge-success" : "badge-warning"}">${navigator.onLine ? "Online" : "Offline Mode"}</span>
        <button type="button" class="btn btn-secondary btn-sm" id="quick-theme-btn" aria-label="Cycle theme (Light, Dark, High Contrast)">Theme</button>
        <button type="button" class="btn btn-secondary btn-sm" id="quick-font-inc" aria-label="Increase font size">A+</button>
        <button type="button" class="btn btn-secondary btn-sm" id="quick-font-dec" aria-label="Decrease font size">A-</button>
        <span class="badge" id="topbar-user-badge">${user ? user.username : "Guest"}</span>
      </div>
    `;

    mainArea.appendChild(topbar);
    if (existingMain) {
      mainArea.appendChild(existingMain);
    }

    shell.prepend(sidebar);
    shell.appendChild(mainArea);

    // Event wiring
    document.getElementById("mobile-menu-toggle").addEventListener("click", () => {
      const open = sidebar.classList.toggle("open");
      document.getElementById("mobile-menu-toggle").setAttribute("aria-expanded", String(open));
    });

    document.getElementById("sidebar-logout-btn").addEventListener("click", async () => {
      try {
        if (navigator.onLine && window.BrailleAPI.getToken()) {
          await window.BrailleAPI.request("/api/auth/logout", { method: "POST" });
        }
      } catch { /* ignore */ }
      window.BrailleAPI.clearSession();
      window.location.href = "/login.html";
    });

    document.getElementById("quick-theme-btn").addEventListener("click", async () => {
      const order = ["light", "dark", "high-contrast"];
      const current = document.documentElement.getAttribute("data-theme") || "light";
      const next = order[(order.indexOf(current) + 1) % order.length];
      const cached = window.BrailleAPI.getCachedSettings() || { font_size: 16 };
      cached.theme = next;
      applyAccessibilitySettings(cached);
      toast(`Theme switched to ${next}.`);
      if (window.BrailleAPI.getToken() && navigator.onLine) {
        window.BrailleAPI.request("/api/settings", { method: "PUT", body: JSON.stringify({ theme: next }) }).catch(() => {});
      }
    });

    async function adjustFont(delta) {
      const cached = window.BrailleAPI.getCachedSettings() || { theme: "light", font_size: 16 };
      const nextSize = Math.max(12, Math.min(28, Number(cached.font_size || 16) + delta));
      cached.font_size = nextSize;
      applyAccessibilitySettings(cached);
      if (window.BrailleAPI.getToken() && navigator.onLine) {
        window.BrailleAPI.request("/api/settings", { method: "PUT", body: JSON.stringify({ font_size: nextSize }) }).catch(() => {});
      }
    }
    document.getElementById("quick-font-inc").addEventListener("click", () => adjustFont(2));
    document.getElementById("quick-font-dec").addEventListener("click", () => adjustFont(-2));

    function updateNetBadge() {
      const badge = document.getElementById("connectivity-badge");
      if (!badge) return;
      if (navigator.onLine) {
        badge.textContent = "Online";
        badge.className = "badge badge-success";
        window.BrailleAPI.syncPendingOfflineTranslations().then((n) => {
          if (n > 0) toast(`Synced ${n} offline translation(s) to your account.`, "success");
        });
      } else {
        badge.textContent = "Offline Mode";
        badge.className = "badge badge-warning";
      }
    }
    window.addEventListener("online", updateNetBadge);
    window.addEventListener("offline", updateNetBadge);
  }

  function downloadTextFile(filename, content) {
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function copyToClipboard(text) {
    if (!text) {
      toast("Nothing to copy.", "warning");
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      toast("Copied to clipboard.", "success");
    } catch {
      toast("Clipboard permission denied.", "error");
    }
  }

  registerServiceWorker();
  loadAndApplySettings();

  return {
    toast,
    speakText,
    requireAuth,
    renderAppShell,
    applyAccessibilitySettings,
    loadAndApplySettings,
    downloadTextFile,
    copyToClipboard
  };
})();
