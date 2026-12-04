/* Interactive Six-Dot Braille Keyboard & Numeric Braille Keyboard */
document.addEventListener("DOMContentLoaded", async () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("keyboard", "Virtual Six-Dot & Numeric Braille Keyboard");

  const activeDots = new Set();
  let brailleBuffer = "";

  const dotButtons = document.querySelectorAll(".dot-btn[data-dot]");
  const previewCell = document.getElementById("preview-cell");
  const previewDots = document.getElementById("preview-dots");
  const previewMeaning = document.getElementById("preview-meaning");
  const brailleStream = document.getElementById("kb-braille-output");
  const englishStream = document.getElementById("kb-english-output");
  const numPadBox = document.getElementById("numeric-pad-buttons");
  const refGrid = document.getElementById("alphabet-ref-grid");

  async function refreshDotPreview() {
    const dotsArr = Array.from(activeDots).sort((a, b) => a - b);
    dotButtons.forEach((btn) => {
      const d = Number(btn.getAttribute("data-dot"));
      const raised = activeDots.has(d);
      btn.classList.toggle("raised", raised);
      btn.setAttribute("aria-pressed", String(raised));
    });

    if (navigator.onLine) {
      try {
        const res = await window.BrailleAPI.request("/api/keyboard/encode", {
          method: "POST",
          body: JSON.stringify({ dots: dotsArr })
        });
        previewCell.textContent = res.braille;
        previewDots.textContent = dotsArr.length ? `Dots: ${dotsArr.join("-")}` : "No dots raised";
        previewMeaning.textContent = `${res.meaning} (${res.codepoint})`;
        return;
      } catch { /* fallback */ }
    }
    const ch = window.OfflineBraille.dotsToBraille(dotsArr);
    previewCell.textContent = ch;
    previewDots.textContent = dotsArr.length ? `Dots: ${dotsArr.join("-")}` : "No dots raised";
    previewMeaning.textContent = "Offline cell preview";
  }

  async function updateEnglishOutput(saveHistory = false) {
    brailleStream.textContent = brailleBuffer;
    if (!brailleBuffer) {
      englishStream.textContent = "";
      return;
    }
    if (navigator.onLine) {
      try {
        const res = await window.BrailleAPI.request("/api/keyboard/decode", {
          method: "POST",
          body: JSON.stringify({ braille_sequence: brailleBuffer, save_history: saveHistory })
        });
        englishStream.textContent = res.english;
        if (saveHistory) window.BrailleApp.toast("Keyboard output saved to history.", "success");
        return;
      } catch { /* fallback */ }
    }
    englishStream.textContent = window.OfflineBraille.decode(brailleBuffer).text;
  }

  function commitActiveCell() {
    const dotsArr = Array.from(activeDots).sort((a, b) => a - b);
    if (dotsArr.length === 0) return;
    brailleBuffer += window.OfflineBraille.dotsToBraille(dotsArr);
    activeDots.clear();
    refreshDotPreview();
    updateEnglishOutput(false);
  }

  dotButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const d = Number(btn.getAttribute("data-dot"));
      if (activeDots.has(d)) activeDots.delete(d);
      else activeDots.add(d);
      refreshDotPreview();
    });
  });

  document.getElementById("kb-enter-cell").addEventListener("click", commitActiveCell);
  document.getElementById("kb-space").addEventListener("click", () => {
    commitActiveCell();
    brailleBuffer += " ";
    updateEnglishOutput(false);
  });
  document.getElementById("kb-newline").addEventListener("click", () => {
    commitActiveCell();
    brailleBuffer += "\n";
    updateEnglishOutput(false);
  });
  document.getElementById("kb-backspace").addEventListener("click", () => {
    if (activeDots.size > 0) {
      activeDots.clear();
      refreshDotPreview();
      return;
    }
    brailleBuffer = brailleBuffer.slice(0, -1);
    updateEnglishOutput(false);
  });
  document.getElementById("kb-clear").addEventListener("click", () => {
    activeDots.clear();
    brailleBuffer = "";
    refreshDotPreview();
    updateEnglishOutput(false);
  });
  document.getElementById("kb-decode-save").addEventListener("click", () => updateEnglishOutput(true));
  document.getElementById("kb-copy-braille").addEventListener("click", () => window.BrailleApp.copyToClipboard(brailleBuffer));
  document.getElementById("kb-copy-english").addEventListener("click", () => window.BrailleApp.copyToClipboard(englishStream.textContent));
  document.getElementById("kb-speak").addEventListener("click", () => window.BrailleApp.speakText(englishStream.textContent));

  // Keyboard shortcuts: F/D/S -> dots 1/2/3, J/K/L -> dots 4/5/6 (standard Perkins mapping), 1-6 toggle dots, Enter commits, Space adds space
  const KEY_DOT_MAP = { f: 1, d: 2, s: 3, j: 4, k: 5, l: 6, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6 };
  document.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const key = e.key.toLowerCase();
    if (KEY_DOT_MAP[key]) {
      e.preventDefault();
      const d = KEY_DOT_MAP[key];
      if (activeDots.has(d)) activeDots.delete(d);
      else activeDots.add(d);
      refreshDotPreview();
    } else if (e.key === "Enter") {
      e.preventDefault();
      commitActiveCell();
    } else if (e.key === " ") {
      e.preventDefault();
      commitActiveCell();
      brailleBuffer += " ";
      updateEnglishOutput(false);
    } else if (e.key === "Backspace") {
      e.preventDefault();
      document.getElementById("kb-backspace").click();
    }
  });

  // Numeric Braille Keyboard Pad (1-9, 0, Number Indicator ⠼)
  const digits = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"];
  digits.forEach((digit) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "btn btn-secondary";
    const cell = window.OfflineBraille.encode(digit).braille.slice(-1);
    b.innerHTML = `<strong>${digit}</strong> <span style="font-size:1.25rem;">${cell}</span>`;
    b.setAttribute("aria-label", `Insert Braille digit ${digit}`);
    b.addEventListener("click", async () => {
      const autoIndicator = document.getElementById("num-auto-indicator").checked;
      if (autoIndicator && (!brailleBuffer || brailleBuffer.endsWith(" ") || brailleBuffer.endsWith("\n"))) {
        brailleBuffer += "⠼";
      }
      if (navigator.onLine) {
        try {
          const res = await window.BrailleAPI.request("/api/keyboard/numeric", {
            method: "POST",
            body: JSON.stringify({ digit, include_number_indicator: false })
          });
          brailleBuffer += res.cell;
          updateEnglishOutput(false);
          return;
        } catch { /* fallback */ }
      }
      brailleBuffer += cell;
      updateEnglishOutput(false);
    });
    numPadBox.appendChild(b);
  });

  document.getElementById("num-insert-indicator").addEventListener("click", () => {
    brailleBuffer += "⠼";
    updateEnglishOutput(false);
  });
  document.getElementById("num-space").addEventListener("click", () => {
    brailleBuffer += " ";
    updateEnglishOutput(false);
  });
  document.getElementById("num-backspace").addEventListener("click", () => {
    brailleBuffer = brailleBuffer.slice(0, -1);
    updateEnglishOutput(false);
  });
  document.getElementById("num-clear").addEventListener("click", () => {
    brailleBuffer = "";
    updateEnglishOutput(false);
  });

  // Load Alphabet Reference Chart
  try {
    const data = await window.BrailleAPI.request("/api/learning/alphabet");
    refGrid.innerHTML = data.alphabet.map((item) => `
      <button type="button" class="cell-chip" title="Click to insert ${item.lowercase}" data-insert-braille="${item.braille}">
        <span class="braille-lg">${item.braille}</span>
        <strong>${item.character}</strong>
        <small>${item.dots_label}</small>
      </button>
    `).join("");
    refGrid.querySelectorAll("[data-insert-braille]").forEach((chip) => {
      chip.addEventListener("click", () => {
        brailleBuffer += chip.getAttribute("data-insert-braille");
        updateEnglishOutput(false);
      });
    });
  } catch { /* offline fallback */ }

  refreshDotPreview();
});
