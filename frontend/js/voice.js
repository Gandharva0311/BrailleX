/* BrailleX Voice Assistant: Speech Recognition, Voice Commands, Offline TTS & Speech Controls */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("voice", "BrailleX Voice Assistant");

  const cmdInput = document.getElementById("voice-command-input");
  const contextInput = document.getElementById("voice-context-input");
  const outputDisplay = document.getElementById("voice-output-display");
  const spokenStatus = document.getElementById("voice-spoken-status");
  const micStatus = document.getElementById("mic-permission-status");
  const historyList = document.getElementById("voice-history-list");

  const voiceToggle = document.getElementById("voice-enabled-toggle");
  const muteToggle = document.getElementById("voice-mute-toggle");
  const volSlider = document.getElementById("voice-volume");
  const rateSlider = document.getElementById("voice-rate");

  let lastSpokenText = "";
  let speechMuted = false;

  const cached = window.BrailleAPI.getCachedSettings();
  if (cached) {
    voiceToggle.checked = cached.voice_enabled !== false;
    volSlider.value = cached.speech_volume ?? 1.0;
    rateSlider.value = cached.speech_rate ?? 1.0;
  }

  function speakResponse(text) {
    lastSpokenText = text;
    if (!voiceToggle.checked || speechMuted) return;
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.rate = Number(rateSlider.value);
      u.volume = Number(volSlider.value);
      window.speechSynthesis.speak(u);
    }
  }

  async function loadVoiceHistory() {
    try {
      const res = await window.BrailleAPI.request("/api/voice/history");
      if (!res.items.length) {
        historyList.innerHTML = "<p>No voice interactions recorded yet.</p>";
        return;
      }
      historyList.innerHTML = res.items.slice(0, 10).map((item) => `
        <div style="padding:0.55rem 0;border-bottom:1px solid var(--border-subtle);">
          <span class="badge">${item.mode}</span>
          <strong>${escapeHtml(item.spoken_text)}</strong>
          <div style="font-size:0.88rem;color:var(--text-secondary);">${escapeHtml(item.response_text)}</div>
          <small>${new Date(item.created_at).toLocaleString()}</small>
        </div>
      `).join("");
    } catch { /* ignore */ }
  }

  async function runCommand(cmdText) {
    if (!cmdText.trim()) return window.BrailleApp.toast("Speak or enter a command first.", "warning");
    try {
      const res = await window.BrailleAPI.request("/api/voice/command", {
        method: "POST",
        body: JSON.stringify({
          command_text: cmdText,
          context_text: contextInput.value,
          previous_translation: outputDisplay.textContent
        })
      });

      spokenStatus.textContent = res.spoken_response || res.message;
      if (res.action === "clear_text") {
        contextInput.value = "";
        outputDisplay.textContent = "";
      } else if (res.output_text) {
        outputDisplay.textContent = res.output_text;
      } else if (res.result_text) {
        outputDisplay.textContent = res.result_text;
      }

      speakResponse(res.spoken_response || res.message);

      if (res.action === "navigate" && res.target_url) {
        setTimeout(() => { window.location.href = res.target_url; }, 900);
      }
      loadVoiceHistory();
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  }

  document.getElementById("btn-run-voice-cmd").addEventListener("click", () => runCommand(cmdInput.value));

  document.querySelectorAll("[data-sample-cmd]").forEach((btn) => {
    btn.addEventListener("click", () => {
      cmdInput.value = btn.getAttribute("data-sample-cmd");
      runCommand(cmdInput.value);
    });
  });

  // Microphone (Web Speech API)
  const micBtn = document.getElementById("btn-start-mic");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    micStatus.textContent = "Browser Web Speech API is not supported here. Use manual command input or upload a WAV file below.";
    micBtn.disabled = true;
  } else {
    const rec = new SpeechRecognition();
    rec.lang = "en-US";
    rec.interimResults = false;

    micBtn.addEventListener("click", () => {
      try {
        micStatus.textContent = "Listening... speak a BrailleX command.";
        rec.start();
      } catch { /* already started */ }
    });
    rec.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      cmdInput.value = transcript;
      micStatus.textContent = `Heard: "${transcript}"`;
      runCommand(transcript);
    };
    rec.onerror = (e) => {
      micStatus.textContent = `Microphone error (${e.error}). Check browser permissions or use text input.`;
    };
  }

  // Offline audio file transcription upload
  document.getElementById("btn-upload-audio").addEventListener("click", async () => {
    const f = document.getElementById("voice-audio-file").files[0];
    if (!f) return window.BrailleApp.toast("Choose a WAV audio file first.", "warning");
    const fd = new FormData();
    fd.append("file", f);
    try {
      const res = await window.BrailleAPI.request("/api/voice/transcribe", { method: "POST", body: fd });
      micStatus.textContent = res.message;
      if (res.transcript) {
        cmdInput.value = res.transcript;
        runCommand(res.transcript);
      } else {
        window.BrailleApp.toast(res.message, "warning");
      }
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  // Offline Server TTS (pyttsx3 WAV) + Browser Speech Controls
  document.getElementById("btn-tts-play").addEventListener("click", () => {
    const target = contextInput.value.trim() || outputDisplay.textContent.trim() || lastSpokenText;
    if (!target) return window.BrailleApp.toast("Enter or translate text first.", "warning");
    speakResponse(target);
  });

  document.getElementById("btn-tts-offline-wav").addEventListener("click", async () => {
    const target = contextInput.value.trim() || outputDisplay.textContent.trim();
    if (!target) return window.BrailleApp.toast("Enter English text to synthesize.", "warning");
    try {
      const res = await window.BrailleAPI.request("/api/voice/tts", {
        method: "POST",
        body: JSON.stringify({
          text: target,
          rate: Number(rateSlider.value),
          volume: Number(volSlider.value)
        })
      });
      if (res.available && res.audio_url) {
        const audioRes = await fetch(res.audio_url, {
          headers: { Authorization: `Bearer ${window.BrailleAPI.getToken()}` }
        });
        const blob = await audioRes.blob();
        const player = document.getElementById("offline-audio-player");
        player.src = URL.createObjectURL(blob);
        player.style.display = "block";
        player.play();
        window.BrailleApp.toast("Offline pyttsx3 WAV generated.", "success");
      } else {
        window.BrailleApp.toast("Server TTS unavailable; using browser speech.", "info");
        speakResponse(target);
      }
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  document.getElementById("btn-tts-repeat").addEventListener("click", () => {
    if (lastSpokenText) speakResponse(lastSpokenText);
  });
  document.getElementById("btn-tts-pause").addEventListener("click", () => {
    if ("speechSynthesis" in window) window.speechSynthesis.pause();
  });
  document.getElementById("btn-tts-resume").addEventListener("click", () => {
    if ("speechSynthesis" in window) window.speechSynthesis.resume();
  });
  document.getElementById("btn-tts-stop").addEventListener("click", () => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  });
  muteToggle.addEventListener("click", () => {
    speechMuted = !speechMuted;
    muteToggle.textContent = speechMuted ? "Unmute" : "Mute";
    if (speechMuted && "speechSynthesis" in window) window.speechSynthesis.cancel();
  });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  loadVoiceHistory();
});
