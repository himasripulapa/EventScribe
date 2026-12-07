# EventScribe

EventScribe is an automatic post-event workshop report generator. Organizers enter or import workshop metadata, speaker profiles, schedules, participants, and feedback (or collect participant ratings via a public link and QR code). Python computes all statistics deterministically, Groq LLMs draft formal narrative sections from anonymized/scrubbed data, organizers edit or regenerate sections across report versions, and the backend streams publication-ready **DOCX** and **PDF** reports on demand.

> **Current Status**: Backend API, React + Vite + Three.js frontend, E2E verification, and Render/Vercel deployment configs are complete and tested.

---

## Architecture & Major Files

```text
eventscribe/
├── .gitignore                               # Ignores .env, *.db, venv/, node_modules/, dist/, sample_output/
├── render.yaml                              # Render Blueprint for backend web service + persistent disk
├── README.md                                # Project guide, setup commands, file map, API & deployment docs
├── frontend/
│   ├── .env.example                         # Frontend env template (VITE_API_URL)
│   ├── vercel.json                          # Vercel SPA rewrite to index.html
│   ├── package.json                         # React + Vite + Three.js dependencies
│   └── src/                                 # React pages, 9 workshop tabs, auth split-screen, and 3D/2D views
└── backend/
    ├── .env.example                         # Environment template (copy to backend/.env; never commit real secrets)
    ├── requirements.txt                     # Python backend dependencies
    ├── app/
    │   ├── main.py                          # FastAPI app factory, CORS middleware, lifespan DB init, /health, router mounting
    │   ├── assets/fonts/                    # Bundled DejaVuSans*.ttf Unicode fonts for ReportLab PDF export
    │   ├── core/
    │   │   ├── config.py                    # Pydantic Settings (required JWT_SECRET, DB URL, Groq, CORS, rate limits)
    │   │   ├── database.py                  # SQLAlchemy SQLite engine, SessionLocal, get_db, PRAGMA foreign_keys=ON
    │   │   ├── security.py                  # bcrypt password hashing, JWT creation/verification, 404 ownership helper
    │   │   ├── rate_limit.py                # Sliding-window IP rate limiter reading X-Forwarded-For (Render proxy aware)
    │   │   ├── datetime_utils.py            # UTC normalization and date-only end_date (23:59:59) bounds helper
    │   │   └── text_utils.py                # Control-character stripping and spreadsheet formula-injection neutralization
    │   ├── models/                          # SQLAlchemy ORM models with relationships & cascade deletes
    │   │   ├── user.py                      # Organizer accounts
    │   │   ├── workshop.py                  # Workshops + unguessable feedback_token
    │   │   ├── speaker.py                   # Workshop speakers
    │   │   ├── session.py                   # Schedule sessions (nullable speaker_id with ON DELETE SET NULL)
    │   │   ├── participant.py               # Participants (unique email per workshop; PII never sent to LLM)
    │   │   ├── feedback.py                  # Ratings & comments (nullable participant_id, salted submission_hash)
    │   │   ├── document.py                  # Uploaded PDF/DOCX/TXT extracted text
    │   │   └── report.py                    # Versioned reports (editable sections JSON + frozen stats_snapshot JSON)
    │   ├── schemas/                         # Pydantic v2 request/response DTOs and input validators
    │   │   ├── auth.py                      # Registration, login, user profile, and JWT token schemas
    │   │   ├── workshop.py                  # Workshop create/update/response schemas and date validation
    │   │   ├── speaker.py                   # Speaker create/update/response schemas
    │   │   ├── session.py                   # Schedule session schemas and start/end time checks
    │   │   ├── participant.py               # Participant create/update/response schemas
    │   │   ├── feedback.py                  # Organizer feedback schemas and strict 1–5 integer validation
    │   │   ├── public_feedback.py           # Public workshop info, anti-bot honeypot, and feedback submit schemas
    │   │   ├── import_stats.py              # CSV/XLSX import preview/result and workshop stats response schemas
    │   │   ├── document.py                  # Uploaded document metadata/update/response schemas
    │   │   └── report.py                    # Versioned report generation, editing, and section-regeneration schemas
    │   ├── routes/                          # FastAPI REST routers
    │   │   ├── auth.py                      # /auth/register, /auth/login, /auth/me
    │   │   ├── workshops.py                 # /workshops CRUD, /feedback-qr PNG, /feedback-token/rotate
    │   │   ├── speakers.py                  # /workshops/{id}/speakers CRUD
    │   │   ├── sessions.py                  # /workshops/{id}/sessions CRUD
    │   │   ├── participants.py              # /workshops/{id}/participants CRUD
    │   │   ├── feedback.py                  # /workshops/{id}/feedback CRUD
    │   │   ├── imports.py                   # /templates/{type}, /preview-import, /import
    │   │   ├── stats.py                     # /workshops/{id}/stats
    │   │   ├── public_feedback.py           # Unauthenticated GET/POST /public/feedback/{token}
    │   │   ├── documents.py                 # /workshops/{id}/documents upload & CRUD
    │   │   └── reports.py                   # Report generate, edit, regenerate, and DOCX/PDF streaming export
    │   ├── services/
    │   │   ├── stats_service.py             # Computes 100% of attendance, breakdown, and rating metrics in Python
    │   │   ├── import_service.py            # CSV/XLSX templates, 2MB/5000-row validation, preview, partial valid-row import
    │   │   ├── extraction_service.py        # PDF/DOCX/TXT extension, MIME, magic-byte, 5MB validation & text extraction
    │   │   ├── qr_service.py                # In-memory PNG QR code generation for public feedback URLs
    │   │   ├── chart_service.py             # Headless matplotlib (Agg backend) flat 2D PNG chart generator
    │   │   └── report_builder.py            # Streams DOCX (python-docx) and PDF (reportlab + DejaVu Sans) from frozen snapshots
    │   └── ai/
    │       ├── groq_client.py               # HTTPX Groq client with timeouts, exponential backoff + jitter, fallback model, JSON retry
    │       └── prompts.py                   # Strict-fidelity prompts, untrusted-data framing, regex email/phone scrubbing
    ├── scripts/
    │   ├── e2e_check.py                     # Full-flow live HTTP E2E verification script (throwaway DB)
    │   ├── verify_groq_models.py            # Verifies primary (openai/gpt-oss-120b) & fallback (openai/gpt-oss-20b) on Groq
    │   ├── seed_demo_data.py                # Idempotent demo organizer, workshop, speakers, sessions, participants, feedback
    │   └── generate_sample_report.py        # Calls real Groq on seeded demo workshop & writes DOCX/PDF to backend/sample_output/
    └── tests/                               # Automated pytest suite (Stages 1–7)
        ├── conftest.py                      # Isolated per-test SQLite DB, TestClient, rate-limit reset fixtures
        ├── test_stage1_auth_and_models.py   # Config, ORM cascades, bcrypt/JWT auth, X-Forwarded-For rate limits
        ├── test_stage2_workshops_speakers_sessions.py # Workshop/Speaker/Session CRUD, 404 ownership, date-only bounds
        ├── test_stage3_participants_feedback_import_stats.py # Participant/Feedback CRUD, import rules, formula protection, stats
        ├── test_stage4_public_feedback_and_qr.py # Public feedback, honeypot, HMAC duplicate limit, QR PNG, token rotation
        ├── test_stage5_ai_docs_reports.py   # Mocked Groq fallback/retry, PII scrubbing, injection framing, docs, versioning
        ├── test_stage6a_docx_export.py      # Chart generation and python-docx export structure/charts/escaping
        ├── test_stage6b_pdf_export.py       # ReportLab PDF export, bundled DejaVu font, pagination, escaping
        └── test_stage7_ownership_and_hardening.py # Automatic app.routes 401/404 sweep and seed idempotency
```

