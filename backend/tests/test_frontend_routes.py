"""Tests verifying all frontend HTML, CSS, JS, and PWA static routes are served cleanly."""

import pytest


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/index.html",
        "/login.html",
        "/register.html",
        "/dashboard.html",
        "/translator.html",
        "/keyboard.html",
        "/pdf_converter.html",
        "/image_recognition.html",
        "/voice_assistant.html",
        "/learning.html",
        "/history.html",
        "/documents.html",
        "/settings.html",
        "/admin.html",
        "/offline.html",
        "/manifest.json",
        "/service-worker.js",
        "/assets/logo.svg",
        "/css/style.css",
        "/css/dashboard.css",
        "/css/responsive.css",
        "/css/accessibility.css",
        "/js/offline_braille.js",
        "/js/offline_db.js",
        "/js/api.js",
        "/js/app.js",
        "/js/auth.js",
        "/js/dashboard.js",
        "/js/translator.js",
        "/js/keyboard.js",
        "/js/pdf.js",
        "/js/image.js",
        "/js/voice.js",
        "/js/learning.js",
        "/js/history.js",
        "/js/documents.js",
        "/js/settings.js",
        "/js/admin.js",
    ],
)
def test_frontend_static_assets_served(client, path):
    res = client.get(path)
    assert res.status_code == 200
    assert len(res.content) > 0
