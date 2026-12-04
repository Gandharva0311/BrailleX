"""Tests for dedicated Braille dot CV recognition pipeline and image upload API."""

from PIL import Image, ImageDraw

from backend.services.braille_encoder import encode_english_to_braille
from backend.services.braille_recognition import recognize_braille_image
from backend.services.braille_tables import braille_to_dots


def _render_synthetic_braille_image(text: str, out_path) -> None:
    """Render clean high-contrast Braille dot cells onto a white PNG canvas."""
    braille = encode_english_to_braille(text).braille
    dot_r = 7
    dx = 26
    dy = 26
    cell_pitch = 72
    margin = 40

    width = margin * 2 + max(1, len(braille)) * cell_pitch
    height = margin * 2 + dy * 2 + 20
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    cx = margin
    cy = margin
    for ch in braille:
        if ch == " ":
            cx += cell_pitch
            continue
        dots = braille_to_dots(ch)
        for d in dots:
            col = 0 if d <= 3 else 1
            row = (d - 1) % 3
            px = cx + col * dx
            py = cy + row * dy
            draw.ellipse((px - dot_r, py - dot_r, px + dot_r, py + dot_r), fill=(15, 23, 42))
        cx += cell_pitch
    img.save(out_path, format="PNG")


def test_braille_dot_recognition_pipeline(tmp_path):
    img_path = tmp_path / "synthetic_braille.png"
    _render_synthetic_braille_image("hello world", img_path)

    res = recognize_braille_image(img_path)
    assert res["status"] == "completed"
    assert res["dot_count"] > 10
    assert res["confidence_score"] > 70.0
    assert res["english_text"] == "hello world"


def test_image_upload_validation_and_ocr_api(client, tmp_path):
    reg = client.post(
        "/api/auth/register",
        json={"username": "imguser", "email": "imguser@example.com", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Reject invalid extension
    bad = client.post(
        "/api/image/braille-recognition",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=headers,
    )
    assert bad.status_code == 400

    # Valid Braille image recognition via API
    img_path = tmp_path / "api_braille.png"
    _render_synthetic_braille_image("cat 12", img_path)
    with open(img_path, "rb") as f:
        ok = client.post(
            "/api/image/braille-recognition",
            files={"file": ("api_braille.png", f, "image/png")},
            headers=headers,
        )
    assert ok.status_code == 200
    assert ok.json()["english_text"] == "cat 12"

    # Printed English OCR endpoint returns clear status (either OCR result or honest missing-tesseract message)
    with open(img_path, "rb") as f:
        ocr = client.post(
            "/api/image/english-ocr",
            files={"file": ("api_braille.png", f, "image/png")},
            headers=headers,
        )
    assert ocr.status_code == 200
    assert "ocr_available" in ocr.json()
