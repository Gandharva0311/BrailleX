"""PDF text extraction, page-by-page Braille conversion jobs, and vector Braille PDF generation."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Optional

from pypdf import PdfReader
from reportlab.lib.pagesizes import A4, LEGAL, LETTER, landscape
from reportlab.pdfgen import canvas as rl_canvas

from backend import database as db_module
from backend.config import settings
from backend.models import Document, PDFJob
from backend.services.braille_encoder import encode_english_to_braille
from backend.services.braille_tables import braille_to_dots
from backend.utils.logger import log_event
from backend.utils.security import ensure_safe_path

# In-memory job coordination flags for pause / stop signals
_JOB_SIGNALS: dict[str, str] = {}
_SIGNAL_LOCK = threading.Lock()

PAGE_SIZE_MAP = {
    "a4": A4,
    "letter": LETTER,
    "legal": LEGAL,
}


def inspect_pdf_pages(pdf_path: Path) -> int:
    """Return total page count of a PDF file."""
    reader = PdfReader(str(pdf_path))
    return len(reader.pages)


def extract_pdf_text_by_pages(pdf_path: Path, page_numbers: Optional[list[int]] = None) -> tuple[int, list[tuple[int, str]]]:
    """Extract text from selected 1-based pages of a PDF."""
    reader = PdfReader(str(pdf_path))
    total = len(reader.pages)
    targets = page_numbers if page_numbers else list(range(1, total + 1))
    extracted: list[tuple[int, str]] = []
    for pno in targets:
        if 1 <= pno <= total:
            page_text = reader.pages[pno - 1].extract_text() or ""
            extracted.append((pno, page_text.strip()))
    return total, extracted


def _draw_braille_cell(
    c: rl_canvas.Canvas,
    x: float,
    y_top: float,
    cell_char: str,
    dot_radius: float,
    col_gap: float,
    row_gap: float,
) -> None:
    """Draw a vector 6-dot Braille cell on a ReportLab canvas at top-left (x, y_top)."""
    if cell_char in (" ", "\u2800"):
        return
    if not (0x2800 <= ord(cell_char) <= 0x283F):
        # Fallback: draw printable non-Braille marker
        c.setFont("Helvetica", max(8, dot_radius * 4.5))
        c.drawString(x, y_top - row_gap * 1.6, cell_char)
        return

    dots = set(braille_to_dots(cell_char))
    # Dot positions: 1(0,0), 2(0,1), 3(0,2), 4(1,0), 5(1,1), 6(1,2)
    coords = {
        1: (x, y_top),
        2: (x, y_top - row_gap),
        3: (x, y_top - 2 * row_gap),
        4: (x + col_gap, y_top),
        5: (x + col_gap, y_top - row_gap),
        6: (x + col_gap, y_top - 2 * row_gap),
    }
    for d, (dx, dy) in coords.items():
        if d in dots:
            c.setFillColorRGB(0.05, 0.08, 0.16)
            c.circle(dx, dy, dot_radius, stroke=0, fill=1)
        else:
            c.setStrokeColorRGB(0.82, 0.86, 0.92)
            c.setLineWidth(0.4)
            c.circle(dx, dy, dot_radius * 0.45, stroke=1, fill=0)


def generate_braille_pdf(
    output_pdf_path: Path,
    page_results: list[dict],
    export_settings: dict,
) -> Path:
    """Render converted pages into a downloadable vector-Braille PDF via ReportLab."""
    page_size_key = str(export_settings.get("page_size", "a4")).lower()
    base_size = PAGE_SIZE_MAP.get(page_size_key, A4)
    orientation = str(export_settings.get("orientation", "portrait")).lower()
    pagesize = landscape(base_size) if orientation == "landscape" else base_size

    margin = float(export_settings.get("margin", 42))
    font_size = float(export_settings.get("font_size", 11))
    line_spacing = float(export_settings.get("line_spacing", 1.5))
    layout = str(export_settings.get("layout", "side_by_side")).lower()
    large_dots = bool(export_settings.get("large_dots", False)) or layout == "large_dot"

    dot_radius = 2.6 if large_dots else 1.75
    col_gap = dot_radius * 3.1
    row_gap = dot_radius * 3.0
    cell_advance = col_gap + dot_radius * 3.8
    cell_block_height = (2 * row_gap) + (dot_radius * 5.0 * line_spacing)

    width, height = pagesize
    usable_width = max(120.0, width - 2 * margin)

    c = rl_canvas.Canvas(str(output_pdf_path), pagesize=pagesize)
    c.setTitle("BrailleX Converted Document")

    for idx, page_data in enumerate(page_results):
        if idx > 0:
            c.showPage()

        y = height - margin
        c.setFont("Helvetica-Bold", 10)
        c.setFillColorRGB(0.11, 0.25, 0.55)
        c.drawString(margin, y, f"BrailleX Export - Source Page {page_data['page']} ({layout.replace('_', ' ').title()})")
        y -= 18

        c.setStrokeColorRGB(0.85, 0.88, 0.93)
        c.line(margin, y, width - margin, y)
        y -= 16

        english_lines = (page_data.get("english") or "").splitlines() or [""]
        braille_lines = (page_data.get("braille") or "").splitlines() or [""]

        if layout == "side_by_side":
            col_mid = margin + usable_width * 0.45
            braille_start_x = col_mid + 12
            braille_max_x = width - margin
            c.setFont("Helvetica", font_size)

            max_lines = max(len(english_lines), len(braille_lines))
            for li in range(max_lines):
                en_line = english_lines[li] if li < len(english_lines) else ""
                br_line = braille_lines[li] if li < len(braille_lines) else ""

                # Wrap English + Braille chunks cleanly
                chars_per_en = max(20, int((col_mid - margin - 8) / (font_size * 0.52)))
                cells_per_br = max(8, int((braille_max_x - braille_start_x) / cell_advance))
                en_chunks = [en_line[j : j + chars_per_en] for j in range(0, max(1, len(en_line)), chars_per_en)]
                br_chunks = [br_line[j : j + cells_per_br] for j in range(0, max(1, len(br_line)), cells_per_br)]

                sub_rows = max(len(en_chunks), len(br_chunks))
                for sr in range(sub_rows):
                    needed = max(font_size * line_spacing + 4, cell_block_height)
                    if y - needed < margin:
                        c.showPage()
                        y = height - margin
                        c.setFont("Helvetica", font_size)
                    if sr < len(en_chunks):
                        c.setFillColorRGB(0.12, 0.14, 0.2)
                        c.drawString(margin, y - 6, en_chunks[sr])
                    if sr < len(br_chunks):
                        cx = braille_start_x
                        for cell_ch in br_chunks[sr]:
                            _draw_braille_cell(c, cx, y, cell_ch, dot_radius, col_gap, row_gap)
                            cx += cell_advance
                    y -= needed
        else:
            # Braille-only or Large-dot Braille layout
            cells_per_row = max(10, int(usable_width / cell_advance))
            for br_line in braille_lines:
                chunks = [br_line[j : j + cells_per_row] for j in range(0, max(1, len(br_line)), cells_per_row)]
                for chunk in chunks:
                    if y - cell_block_height < margin:
                        c.showPage()
                        y = height - margin
                    cx = margin
                    for cell_ch in chunk:
                        _draw_braille_cell(c, cx, y, cell_ch, dot_radius, col_gap, row_gap)
                        cx += cell_advance
                    y -= cell_block_height

    c.save()
    return output_pdf_path


def _set_signal(job_id: str, signal: str) -> None:
    with _SIGNAL_LOCK:
        _JOB_SIGNALS[job_id] = signal


def _get_signal(job_id: str) -> str:
    with _SIGNAL_LOCK:
        return _JOB_SIGNALS.get(job_id, "run")


def create_pdf_job(
    user_id: int,
    source_filename: str,
    source_path: Path,
    selected_pages: list[int],
    export_settings: dict,
    document_id: Optional[int] = None,
) -> PDFJob:
    """Create a pending PDF conversion job in SQLite."""
    total_pages = inspect_pdf_pages(source_path)
    valid_pages = [p for p in selected_pages if 1 <= p <= total_pages] if selected_pages else list(range(1, total_pages + 1))
    if not valid_pages:
        raise ValueError("No valid page numbers selected for this PDF.")

    job_id = uuid.uuid4().hex
    db = db_module.SessionLocal()
    try:
        job = PDFJob(
            id=job_id,
            user_id=user_id,
            document_id=document_id,
            source_filename=source_filename,
            source_path=str(source_path),
            total_pages=len(valid_pages),
            processed_pages=0,
            selected_pages=json.dumps(valid_pages),
            status="pending",
            progress_percent=0.0,
            export_settings=json.dumps(export_settings),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    finally:
        db.close()


def _process_pdf_job_sync(job_id: str, start_index: int = 0) -> None:
    """Execute page-by-page extraction & Braille translation with pause/resume/stop support."""
    db = db_module.SessionLocal()
    try:
        job = db.query(PDFJob).filter(PDFJob.id == job_id).first()
        if not job:
            return

        selected_pages: list[int] = json.loads(job.selected_pages or "[]")
        export_settings: dict = json.loads(job.export_settings or "{}")
        source_path = Path(job.source_path)
        reader = PdfReader(str(source_path))

        # Load already processed pages if resuming
        existing_en = job.extracted_text.split("\n--- Page ") if job.extracted_text and start_index > 0 else []
        _ = existing_en

        page_results: list[dict] = []
        if start_index > 0 and job.extracted_text:
            # Reconstruct previous segments cleanly from stored text/braille markers
            en_sections = job.extracted_text.split("\n\n=== PAGE ")
            br_sections = job.braille_output.split("\n\n=== PAGE ")
            for idx_sec in range(min(start_index, len(selected_pages))):
                pno = selected_pages[idx_sec]
                en_part = en_sections[idx_sec + 1].split(" ===\n", 1)[-1] if idx_sec + 1 < len(en_sections) else ""
                br_part = br_sections[idx_sec + 1].split(" ===\n", 1)[-1] if idx_sec + 1 < len(br_sections) else ""
                page_results.append({"page": pno, "english": en_part, "braille": br_part})

        job.status = "processing"
        db.commit()

        total_target = len(selected_pages)
        for idx in range(start_index, total_target):
            sig = _get_signal(job_id)
            if sig == "stop":
                job.status = "stopped"
                db.commit()
                return
            if sig == "pause":
                job.status = "paused"
                db.commit()
                return

            pno = selected_pages[idx]
            raw_text = (reader.pages[pno - 1].extract_text() or "").strip()
            if not raw_text:
                raw_text = "[No selectable text on this page - image-only PDF page requires OCR]"
            encoded = encode_english_to_braille(raw_text)
            page_results.append({"page": pno, "english": raw_text, "braille": encoded.braille})

            job.processed_pages = idx + 1
            job.progress_percent = round(((idx + 1) / total_target) * 100.0, 2)
            job.extracted_text = "".join(f"\n\n=== PAGE {r['page']} ===\n{r['english']}" for r in page_results).lstrip()
            job.braille_output = "".join(f"\n\n=== PAGE {r['page']} ===\n{r['braille']}" for r in page_results).lstrip()
            db.commit()

        # Generate final downloadable Braille PDF and TXT outputs
        out_pdf = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / f"braille_{job_id}.pdf")
        out_txt = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / f"braille_{job_id}.txt")

        generate_braille_pdf(out_pdf, page_results, export_settings)
        out_txt.write_text(job.braille_output, encoding="utf-8")

        job.output_pdf_path = str(out_pdf)
        job.output_txt_path = str(out_txt)
        job.status = "completed"
        job.progress_percent = 100.0

        if job.document_id:
            doc = db.query(Document).filter(Document.id == job.document_id).first()
            if doc:
                doc.status = "completed"
                doc.converted_output_path = str(out_pdf)
                doc.page_count = len(reader.pages)

        db.commit()
        log_event(db, "INFO", "pdf_service", f"PDF job {job_id} completed ({total_target} pages)", user_id=job.user_id)
    except Exception as exc:
        db.rollback()
        job = db.query(PDFJob).filter(PDFJob.id == job_id).first()
        if job:
            job.status = "error"
            job.error_message = str(exc)
            db.commit()
        log_event(db, "ERROR", "pdf_service", f"PDF job {job_id} failed: {exc}")
    finally:
        db.close()


def start_pdf_job(job_id: str, background: bool = True) -> None:
    """Launch PDF job execution (async background thread or synchronous for tests)."""
    _set_signal(job_id, "run")
    if background:
        t = threading.Thread(target=_process_pdf_job_sync, args=(job_id, 0), daemon=True)
        t.start()
    else:
        _process_pdf_job_sync(job_id, 0)


def control_pdf_job(job_id: str, action: str) -> str:
    """Pause, resume, or stop a PDF conversion job."""
    db = db_module.SessionLocal()
    try:
        job = db.query(PDFJob).filter(PDFJob.id == job_id).first()
        if not job:
            raise ValueError("PDF job not found.")

        if action == "pause":
            _set_signal(job_id, "pause")
            if job.status in ("pending", "processing"):
                job.status = "paused"
                db.commit()
            return job.status

        if action == "stop":
            _set_signal(job_id, "stop")
            if job.status in ("pending", "processing", "paused"):
                job.status = "stopped"
                db.commit()
            return job.status

        if action == "resume":
            if job.status != "paused":
                return job.status
            _set_signal(job_id, "run")
            start_idx = job.processed_pages
            t = threading.Thread(target=_process_pdf_job_sync, args=(job_id, start_idx), daemon=True)
            t.start()
            return "processing"

        raise ValueError(f"Unsupported job control action: {action}")
    finally:
        db.close()
