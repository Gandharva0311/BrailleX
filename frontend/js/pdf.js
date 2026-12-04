/* PDF to Braille Converter with Page Selection, Export Settings & Pause/Resume/Stop */
document.addEventListener("DOMContentLoaded", () => {
  if (!window.BrailleApp.requireAuth()) return;
  window.BrailleApp.renderAppShell("pdf", "PDF to Braille Converter");

  let uploadedId = null;
  let totalPages = 0;
  let activeJobId = null;
  let pollTimer = null;

  const uploadBtn = document.getElementById("pdf-upload-btn");
  const fileInput = document.getElementById("pdf-file-input");
  const convertBtn = document.getElementById("pdf-convert-btn");
  const pageRangeInput = document.getElementById("pdf-pages-input");
  const fileMeta = document.getElementById("pdf-file-meta");

  const progressFill = document.getElementById("pdf-progress-fill");
  const statusLabel = document.getElementById("pdf-job-status");
  const extractedBox = document.getElementById("pdf-extracted-preview");
  const brailleBox = document.getElementById("pdf-braille-preview");

  const btnPause = document.getElementById("pdf-pause-btn");
  const btnResume = document.getElementById("pdf-resume-btn");
  const btnStop = document.getElementById("pdf-stop-btn");
  const btnDlPdf = document.getElementById("pdf-download-pdf");
  const btnDlTxt = document.getElementById("pdf-download-txt");

  function parseSelectedPages(raw, maxPages) {
    const clean = (raw || "").trim().toLowerCase();
    if (!clean || clean === "all") return [];
    const pages = new Set();
    for (const part of clean.split(",")) {
      const seg = part.trim();
      if (seg.includes("-")) {
        const [a, b] = seg.split("-").map(Number);
        if (a && b) {
          for (let p = Math.max(1, a); p <= Math.min(maxPages, b); p++) pages.add(p);
        }
      } else {
        const p = Number(seg);
        if (p >= 1 && p <= maxPages) pages.add(p);
      }
    }
    return Array.from(pages).sort((x, y) => x - y);
  }

  uploadBtn.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) return window.BrailleApp.toast("Please choose a PDF file first.", "warning");

    const formData = new FormData();
    formData.append("file", file);
    uploadBtn.disabled = true;
    uploadBtn.textContent = "Uploading...";
    try {
      const res = await window.BrailleAPI.request("/api/pdf/upload", {
        method: "POST",
        body: formData
      });
      uploadedId = res.upload_id;
      totalPages = res.total_pages;
      fileMeta.textContent = `Uploaded: ${res.filename} (${totalPages} pages, ${(res.file_size / 1024).toFixed(1)} KB)`;
      convertBtn.disabled = false;
      window.BrailleApp.toast("PDF uploaded and ready to convert.", "success");
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    } finally {
      uploadBtn.disabled = false;
      uploadBtn.textContent = "Upload PDF";
    }
  });

  async function pollJobStatus() {
    if (!activeJobId) return;
    try {
      const st = await window.BrailleAPI.request(`/api/pdf/status/${activeJobId}`);
      progressFill.style.width = `${st.progress_percent}%`;
      statusLabel.textContent = `Status: ${st.status.toUpperCase()} (${st.processed_pages}/${st.total_pages} pages · ${st.progress_percent}%)`;
      extractedBox.value = st.extracted_text || "";
      brailleBox.textContent = st.braille_output || "";

      if (st.status === "completed") {
        clearInterval(pollTimer);
        btnDlPdf.disabled = !st.has_pdf_output;
        btnDlTxt.disabled = !st.has_txt_output;
        window.BrailleApp.toast("PDF conversion completed!", "success");
      } else if (["stopped", "error"].includes(st.status)) {
        clearInterval(pollTimer);
        if (st.error_message) window.BrailleApp.toast(st.error_message, "error");
      }
    } catch (err) {
      clearInterval(pollTimer);
      window.BrailleApp.toast(err.message, "error");
    }
  }

  convertBtn.addEventListener("click", async () => {
    if (!uploadedId) return window.BrailleApp.toast("Upload a PDF first.", "warning");
    const selected_pages = parseSelectedPages(pageRangeInput.value, totalPages);
    const payload = {
      upload_id: uploadedId,
      selected_pages,
      page_size: document.getElementById("pdf-page-size").value,
      font_size: Number(document.getElementById("pdf-font-size").value),
      margin: Number(document.getElementById("pdf-margin").value),
      line_spacing: Number(document.getElementById("pdf-line-spacing").value),
      orientation: document.getElementById("pdf-orientation").value,
      layout: document.getElementById("pdf-layout").value,
      large_dots: document.getElementById("pdf-layout").value === "large_dot",
      run_async: true
    };

    try {
      const res = await window.BrailleAPI.request("/api/pdf/convert", {
        method: "POST",
        body: JSON.stringify(payload)
      });
      activeJobId = res.job_id;
      btnPause.disabled = false;
      btnResume.disabled = false;
      btnStop.disabled = false;
      btnDlPdf.disabled = true;
      btnDlTxt.disabled = true;
      clearInterval(pollTimer);
      pollTimer = setInterval(pollJobStatus, 800);
      pollJobStatus();
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  });

  async function sendControl(action) {
    if (!activeJobId) return;
    try {
      const res = await window.BrailleAPI.request(`/api/pdf/control/${activeJobId}`, {
        method: "POST",
        body: JSON.stringify({ action })
      });
      statusLabel.textContent = `Status: ${res.status.toUpperCase()}`;
      if (action === "resume") {
        clearInterval(pollTimer);
        pollTimer = setInterval(pollJobStatus, 800);
      }
    } catch (err) {
      window.BrailleApp.toast(err.message, "error");
    }
  }

  btnPause.addEventListener("click", () => sendControl("pause"));
  btnResume.addEventListener("click", () => sendControl("resume"));
  btnStop.addEventListener("click", () => sendControl("stop"));

  btnDlPdf.addEventListener("click", () => {
    if (activeJobId) window.BrailleAPI.downloadWithAuth(`/api/pdf/download/${activeJobId}?format=pdf`, "braillex_converted.pdf");
  });
  btnDlTxt.addEventListener("click", () => {
    if (activeJobId) window.BrailleAPI.downloadWithAuth(`/api/pdf/download/${activeJobId}?format=txt`, "braillex_converted.txt");
  });
});
