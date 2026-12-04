"""PDF upload, page-by-page Braille conversion, job status, control, and download routes."""

from __future__ import annotations

import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Document, PDFJob, User
from backend.schemas import PDFConvertRequest, PDFJobControlRequest
from backend.services.pdf_service import (
    control_pdf_job,
    create_pdf_job,
    inspect_pdf_pages,
    start_pdf_job,
)
from backend.utils.security import (
    ALLOWED_PDF_EXTENSIONS,
    ALLOWED_PDF_MIMES,
    ensure_safe_path,
    save_validated_upload,
)

router = APIRouter(prefix="/api/pdf", tags=["PDF Converter"])


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Upload a PDF document, validate it, inspect total pages, and register in Document Library."""
    safe_orig, stored_name, target_path, file_size, mime_type = await save_validated_upload(
        file,
        settings.UPLOADS_DIR,
        ALLOWED_PDF_EXTENSIONS,
        ALLOWED_PDF_MIMES,
    )
    try:
        total_pages = inspect_pdf_pages(target_path)
    except Exception as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to read PDF structure: {exc}",
        ) from exc

    doc = Document(
        user_id=current_user.id,
        original_filename=safe_orig,
        stored_filename=stored_name,
        display_name=safe_orig,
        file_type="pdf",
        mime_type=mime_type,
        file_size=file_size,
        storage_path=str(target_path),
        status="uploaded",
        page_count=total_pages,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "upload_id": stored_name,
        "document_id": doc.id,
        "filename": safe_orig,
        "total_pages": total_pages,
        "file_size": file_size,
    }


@router.post("/convert")
def convert_pdf(
    payload: PDFConvertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Start a PDF-to-Braille conversion job with custom export settings."""
    doc = (
        db.query(Document)
        .filter(Document.stored_filename == payload.upload_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uploaded PDF not found.")

    source_path = ensure_safe_path(settings.UPLOADS_DIR, Path(doc.storage_path))
    export_settings = {
        "page_size": payload.page_size,
        "font_size": payload.font_size,
        "margin": payload.margin,
        "line_spacing": payload.line_spacing,
        "orientation": payload.orientation,
        "layout": payload.layout,
        "large_dots": payload.large_dots,
    }
    try:
        job = create_pdf_job(
            user_id=current_user.id,
            source_filename=doc.original_filename,
            source_path=source_path,
            selected_pages=payload.selected_pages,
            export_settings=export_settings,
            document_id=doc.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    start_pdf_job(job.id, background=payload.run_async)
    refreshed = db.query(PDFJob).filter(PDFJob.id == job.id).first() or job
    return {
        "job_id": refreshed.id,
        "status": refreshed.status,
        "total_pages": refreshed.total_pages,
        "processed_pages": refreshed.processed_pages,
        "progress_percent": refreshed.progress_percent,
    }


@router.get("/status/{job_id}")
def get_pdf_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Poll status, progress, extracted text, and Braille preview for a PDF conversion job."""
    job = db.query(PDFJob).filter(PDFJob.id == job_id, PDFJob.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF job not found.")

    return {
        "job_id": job.id,
        "source_filename": job.source_filename,
        "status": job.status,
        "total_pages": job.total_pages,
        "processed_pages": job.processed_pages,
        "progress_percent": job.progress_percent,
        "selected_pages": json.loads(job.selected_pages or "[]"),
        "export_settings": json.loads(job.export_settings or "{}"),
        "extracted_text": job.extracted_text,
        "braille_output": job.braille_output,
        "has_pdf_output": bool(job.output_pdf_path and Path(job.output_pdf_path).exists()),
        "has_txt_output": bool(job.output_txt_path and Path(job.output_txt_path).exists()),
        "error_message": job.error_message,
        "updated_at": job.updated_at.isoformat(),
    }


@router.post("/control/{job_id}")
def control_pdf(
    job_id: str,
    payload: PDFJobControlRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Pause, resume, or stop an active PDF conversion job."""
    job = db.query(PDFJob).filter(PDFJob.id == job_id, PDFJob.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF job not found.")
    try:
        new_status = control_pdf_job(job_id, payload.action)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"job_id": job_id, "status": new_status}


@router.get("/download/{job_id}")
def download_pdf_output(
    job_id: str,
    format: str = Query(default="pdf", pattern="^(pdf|txt)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download the converted Braille PDF or plain-text Braille file."""
    job = db.query(PDFJob).filter(PDFJob.id == job_id, PDFJob.user_id == current_user.id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PDF job not found.")

    base_stem = Path(job.source_filename).stem
    if format == "txt":
        if not job.output_txt_path or not Path(job.output_txt_path).exists():
            return PlainTextResponse(job.braille_output or "", media_type="text/plain; charset=utf-8")
        safe_txt = ensure_safe_path(settings.GENERATED_DIR, Path(job.output_txt_path))
        return FileResponse(
            path=str(safe_txt),
            filename=f"{base_stem}_braille.txt",
            media_type="text/plain; charset=utf-8",
        )

    if not job.output_pdf_path or not Path(job.output_pdf_path).exists():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Braille PDF output is not ready yet.")
    safe_pdf = ensure_safe_path(settings.GENERATED_DIR, Path(job.output_pdf_path))
    return FileResponse(
        path=str(safe_pdf),
        filename=f"{base_stem}_braille.pdf",
        media_type="application/pdf",
    )