---

## Getting a Free Groq API Key

1. Sign in or create a free account at **https://console.groq.com**.
2. Open **API Keys** in the left sidebar and click **Create API Key**.
3. Copy the key (`gsk_...`) and set `GROQ_API_KEY=...` in `backend/.env` (never in frontend code or git).

---

## Setup & Running Commands

### Windows (PowerShell)

```powershell
cd backend

# 1. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env from template and configure secrets
Copy-Item .env.example .env
# Generate a strong random JWT_SECRET:
python -c "import secrets; print(secrets.token_hex(32))"
# Edit backend\.env and set JWT_SECRET and GROQ_API_KEY

# 4. Verify Groq models are available for your key
python scripts\verify_groq_models.py

# 5. Run the full backend test suite
python -m pytest -v

# 6. Seed demo data and generate sample DOCX + PDF reports
python scripts\seed_demo_data.py
python scripts\generate_sample_report.py

# 7. Start the FastAPI server (Swagger UI at http://127.0.0.1:8000/docs)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### macOS / Linux (bash / zsh)

```bash
cd backend

# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env from template and configure secrets
cp .env.example .env
# Generate a strong random JWT_SECRET:
python3 -c "import secrets; print(secrets.token_hex(32))"
# Edit backend/.env and set JWT_SECRET and GROQ_API_KEY

