"""Document Library API routes: upload, inspect, convert, rename, download, and delete."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Document, User
from backend.schemas import DocumentRenameRequest
from backend.services.document_service import get_document_preview_text, process_uploaded_document
from backend.utils.security import (
    ALLOWED_DOC_EXTENSIONS,
    ALLOWED_DOC_MIMES,
    ensure_safe_path,
    save_validated_upload,
)

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _serialize_doc(doc: Document) -> dict:
    return {
        "id": doc.id,
        "original_filename": doc.original_filename,
        "display_name": doc.display_name,
        "file_type": doc.file_type,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "status": doc.status,
        "page_count": doc.page_count,
        "has_converted": bool(doc.converted_output_path and Path(doc.converted_output_path).exists()),
        "created_at": doc.created_at.isoformat(),
        "updated_at": doc.updated_at.isoformat(),
    }


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    auto_convert: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Upload a PDF, TXT, or BRF file to the user's Document Library."""
    safe_orig, stored_name, target_path, file_size, mime_type = await save_validated_upload(
        file,
        settings.UPLOADS_DIR,
        ALLOWED_DOC_EXTENSIONS,
        ALLOWED_DOC_MIMES,
    )
    ext = Path(safe_orig).suffix.lower().lstrip(".")

    doc = Document(
        user_id=current_user.id,
        original_filename=safe_orig,
        stored_filename=stored_name,
        display_name=safe_orig,
        file_type=ext,
        mime_type=mime_type,
        file_size=file_size,
        storage_path=str(target_path),
        status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    if auto_convert:
        doc = process_uploaded_document(db, doc)

    return {"document": _serialize_doc(doc)}


@router.get("")
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List documents owned by the authenticated user."""
    rows = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return {"documents": [_serialize_doc(d) for d in rows]}


@router.get("/{doc_id}")
def get_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Fetch document metadata and text/Braille preview."""
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    preview = get_document_preview_text(doc)
    return {"document": _serialize_doc(doc), **preview}


@router.patch("/{doc_id}")
def rename_document(
    doc_id: int,
    payload: DocumentRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Rename a document's display name."""
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    doc.display_name = payload.display_name.strip()
    db.commit()
    db.refresh(doc)
    return {"document": _serialize_doc(doc)}


@router.get("/{doc_id}/download")
def download_document(
    doc_id: int,
    kind: str = Query(default="converted", pattern="^(original|converted)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download original or converted document safely."""
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if kind == "original":
        safe_path = ensure_safe_path(settings.UPLOADS_DIR, Path(doc.storage_path))
        if not safe_path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original file missing.")
        return FileResponse(path=str(safe_path), filename=doc.display_name)

    if not doc.converted_output_path or not Path(doc.converted_output_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Converted file not available yet.")
    safe_out = ensure_safe_path(settings.GENERATED_DIR, Path(doc.converted_output_path))
    stem = Path(doc.display_name).stem
    return FileResponse(path=str(safe_out), filename=f"{stem}_converted{safe_out.suffix}")


@router.delete("/{doc_id}")
def delete_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Delete document record and associated local files."""
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    for path_str, root in ((doc.storage_path, settings.UPLOADS_DIR), (doc.converted_output_path, settings.GENERATED_DIR)):
        if path_str:
            try:
                p = ensure_safe_path(root, Path(path_str))
                p.unlink(missing_ok=True)
            except HTTPException:
                pass

    db.delete(doc)
    db.commit()
    return {"message": "Document deleted.", "id": doc_id}
