# BrailleX — Breaking Barriers Through Braille

BrailleX is an accessible, full-stack assistive communication platform connecting visually impaired and sighted users through Grade 1 English ↔ Braille translation, a virtual six-dot & numeric Braille keyboard, PDF-to-Braille document conversion, printed OCR and Braille dot-matrix image recognition, voice assistant & text-to-speech, interactive Braille learning, and Progressive Web App (PWA) offline support.

---

## Key Features

- **Two-Way English ↔ Grade 1 Braille Translator**: Accurate state-machine handling of single capitals (`⠠`), all-caps words (`⠠⠠`), numeric indicators (`⠼`), letter indicators (`⠰`), decimal/comma numbers, punctuation, symbols, line breaks, and explicit reporting of unsupported characters.
- **Interactive Six-Dot & Numeric Braille Keyboard**: Clickable dots 1–6, Perkins-style keyboard shortcuts (`F/D/S` = dots 1–3, `J/K/L` = dots 4–6), numeric pad (`0–9` + `⠼`), live cell identification, and A–Z click-to-insert reference.
- **PDF to Braille Converter**: Multi-page PDF text extraction, individual/range page selection, pause/resume/stop controls, progress tracking, vector Braille dot PDF export via ReportLab (Side-by-Side, Braille-Only, Large-Dot layouts, A4/Letter/Legal, Portrait/Landscape), and `.txt` export.
- **Image Recognition & OCR**:
  - **Printed English OCR**: OpenCV + Pillow preprocessing (crop, rotate, grayscale, denoise, adaptive threshold) + Tesseract OCR (`pytesseract`).
  - **Braille Dot Matrix Recognition**: Dedicated OpenCV contour/blob dot-detection & 2×3 cell-clustering pipeline with per-cell confidence scores and click-to-correct manual editing.
- **BrailleX Voice Assistant & TTS**: Browser Web Speech API + manual command input + offline WAV transcription hook (`SpeechRecognition` / PocketSphinx) + offline server WAV synthesis (`pyttsx3`) + browser speech controls (Play, Repeat, Pause, Resume, Stop, Mute, Volume, Speed).
- **Braille Learning Centre**: Structured Beginner, Intermediate, and Advanced lessons (including Grade 1 vs Grade 2), interactive audio-enabled A–Z / 0–9 / punctuation charts, typing practice, and graded quizzes.
- **Translation History & Document Library**: Search, filter, sort, audio replay, download, rename, and delete with per-user ownership isolation.
- **User & Admin Dashboards**: Real SQLite analytics, usage charts, application health monitoring, system/error logs, user role/status management, and lesson management.
- **Accessibility & Offline PWA**: Light, Dark, and High-Contrast themes, adjustable font sizes, semantic landmarks, skip links, ARIA live regions, Service Worker asset caching, and IndexedDB offline translation queue with automatic sync.

---

## Project Structure

```text
BrailleX/
├── backend/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── dependencies.py
│   ├── routers/          # auth, translation, keyboard, pdf, image, voice, learning, history, documents, dashboard, settings, admin
│   ├── services/         # braille_tables, braille_encoder, braille_decoder, keyboard_service, pdf_service, ocr_service, braille_recognition, voice_service, speech_service, learning_service, document_service, analytics_service
│   ├── utils/            # security, logger
│   └── tests/            # pytest automated test suite
├── frontend/
│   ├── *.html            # 15 pages (index, login, register, dashboard, translator, keyboard, pdf_converter, image_recognition, voice_assistant, learning, history, documents, settings, admin, offline)
│   ├── css/              # style.css, dashboard.css, responsive.css, accessibility.css
│   ├── js/               # offline_braille.js, offline_db.js, api.js, app.js, and page modules
│   ├── assets/logo.svg
│   ├── manifest.json
│   └── service-worker.js
├── storage/              # uploads/, generated/, temp/
├── database/             # braillex.db (auto-created on startup)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Installation Instructions

### Prerequisites
- **Python 3.11+** (verified on Python 3.14)
- **Optional (for Printed English Image OCR)**: [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) installed on the host OS.
- **Optional (for Server-side Offline Audio Transcription)**: `pocketsphinx` Python package if uploading `.wav` audio files without browser Web Speech API.

### 1. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
cd BrailleX
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
cd BrailleX
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and set a strong secret key:
```bash
cp .env.example .env
```
Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Put that value into `BRAILLEX_SECRET_KEY` in `.env`.
If you want an initial administrator account created automatically on first startup, set `BRAILLEX_DEFAULT_ADMIN_PASSWORD` in `.env` before starting the server.

---

## Running Instructions

Start the FastAPI + static frontend server from the `BrailleX` root directory:

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --host 127.0.0.1 --port 8000
```

