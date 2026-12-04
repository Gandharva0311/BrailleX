"""Document Library management service with controlled local file storage."""

from __future__ import annotations

import uuid
from pathlib import Path
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import Document
from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_encoder import encode_english_to_braille
from backend.services.pdf_service import extract_pdf_text_by_pages, generate_braille_pdf, inspect_pdf_pages
from backend.utils.security import ensure_safe_path


def process_uploaded_document(db: Session, doc: Document) -> Document:
    """Convert an uploaded TXT, BRF, or PDF document into stored Braille/English output."""
    source_path = ensure_safe_path(settings.UPLOADS_DIR, Path(doc.storage_path))
    ext = Path(doc.original_filename).suffix.lower()

    doc.status = "processing"
    db.commit()

    try:
        if ext == ".pdf":
            total, pages = extract_pdf_text_by_pages(source_path)
            doc.page_count = total
            page_results = []
            for pno, txt in pages:
                enc = encode_english_to_braille(txt)
                page_results.append({"page": pno, "english": txt, "braille": enc.braille})

            out_name = f"doc_{doc.id}_{uuid.uuid4().hex[:8]}.pdf"
            out_path = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / out_name)
            generate_braille_pdf(out_path, page_results, {"layout": "side_by_side", "page_size": "a4"})
            doc.converted_output_path = str(out_path)
            doc.status = "completed"
        else:
            raw_text = source_path.read_text(encoding="utf-8", errors="replace")
            has_braille = any(0x2800 <= ord(c) <= 0x28FF for c in raw_text)
            if has_braille:
                converted = decode_braille_to_english(raw_text).text
                suffix = "_english.txt"
            else:
                converted = encode_english_to_braille(raw_text).braille
                suffix = "_braille.txt"

            out_name = f"doc_{doc.id}_{uuid.uuid4().hex[:8]}{suffix}"
            out_path = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / out_name)
            out_path.write_text(converted, encoding="utf-8")
            doc.converted_output_path = str(out_path)
            doc.page_count = max(1, len(raw_text.splitlines()) // 40 + 1)
            doc.status = "completed"

        db.commit()
        db.refresh(doc)
        return doc
    except Exception:
        doc.status = "error"
        db.commit()
        raise


def get_document_preview_text(doc: Document) -> dict:
    """Read preview snippets from original and converted document files safely."""
    orig_preview = ""
    conv_preview = ""

    if doc.storage_path and Path(doc.storage_path).exists():
        p = Path(doc.storage_path)
        if p.suffix.lower() == ".pdf":
            total, pages = extract_pdf_text_by_pages(p, [1, 2])
            orig_preview = "\n\n".join(f"--- Page {pno} ---\n{txt}" for pno, txt in pages)[:4000]
            doc.page_count = total
        else:
            orig_preview = p.read_text(encoding="utf-8", errors="replace")[:4000]

    if doc.converted_output_path and Path(doc.converted_output_path).exists():
        cp = Path(doc.converted_output_path)
        if cp.suffix.lower() == ".pdf":
            conv_preview = (
                "Converted Braille PDF is ready for download. "
                "Vector Braille dot cells are rendered cleanly in the exported PDF."
            )
        else:
            conv_preview = cp.read_text(encoding="utf-8", errors="replace")[:4000]

    return {
        "original_preview": orig_preview,
        "converted_preview": conv_preview,
    }
