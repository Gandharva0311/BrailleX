/* Central Fetch API Wrapper, Token Management & Offline Sync */
window.BrailleAPI = (function () {
  const TOKEN_KEY = "braillex_token";
  const USER_KEY = "braillex_user";
  const SETTINGS_KEY = "braillex_settings";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function setSession(token, user) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function getUser() {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY) || "null");
    } catch {
      return null;
    }
  }

  function getCachedSettings() {
    try {
      return JSON.parse(localStorage.getItem(SETTINGS_KEY) || "null");
    } catch {
      return null;
    }
  }

  function setCachedSettings(s) {
    if (s) localStorage.setItem(SETTINGS_KEY, JSON.stringify(s));
  }

  async function request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = getToken();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, { ...options, headers });
    const contentType = response.headers.get("content-type") || "";
    let data = null;

    if (contentType.includes("application/json")) {
      data = await response.json();
    } else if (!response.ok) {
      data = { detail: await response.text() };
    }

    if (response.status === 401 && !path.includes("/api/auth/login")) {
      clearSession();
      if (!["/login.html", "/register.html", "/index.html", "/"].includes(window.location.pathname)) {
        window.location.href = "/login.html";
      }
    }

    if (!response.ok) {
      const msg = (data && (data.detail || data.message)) || `Request failed (${response.status})`;
      const err = new Error(msg);
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function downloadWithAuth(url, filename) {
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${getToken()}` }
    });
    if (!res.ok) throw new Error("Download failed.");
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = objUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(objUrl);
  }

  async function syncPendingOfflineTranslations() {
    if (!navigator.onLine || !getToken() || !window.OfflineDB) return 0;
    const pending = await window.OfflineDB.getUnsyncedTranslations();
    let syncedCount = 0;
    for (const item of pending) {
      try {
        if (item.direction === "en_to_braille") {
          await request("/api/translate/english-to-braille", {
            method: "POST",
            body: JSON.stringify({
              text: item.original_input,
              input_type: item.input_type || "text",
              save_history: true
            })
          });
        } else {
          await request("/api/translate/braille-to-english", {
            method: "POST",
            body: JSON.stringify({
              braille: item.original_input,
              input_type: item.input_type || "text",
              save_history: true
            })
          });
        }
        await window.OfflineDB.markSynced(item.local_id);
        syncedCount++;
      } catch {
        break;
      }
    }
    return syncedCount;
  }

  return {
    getToken,
    setSession,
    clearSession,
    getUser,
    getCachedSettings,
    setCachedSettings,
    request,
    downloadWithAuth,
    syncPendingOfflineTranslations
  };
})();