Then open your browser to:
- **Application**: `http://127.0.0.1:8000`
- **Interactive OpenAPI / Swagger Docs**: `http://127.0.0.1:8000/docs`

### Running in Visual Studio Code
1. Open the `BrailleX` folder in VS Code.
2. Press `Ctrl+Shift+P` → **Python: Select Interpreter** → choose `./.venv/Scripts/python.exe`.
3. Open a terminal in VS Code and run `uvicorn backend.main:app --reload`.

---

## Database Initialization & Migrations

- On first startup, `backend/database.py` (`init_db()`) automatically creates `database/braillex.db`, initializes all **14 tables**, records migration version `1` in `schema_migrations`, and seeds default Grade 1 / Grade 2 educational lessons and quiz questions.
- Incremental schema updates can be added inside `apply_migrations()` in `backend/database.py`.

---

## API Overview

| Group | Endpoints |
| :--- | :--- |
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/profile`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` |
| **Translation** | `POST /api/translate/english-to-braille`, `POST /api/translate/braille-to-english` |
| **Keyboard** | `POST /api/keyboard/encode`, `POST /api/keyboard/decode`, `POST /api/keyboard/numeric` |
| **PDF** | `POST /api/pdf/upload`, `POST /api/pdf/convert`, `GET /api/pdf/status/{job_id}`, `POST /api/pdf/control/{job_id}`, `GET /api/pdf/download/{job_id}` |
| **Images** | `POST /api/image/english-ocr`, `POST /api/image/braille-recognition`, `GET /api/image/history` |
| **Voice** | `POST /api/voice/transcribe`, `POST /api/voice/command`, `POST /api/voice/tts`, `GET /api/voice/audio/{filename}`, `GET /api/voice/history` |
| **Learning** | `GET /api/learning/alphabet`, `GET /api/learning/numbers`, `GET /api/learning/punctuation`, `GET /api/learning/lessons`, `POST /api/learning/progress`, `GET /api/learning/quizzes`, `POST /api/learning/quiz/submit` |
| **History** | `GET /api/history`, `GET /api/history/{id}`, `DELETE /api/history/{id}`, `DELETE /api/history` |
| **Documents** | `POST /api/documents/upload`, `GET /api/documents`, `GET /api/documents/{id}`, `PATCH /api/documents/{id}`, `GET /api/documents/{id}/download`, `DELETE /api/documents/{id}` |
| **Dashboard & Settings** | `GET /api/dashboard/overview`, `GET /api/dashboard/statistics`, `GET /api/settings`, `PUT /api/settings` |
| **Admin** | `GET /api/admin/users`, `PUT /api/admin/users/{id}`, `GET /api/admin/statistics`, `GET /api/admin/health`, `GET/POST /api/admin/lessons`, `PUT /api/admin/lessons/{id}` |

---

## Automated Testing

Run the full backend & frontend-serving test suite with `pytest`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v backend/tests
```

---

## Offline Capabilities & Known Limitations

- **Works 100% Offline**: Grade 1 English ↔ Braille translation, virtual six-dot & numeric keyboard, cached PWA pages, accessibility theme/font settings, and IndexedDB translation queue (automatically synced to SQLite when connectivity returns).
- **Requires Active Server / Local Dependencies**:
  - **Printed English OCR**: Requires the external Tesseract OCR binary installed locally (`tesseract` in PATH or `BRAILLEX_TESSERACT_CMD` in `.env`). If absent, BrailleX reports the missing dependency clearly rather than faking OCR results.
  - **Braille Dot Recognition**: Uses OpenCV dot-matrix detection directly (does not rely on Tesseract). Heavily shadowed or skewed smartphone photos of embossed paper may produce lower confidence scores; uncertain cells are highlighted in the UI for one-click manual correction.
  - **Voice Recognition**: Browser `SpeechRecognition` (Web Speech API) requires a supported browser (Chrome/Edge) and microphone permission. Server-side offline `.wav` transcription requires `pocketsphinx` if used offline.

---

## Troubleshooting

- **"Tesseract OCR binary was not found"**: Install Tesseract OCR and set `BRAILLEX_TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `.env`, then restart Uvicorn.
- **"Session expired" or 401 errors**: Sign in again at `/login.html` or ensure `BRAILLEX_SECRET_KEY` in `.env` stays consistent across restarts.
- **PWA updates not appearing**: Open Browser DevTools → Application → Service Workers → click **Unregister** and hard-reload (`Ctrl+Shift+R`).
- **Port 8000 already in use**: Run with `--port 8001`.
