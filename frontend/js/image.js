/* Image Recognition & OCR: Printed English OCR + Dedicated Braille Dot Matrix Pipeline */
document.addEventListener("DOMContentLoaded", () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("image", "Image Recognition & OCR");

  const fileInput = document.getElementById("img-file-input");
  const previewImg = document.getElementById("img-preview");
  const runOcrBtn = document.getElementById("btn-run-ocr");
  const runBrailleBtn = document.getElementById("btn-run-braille-cv");
  const statusBanner = document.getElementById("img-status-banner");

  const recognizedBrailleBox = document.getElementById("img-braille-output");
  const recognizedEnglishBox = document.getElementById("img-english-output");
  const confidenceBadge = document.getElementById("img-confidence-badge");
  const cellsEditor = document.getElementById("img-cells-editor");

  let detectedCells = [];

  fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      previewImg.src = e.target.result;
      previewImg.style.display = "block";
    };
    reader.readAsDataURL(file);
  });

  function buildFormData() {
    const file = fileInput.files[0];
    if (!file) {
      window.BrailleApp.toast("Please upload a JPG, JPEG, PNG, or TIFF image.", "warning");
      return null;
    }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("rotate_deg", document.getElementById("img-rotate").value);
    fd.append("denoise", document.getElementById("img-denoise").checked);
    fd.append("threshold", document.getElementById("img-threshold").checked);
    const cx = document.getElementById("crop-x").value;
    const cy = document.getElementById("crop-y").value;
    const cw = document.getElementById("crop-w").value;
    const ch = document.getElementById("crop-h").value;
    if (cx !== "" && cy !== "" && cw !== "" && ch !== "") {
      fd.append("crop_x", cx);
      fd.append("crop_y", cy);
      fd.append("crop_w", cw);
      fd.append("crop_h", ch);
    }
    return fd;
  }

  runOcrBtn.addEventListener("click", async () => {
    const fd = buildFormData();
    if (!fd) return;
    runOcrBtn.disabled = true;
    runOcrBtn.textContent = "Running OCR...";
    cellsEditor.innerHTML = "";
    try {
      const res = await window.BrailleAPI.request("/api/image/english-ocr", {
        method: "POST",
        body: fd
      });
      statusBanner.textContent = res.message || "OCR complete.";
      statusBanner.style.display = "block";
      confidenceBadge.textContent = `Confidence: ${res.confidence || 0}%`;
      recognizedEnglishBox.value = res.extracted_text || "";
      recognizedBrailleBox.textContent = res.braille_output || "";
      window.BrailleApp.toast(res.ocr_available ? "OCR completed." : "Tesseract binary missing on host.", res.ocr_available ? "success" : "warning");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    } finally {
      runOcrBtn.disabled = false;
      runOcrBtn.textContent = "Extract Printed English (OCR → Braille)";
    }
  });

  function renderEditableCells() {
    if (!detectedCells.length) {
      cellsEditor.innerHTML = "<small>No individual cells to review.</small>";
      return;
    }
    cellsEditor.innerHTML = detectedCells.map((cell, idx) => {
      if (cell.is_space) return `<span style="padding:0 0.4rem;">[space]</span>`;
      const cls = cell.uncertain ? "cell-chip uncertain" : "cell-chip";
      return `
        <button type="button" class="${cls}" data-cell-idx="${idx}" title="Click to edit uncertain cell">
          <span class="braille-lg">${cell.braille}</span>
          <small>${Math.round(cell.confidence * 100)}%</small>
        </button>
      `;
    }).join(" ");

    cellsEditor.querySelectorAll("[data-cell-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-cell-idx"));
        const current = detectedCells[idx];
        const manual = prompt(
          `Correct Braille cell at position ${idx + 1} (enter dot numbers like 1,2,4 or paste a Unicode Braille character):`,
          current.dots.join(",")
        );
        if (manual === null) return;
        let newChar = current.braille;
        if (/^[1-6,\s]+$/.test(manual.trim())) {
          const dots = manual.split(",").map((s) => Number(s.trim())).filter((n) => n >= 1 && n <= 6);
          newChar = window.OfflineBraille.dotsToBraille(dots);
          current.dots = dots;
        } else if (manual.trim().length > 0) {
          newChar = manual.trim()[0];
        }
        current.braille = newChar;
        current.uncertain = false;
        current.confidence = 1.0;
        const rebuiltBraille = detectedCells.map((c) => c.braille).join("");
        recognizedBrailleBox.textContent = rebuiltBraille;
        recognizedEnglishBox.value = window.OfflineBraille.decode(rebuiltBraille).text;
        renderEditableCells();
      });
    });
  }

  runBrailleBtn.addEventListener("click", async () => {
    const fd = buildFormData();
    if (!fd) return;
    runBrailleBtn.disabled = true;
    runBrailleBtn.textContent = "Detecting Dots...";
    try {
      const res = await window.BrailleAPI.request("/api/image/braille-recognition", {
        method: "POST",
        body: fd
      });
      statusBanner.textContent = res.message || "Braille recognition complete.";
      statusBanner.style.display = "block";
      confidenceBadge.textContent = `Confidence: ${res.confidence_score || 0}%`;
      recognizedBrailleBox.textContent = res.braille_output || "";
      recognizedEnglishBox.value = res.english_text || "";
      detectedCells = res.cells || [];
      renderEditableCells();
      window.BrailleApp.toast("Braille dot matrix recognition complete.", "success");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    } finally {
      runBrailleBtn.disabled = false;
      runBrailleBtn.textContent = "Recognize Braille Dots → English";
    }
  });

  document.getElementById("btn-img-download").addEventListener("click", () => {
    const content = `English:\n${recognizedEnglishBox.value}\n\nBraille:\n${recognizedBrailleBox.textContent}`;
    window.BrailleApp.downloadTextFile("braillex_image_result.txt", content);
  });
  document.getElementById("btn-img-speak").addEventListener("click", () => {
    window.BrailleApp.speakText(recognizedEnglishBox.value);
  });
});
