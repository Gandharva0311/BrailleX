/* Persistent Accessibility, Speech, Offline & Account Settings */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("settings", "Accessibility & Account Settings");

  const themeSel = document.getElementById("set-theme");
  const fontSlider = document.getElementById("set-font-size");
  const fontVal = document.getElementById("set-font-val");
  const langSel = document.getElementById("set-language");
  const rateSlider = document.getElementById("set-speech-rate");
  const volSlider = document.getElementById("set-speech-vol");
  const voiceChk = document.getElementById("set-voice-enabled");
  const autoSpeechChk = document.getElementById("set-auto-speech");
  const kbLayoutSel = document.getElementById("set-kb-layout");
  const kbShortChk = document.getElementById("set-kb-shortcuts");
  const offlineSyncChk = document.getElementById("set-offline-sync");
  const notifChk = document.getElementById("set-notifications");
  const offlineStatusText = document.getElementById("set-offline-status-text");

  fontSlider.addEventListener("input", () => { fontVal.textContent = `${fontSlider.value}px`; });

  offlineStatusText.textContent = navigator.onLine
    ? "Online — Preferences & translations sync automatically with SQLite backend."
    : "Offline Mode — Core Grade 1 translation & keyboard remain functional via PWA + IndexedDB.";

  try {
    const [setRes, meRes] = await Promise.all([
      window.BrailleAPI.request("/api/settings"),
      window.BrailleAPI.request("/api/auth/me")
    ]);
    const s = setRes.settings;
    themeSel.value = s.theme;
    fontSlider.value = s.font_size;
    fontVal.textContent = `${s.font_size}px`;
    langSel.value = s.language;
    rateSlider.value = s.speech_rate;
    volSlider.value = s.speech_volume;
    voiceChk.checked = s.voice_enabled;
    autoSpeechChk.checked = s.auto_speech;
    kbLayoutSel.value = s.keyboard_layout;
    kbShortChk.checked = s.keyboard_shortcuts_enabled;
    offlineSyncChk.checked = s.offline_sync_enabled;
    notifChk.checked = s.notifications_enabled;

    const p = meRes.user.profile || {};
    document.getElementById("prof-fullname").value = p.full_name || "";
    document.getElementById("prof-needs").value = p.accessibility_needs || "";
    document.getElementById("prof-bio").value = p.bio || "";
  } catch (err) {
    window.BrailleApp.toast(err.message, "error");
  }

  document.getElementById("settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      theme: themeSel.value,
      font_size: Number(fontSlider.value),
      language: langSel.value,
      speech_rate: Number(rateSlider.value),
      speech_volume: Number(volSlider.value),
      voice_enabled: voiceChk.checked,
      auto_speech: autoSpeechChk.checked,
      keyboard_layout: kbLayoutSel.value,
      keyboard_shortcuts_enabled: kbShortChk.checked,
      offline_sync_enabled: offlineSyncChk.checked,
      notifications_enabled: notifChk.checked
    };
    try {
      const res = await window.BrailleAPI.request("/api/settings", {
        method: "PUT",
        body: JSON.stringify(payload)
      });
      window.BrailleApp.applyAccessibilitySettings(res.settings);
      window.BrailleApp.toast("Settings saved successfully.", "success");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  document.getElementById("profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await window.BrailleAPI.request("/api/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: document.getElementById("prof-fullname").value,
          accessibility_needs: document.getElementById("prof-needs").value,
          bio: document.getElementById("prof-bio").value
        })
      });
      window.BrailleAPI.setSession(null, res.user);
      window.BrailleApp.toast("Profile updated.", "success");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });
});