# 4. Verify Groq models are available for your key
python scripts/verify_groq_models.py

# 5. Run the full backend test suite
python -m pytest -v

# 6. Seed demo data and generate sample DOCX + PDF reports
python scripts/seed_demo_data.py
python scripts/generate_sample_report.py

# 7. Start the FastAPI server (Swagger UI at http://127.0.0.1:8000/docs)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## PDF Export & Bundled Unicode Font Coverage

PDF export uses ReportLab with bundled **DejaVu Sans** TrueType fonts (`DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, `DejaVuSans-Oblique.ttf` in `backend/app/assets/fonts/`, 5,906 glyphs):

- **Scripts covered**: Basic Latin, Latin Extended (European accents such as `é`, `ñ`, `ü`, `ç`), Greek, Cyrillic, Hebrew, Arabic (glyphs present; ReportLab renders left-to-right without bidirectional shaping), IPA, and common mathematical/currency symbols.
- **Scripts NOT covered**: Indic scripts (e.g., Telugu, Devanagari, Tamil, Bengali) and East Asian CJK scripts (Chinese, Japanese, Korean). Characters outside DejaVu Sans's glyph set render as replacement boxes (`□`) in PDF output; DOCX export relies on the viewer's installed system/Office fonts.

---

## API Endpoints Reference

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc`.

### Health & Authentication
- `GET /health` — Service health check.
- `POST /auth/register` — Register a new organizer account and return a JWT access token.
- `POST /auth/login` — Authenticate organizer credentials (rate-limited) and return a JWT access token.
- `GET /auth/me` — Return the authenticated organizer's profile.

### Workshops & Public Link Controls
- `GET /workshops` — List workshops owned by the authenticated organizer.
- `POST /workshops` — Create a new workshop with an auto-generated public feedback token.
- `GET /workshops/{workshop_id}` — Fetch details of an owned workshop (`404` if unowned).
- `PUT /workshops/{workshop_id}` — Update workshop metadata and dates while keeping sessions in bounds.
- `DELETE /workshops/{workshop_id}` — Delete an owned workshop and cascade-delete its child records.
- `GET /workshops/{workshop_id}/feedback-qr` — Stream a PNG QR code for `{FRONTEND_BASE_URL}/feedback/{token}`.
- `POST /workshops/{workshop_id}/feedback-token/rotate` — Rotate the public feedback token and invalidate the old token.

### Speakers & Schedule Sessions
- `GET /workshops/{workshop_id}/speakers` — List speakers for an owned workshop.
- `POST /workshops/{workshop_id}/speakers` — Add a speaker to an owned workshop.
- `GET /workshops/{workshop_id}/speakers/{speaker_id}` — Fetch a single speaker in an owned workshop.
- `PUT /workshops/{workshop_id}/speakers/{speaker_id}` — Update a speaker's profile.
- `DELETE /workshops/{workshop_id}/speakers/{speaker_id}` — Delete a speaker (linked sessions retain `speaker_id=null`).
- `GET /workshops/{workshop_id}/sessions` — List ordered schedule sessions for an owned workshop.
- `POST /workshops/{workshop_id}/sessions` — Create a session validated against workshop dates and speaker ownership.
- `GET /workshops/{workshop_id}/sessions/{session_id}` — Fetch a single schedule session.
- `PUT /workshops/{workshop_id}/sessions/{session_id}` — Update a schedule session's times, details, or linked speaker.
- `DELETE /workshops/{workshop_id}/sessions/{session_id}` — Delete a schedule session.

### Participants, Feedback, Imports & Statistics
- `GET /workshops/{workshop_id}/participants` — List participants in an owned workshop.
- `POST /workshops/{workshop_id}/participants` — Add a participant (enforcing unique email per workshop).
- `GET /workshops/{workshop_id}/participants/{participant_id}` — Fetch a single participant.
- `PUT /workshops/{workshop_id}/participants/{participant_id}` — Update participant details or attendance status.
- `DELETE /workshops/{workshop_id}/participants/{participant_id}` — Delete a participant (linked feedback keeps `participant_id=null`).
- `GET /workshops/{workshop_id}/feedback` — List feedback entries for an owned workshop.
- `POST /workshops/{workshop_id}/feedback` — Manually add a feedback entry (`1`–`5` integer ratings).
- `GET /workshops/{workshop_id}/feedback/{feedback_id}` — Fetch a single feedback entry.
- `PUT /workshops/{workshop_id}/feedback/{feedback_id}` — Update a feedback entry.
- `DELETE /workshops/{workshop_id}/feedback/{feedback_id}` — Delete a feedback entry.
- `GET /templates/{entity_type}` — Download a CSV or XLSX template for `participants`, `feedback`, `speakers`, or `sessions`.
- `POST /workshops/{workshop_id}/{entity_type}/preview-import` — Validate a CSV/XLSX upload (<=2 MB, <=5000 rows) and return row errors without saving.
- `POST /workshops/{workshop_id}/{entity_type}/import` — Persist validated CSV/XLSX rows (with optional `import_valid_only=true`).
- `GET /workshops/{workshop_id}/stats` — Return Python-computed attendance, breakdowns, rating averages, and distributions.

### Public Feedback (Unauthenticated)
- `GET /public/feedback/{token}` — Return non-sensitive workshop metadata for participants (`404` if unknown or disabled).
- `POST /public/feedback/{token}` — Submit anonymous feedback (rate-limited, honeypot-protected, HMAC-deduplicated).

### Documents & Versioned Reports
- `GET /workshops/{workshop_id}/documents` — List uploaded reference documents for an owned workshop.
- `POST /workshops/{workshop_id}/documents` — Validate and extract text from a `.pdf`, `.docx`, or `.txt` file (<=5 MB).
- `GET /workshops/{workshop_id}/documents/{doc_id}` — Fetch an uploaded document and its extracted text.
- `PUT /workshops/{workshop_id}/documents/{doc_id}` — Rename (sanitized) or edit extracted text of a document.
- `DELETE /workshops/{workshop_id}/documents/{doc_id}` — Delete an uploaded document.
- `GET /workshops/{workshop_id}/reports` — List all report versions for an owned workshop.
- `POST /workshops/{workshop_id}/reports/generate` — Compute fresh stats, draft narrative via Groq, and save a new report version.
- `GET /reports/{report_id}` — Fetch a single report version.
- `PUT /reports/{report_id}` — Edit report sections, status (`draft`/`reviewed`/`final`), title, or signatory fields.
- `DELETE /reports/{report_id}` — Delete a report version.
- `POST /reports/{report_id}/regenerate` — Regenerate an entire report with fresh stats as a new version while keeping old versions.
- `POST /reports/{report_id}/sections/{section_name}/regenerate` — Regenerate a single report section via Groq (with optional `refresh_stats`).
- `GET /reports/{report_id}/export` — Stream a generated report on demand as `format=docx` or `format=pdf`.

---

## Deployment (Render + Vercel)

### 1. Generate Fresh Cryptographic Secrets

Never reuse development secrets or placeholder strings in production. Generate fresh 32-byte random hex values for `JWT_SECRET` and `FEEDBACK_HASH_SALT`:

**macOS / Linux:**
```bash
openssl rand -hex 32   # run once for JWT_SECRET
openssl rand -hex 32   # run a second time for FEEDBACK_HASH_SALT
```

**Windows (PowerShell or Python):**
```powershell
python -c "import secrets; print(secrets.token_hex(32))"
python -c "import secrets; print(secrets.token_hex(32))"
```

---

### 2. Deploy Backend to Render (`render.yaml`)

The repository includes [render.yaml](render.yaml) at the root.

1. Push your repository to GitHub (confirm `git status` never includes `backend/.env` or `*.db`).
2. In the **Render Dashboard**, choose **New → Blueprint** (or **New → Web Service** pointed at the repo with Root Directory `backend`).
3. Verify the build & start settings:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
4. Configure **Environment Variables** on the Render service:
   - `JWT_SECRET` — Fresh 64-char hex secret from Step 1 (required; no default).
   - `FEEDBACK_HASH_SALT` — Fresh 64-char hex secret from Step 1 (separate from `JWT_SECRET`).
   - `GROQ_API_KEY` — Your Groq API key (`gsk_...`).
   - `SQLITE_DB_PATH` — `/var/data/eventscribe.db` (matches the persistent disk mount).
   - `DATABASE_URL` — `sqlite:////var/data/eventscribe.db`
   - `CORS_ORIGINS` — Your deployed Vercel URL, e.g. `https://your-app.vercel.app` (comma-separated if adding a custom domain; avoid `*`).
   - `FRONTEND_BASE_URL` — `https://your-app.vercel.app` (used when generating public feedback URLs & QR codes).
   - `SEED_DEMO` — Keep `false` in production (set `true` only if you intentionally want startup demo data seeded).

#### Note on SQLite Persistence on Render
- Render's **Free** web-service tier uses an **ephemeral filesystem**: any SQLite file stored locally is **erased whenever the service sleeps, restarts, or redeploys**.
- To persist workshops, reports, and users across deploys, use a **Starter** (or higher) Render instance with a **Persistent Disk** mounted at `/var/data` (configured in `render.yaml`) and set `SQLITE_DB_PATH=/var/data/eventscribe.db` (or `DATABASE_URL=sqlite:////var/data/eventscribe.db`).
- Keep `--workers 1` (single Uvicorn worker, the default above) so SQLite does not hit multi-process write-lock contention.

---

### 3. Deploy Frontend to Vercel (`frontend/vercel.json`)

The `frontend/vercel.json` file configures SPA client-side routing (`/(.*) -> /index.html`) so direct visits to `/dashboard`, `/workshops/:id`, or `/feedback/:token` work without 404s.

1. In **Vercel**, import the repository and set **Root Directory** to `frontend`.
2. Framework Preset: **Vite** (Build Command: `npm run build`, Output Directory: `dist`).
3. Add the single required Environment Variable:
   - `VITE_API_URL` = `https://your-eventscribe-api.onrender.com` (your Render backend URL, with **no trailing slash**).
4. Deploy, then copy the final `https://*.vercel.app` domain back into Render's `CORS_ORIGINS` and `FRONTEND_BASE_URL` environment variables and trigger a backend redeploy if needed.
