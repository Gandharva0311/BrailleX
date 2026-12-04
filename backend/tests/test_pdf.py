"""Tests for PDF extraction, vector Braille PDF generation, and API job lifecycle."""

from reportlab.pdfgen import canvas as rl_canvas

from backend.services.pdf_service import extract_pdf_text_by_pages, generate_braille_pdf


def test_pdf_extraction_and_braille_pdf_generation(tmp_path):
    src_pdf = tmp_path / "sample_english.pdf"
    c = rl_canvas.Canvas(str(src_pdf))
    c.drawString(72, 720, "Hello BrailleX Page 1")
    c.showPage()
    c.drawString(72, 720, "Second Page 2026!")
    c.save()

    total, pages = extract_pdf_text_by_pages(src_pdf, [1, 2])
    assert total == 2
    assert "Hello BrailleX" in pages[0][1]
    assert "Second Page" in pages[1][1]

    out_pdf = tmp_path / "out_braille.pdf"
    generate_braille_pdf(
        out_pdf,
        [
            {"page": 1, "english": "Hello BrailleX", "braille": "⠠⠓⠑⠇⠇⠕ ⠠⠃⠗⠁⠊⠇⠇⠑⠠⠭"},
            {"page": 2, "english": "2026", "braille": "⠼⠃⠚⠃⠋"},
        ],
        {"page_size": "a4", "layout": "side_by_side", "large_dots": True},
    )
    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 1000


def test_pdf_upload_convert_and_download_api(client, tmp_path):
    # Register user
    reg = client.post(
        "/api/auth/register",
        json={"username": "pdfuser", "email": "pdfuser@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create a real PDF in memory/disk
    src_pdf = tmp_path / "upload_test.pdf"
    c = rl_canvas.Canvas(str(src_pdf))
    c.drawString(72, 720, "BrailleX PDF Test 123")
    c.save()

    with open(src_pdf, "rb") as f:
        up = client.post(
            "/api/pdf/upload",
            files={"file": ("upload_test.pdf", f, "application/pdf")},
            headers=headers,
        )
    assert up.status_code == 200
    upload_id = up.json()["upload_id"]
    assert up.json()["total_pages"] == 1

    conv = client.post(
        "/api/pdf/convert",
        json={
            "upload_id": upload_id,
            "selected_pages": [1],
            "layout": "braille_only",
            "run_async": False,
        },
        headers=headers,
    )
    assert conv.status_code == 200
    job_id = conv.json()["job_id"]
    assert conv.json()["status"] == "completed"

    st = client.get(f"/api/pdf/status/{job_id}", headers=headers)
    assert st.status_code == 200
    assert "BrailleX PDF Test 123" in st.json()["extracted_text"]
    assert "⠠⠃⠗⠁⠊⠇⠇⠑" in st.json()["braille_output"]

    dl_pdf = client.get(f"/api/pdf/download/{job_id}?format=pdf", headers=headers)
    assert dl_pdf.status_code == 200
    assert dl_pdf.content.startswith(b"%PDF-")

    dl_txt = client.get(f"/api/pdf/download/{job_id}?format=txt", headers=headers)
    assert dl_txt.status_code == 200
    assert "⠠⠃⠗⠁⠊⠇⠇⠑" in dl_txt.text
