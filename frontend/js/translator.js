/* Two-Way English <-> Braille Translator with Online API + Offline PWA Fallback */
document.addEventListener("DOMContentLoaded", () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("translator", "English ↔ Braille Translator");

  const enInput = document.getElementById("en-input");
  const enBrailleOut = document.getElementById("en-braille-output");
  const enUnsupported = document.getElementById("en-unsupported-box");

  const brInput = document.getElementById("br-input");
  const brEnglishOut = document.getElementById("br-english-output");
  const brUnsupported = document.getElementById("br-unsupported-box");

  async function translateEnToBraille(saveHistory = true) {
    const text = enInput.value;
    if (!text.trim()) {
      window.BrailleApp.toast("Please enter English text to translate.", "warning");
      return;
    }

    let result;
    if (navigator.onLine) {
      try {
        result = await window.BrailleAPI.request("/api/translate/english-to-braille", {
          method: "POST",
          body: JSON.stringify({ text, save_history: saveHistory, input_type: "text" })
        });
      } catch (err) {
        window.BrailleApp.toast(`Backend error (${err.message}); using offline engine.`, "warning");
        result = null;
      }
    }

    if (!result) {
      const off = window.OfflineBraille.encode(text);
      result = {
        braille_output: off.braille,
        unsupported_chars: off.unsupported_chars,
        status: off.status
      };
      if (saveHistory) {
        await window.OfflineDB.saveOfflineTranslation({
          original_input: text,
          translated_output: off.braille,
          direction: "en_to_braille",
          input_type: "text",
          synced: false
        });
      }
      window.BrailleApp.toast("Translated offline & queued for sync.", "info");
    } else if (saveHistory) {
      window.BrailleApp.toast("Translated and saved to history.", "success");
    }

    enBrailleOut.textContent = result.braille_output;
    if (result.unsupported_chars && result.unsupported_chars.length > 0) {
      const list = result.unsupported_chars.map((u) => `'${u.char}' (${u.codepoint})`).join(", ");
      enUnsupported.textContent = `Unsupported symbols preserved in brackets: ${list}`;
      enUnsupported.style.display = "block";
    } else {
      enUnsupported.style.display = "none";
    }
  }

  async function translateBrailleToEn(saveHistory = true) {
    const braille = brInput.value;
    if (!braille.trim()) {
      window.BrailleApp.toast("Please enter Braille characters to translate.", "warning");
      return;
    }

    let result;
    if (navigator.onLine) {
      try {
        result = await window.BrailleAPI.request("/api/translate/braille-to-english", {
          method: "POST",
          body: JSON.stringify({ braille, save_history: saveHistory, input_type: "text" })
        });
      } catch (err) {
        window.BrailleApp.toast(`Backend error (${err.message}); using offline engine.`, "warning");
        result = null;
      }
    }

    if (!result) {
      const off = window.OfflineBraille.decode(braille);
      result = {
        english_output: off.text,
        unsupported_cells: off.unsupported_cells,
        status: off.status
      };
      if (saveHistory) {
        await window.OfflineDB.saveOfflineTranslation({
          original_input: braille,
          translated_output: off.text,
          direction: "braille_to_en",
          input_type: "text",
          synced: false
        });
      }
      window.BrailleApp.toast("Decoded offline & queued for sync.", "info");
    } else if (saveHistory) {
      window.BrailleApp.toast("Decoded and saved to history.", "success");
    }

    brEnglishOut.textContent = result.english_output;
    if (result.unsupported_cells && result.unsupported_cells.length > 0) {
      const list = result.unsupported_cells.map((u) => u.cell).join(" ");
      brUnsupported.textContent = `Unrecognized Braille cells: ${list}`;
      brUnsupported.style.display = "block";
    } else {
      brUnsupported.style.display = "none";
    }
  }

  document.getElementById("btn-en-translate").addEventListener("click", () => translateEnToBraille(false));
  document.getElementById("btn-en-save").addEventListener("click", () => translateEnToBraille(true));
  document.getElementById("btn-en-clear").addEventListener("click", () => {
    enInput.value = "";
    enBrailleOut.textContent = "";
    enUnsupported.style.display = "none";
    enInput.focus();
  });
  document.getElementById("btn-en-copy").addEventListener("click", () => window.BrailleApp.copyToClipboard(enBrailleOut.textContent));
  document.getElementById("btn-en-download").addEventListener("click", () => {
    if (!enBrailleOut.textContent) return window.BrailleApp.toast("Translate text first.", "warning");
    window.BrailleApp.downloadTextFile("braillex_output.txt", enBrailleOut.textContent);
  });
  document.getElementById("btn-en-listen").addEventListener("click", () => window.BrailleApp.speakText(enInput.value));

  document.getElementById("btn-br-translate").addEventListener("click", () => translateBrailleToEn(true));
  document.getElementById("btn-br-clear").addEventListener("click", () => {
    brInput.value = "";
    brEnglishOut.textContent = "";
    brUnsupported.style.display = "none";
    brInput.focus();
  });
  document.getElementById("btn-br-copy").addEventListener("click", () => window.BrailleApp.copyToClipboard(brEnglishOut.textContent));
  document.getElementById("btn-br-download").addEventListener("click", () => {
    if (!brEnglishOut.textContent) return window.BrailleApp.toast("Decode Braille first.", "warning");
    window.BrailleApp.downloadTextFile("braillex_english.txt", brEnglishOut.textContent);
  });
  document.getElementById("btn-br-listen").addEventListener("click", () => window.BrailleApp.speakText(brEnglishOut.textContent));
});
