"""End-to-end verification script running the full EventScribe flow against a live HTTP server.

Uses a throwaway SQLite database in a temporary directory and never touches eventscribe.db.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Dict, Optional

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
import httpx

load_dotenv(BACKEND_DIR / ".env")


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _has_real_groq_key() -> bool:
    key = os.getenv("GROQ_API_KEY", "").strip()
    return bool(key and key != "your_groq_api_key_here")


class _MockGroqClient:
    """Deterministic mock GroqClient used only when GROQ_API_KEY is not configured."""

    def generate_validated_json(
        self,
        *,
        messages: list[dict[str, str]],
        validator: Callable[[Dict[str, Any]], Dict[str, Any]],
    ) -> tuple[Dict[str, Any], str]:
        user_msg = "\n".join(m.get("content", "") for m in messages)
        if '"executive_summary"' in user_msg:
            parsed = {
                "executive_summary": (
                    "The workshop engaged registered participants across structured technical sessions."
                ),
                "objectives_and_scope": (
                    "The workshop aimed to provide hands-on exposure to modern cloud tooling."
                ),
                "session_highlights": (
                    "Sessions combined foundational talks with guided practical exercises."
                ),
                "feedback_analysis": (
                    "Collected participant ratings indicate positive reception across evaluation criteria."
                ),
                "key_outcomes": (
                    "Participants completed the scheduled modules as outlined in the agenda."
                ),
                "recommendations": (
                    "Future workshops may allocate additional time for extended lab exercises."
                ),
                "speaker_bios": [
                    {
                        "speaker_id": 1,
                        "name": "Dr. Priya Nair",
                        "polished_bio": "Dr. Priya Nair serves as Senior Systems Architect at CloudWorks.",
                    }
                ],
            }
        else:
            parsed = {
                "executive_summary": "Updated summary drafted cleanly for verification."
            }
        return validator(parsed), "mocked-groq-client"


def _serve_throwaway(port: int, db_path: str, mock_groq: bool) -> None:
    """Run an isolated FastAPI/Uvicorn server against a throwaway SQLite DB."""
    import uvicorn

    os.environ["DATABASE_URL"] = f"sqlite:///{Path(db_path).resolve().as_posix()}"
    if not os.getenv("JWT_SECRET", "").strip():
        os.environ["JWT_SECRET"] = secrets.token_urlsafe(32)
    if not os.getenv("FEEDBACK_HASH_SALT", "").strip():
        os.environ["FEEDBACK_HASH_SALT"] = secrets.token_urlsafe(24)
    os.environ["RATE_LIMIT_ENABLED"] = "false"

    from app.ai.groq_client import get_groq_client
    from app.core.config import get_settings
    from app.core.database import create_db_engine, init_db
    import app.core.database as db_mod
    from app.main import create_app

    get_settings.cache_clear()
    engine = create_db_engine(os.environ["DATABASE_URL"])
    db_mod.engine = engine
    db_mod.SessionLocal.configure(bind=engine)
    init_db(engine)

    app = create_app()
    if mock_groq:
        mock_client = _MockGroqClient()
        app.dependency_overrides[get_groq_client] = lambda: mock_client

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def _launch_throwaway_subprocess(temp_dir: Path, use_real_groq: bool) -> tuple[subprocess.Popen, str]:
    db_file = (temp_dir / "e2e_throwaway.db").resolve()
    port = _find_free_port()
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--serve-throwaway",
        "--port",
        str(port),
        "--db-path",
        str(db_file),
    ]
    if not use_real_groq:
        cmd.append("--mock-groq")

    proc = subprocess.Popen(
        cmd,
        cwd=str(BACKEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30.0
    with httpx.Client(trust_env=False, timeout=2.0) as health_client:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise RuntimeError(
                    f"Throwaway server exited prematurely ({proc.returncode}): {out}"
                )
            try:
                resp = health_client.get(f"{base_url}/health")
                if resp.status_code == 200:
                    return proc, base_url
            except httpx.HTTPError:
                time.sleep(0.25)

    proc.terminate()
    out = ""
    try:
        out, _ = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    raise RuntimeError(f"Timed out waiting for throwaway uvicorn server to start. Output:\n{out}")


def main() -> int:
    parser = argparse.ArgumentParser(description="EventScribe E2E verification script.")
    parser.add_argument(
        "--base-url",
        default="",
        help="Optional base URL of an externally running backend (must use a throwaway DB).",
    )
    parser.add_argument("--serve-throwaway", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--db-path", default="", help=argparse.SUPPRESS)
    parser.add_argument("--mock-groq", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.serve_throwaway:
        _serve_throwaway(port=args.port, db_path=args.db_path, mock_groq=args.mock_groq)
        return 0

    real_groq = _has_real_groq_key()
    if real_groq:
        print("INFO: GROQ_API_KEY detected — report generation will use real Groq API.")
    else:
        print("INFO: GROQ_API_KEY not set — report generation will use mocked Groq client.")

    temp_ctx: Optional[tempfile.TemporaryDirectory] = None
    proc: Optional[subprocess.Popen] = None
    results: list[tuple[str, bool, str]] = []

    def record(step_name: str, ok: bool, detail: str = "") -> None:
        status = "PASS" if ok else "FAIL"
        results.append((step_name, ok, detail))
        suffix = f" — {detail}" if detail else ""
        print(f"[{status}] {step_name}{suffix}")

    try:
        if args.base_url.strip():
            base_url = args.base_url.strip().rstrip("/")
            print(f"INFO: Targeting external backend at {base_url}")
        else:
            temp_ctx = tempfile.TemporaryDirectory(prefix="eventscribe_e2e_", ignore_cleanup_errors=True)
            temp_path = Path(temp_ctx.name)
            print(f"INFO: Launching throwaway backend with temp DB under {temp_path}")
            proc, base_url = _launch_throwaway_subprocess(temp_path, use_real_groq=real_groq)

        with httpx.Client(base_url=base_url, timeout=90.0, trust_env=False) as client:
            # 1. Health check
            r = client.get("/health")
            record("Health check", r.status_code == 200 and r.json().get("status") == "ok", f"status={r.status_code}")

            # 2. Register
            email = f"e2e_{secrets.token_hex(4)}@example.com"
            password = f"E2ePass!{secrets.token_hex(4)}"
            r = client.post(
                "/auth/register",
                json={
                    "email": email,
                    "full_name": "E2E Organizer",
                    "organization": "Department of Computer Science",
                    "password": password,
                },
            )
            record("Register organizer", r.status_code == 201 and "access_token" in r.json(), f"status={r.status_code}")

            # 3. Login
            r = client.post("/auth/login", json={"email": email, "password": password})
            login_ok = r.status_code == 200 and "access_token" in r.json()
            record("Login organizer", login_ok, f"status={r.status_code}")
            if not login_ok:
                return 1
            headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

            # 4. Create workshop
            start_dt = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
            end_dt = start_dt + timedelta(days=1)
            r = client.post(
                "/workshops",
                headers=headers,
                json={
                    "title": "E2E Verification Cloud & AI Workshop",
                    "subtitle": "Automated Pipeline Check",
                    "category": "Technical Workshop",
                    "mode": "hybrid",
                    "organizer_department": "CSE",
                    "institution_name": "EventScribe Test Institute",
                    "venue": "Seminar Hall A",
                    "start_date": start_dt.isoformat(),
                    "end_date": end_dt.isoformat(),
                    "objectives": "Demonstrate cloud deployment and automated reporting.",
                    "feedback_enabled": True,
                },
            )
            ws_ok = r.status_code == 201
            record("Create workshop", ws_ok, f"status={r.status_code}")
            if not ws_ok:
                return 1
            workshop = r.json()
            ws_id = workshop["id"]
            feedback_token = workshop["feedback_token"]

            # 5. Add speaker
            r = client.post(
                f"/workshops/{ws_id}/speakers",
                headers=headers,
                json={
                    "name": "Dr. Priya Nair",
                    "title": "Senior Systems Architect",
                    "organization": "CloudWorks",
                    "expertise": "Distributed Systems",
                    "bio": "10 years building resilient backend services.",
                },
            )
            sp_ok = r.status_code == 201
            record("Add speaker", sp_ok, f"status={r.status_code}")
            speaker_id = r.json()["id"] if sp_ok else None

            # 6. Add session
            r = client.post(
                f"/workshops/{ws_id}/sessions",
                headers=headers,
                json={
                    "title": "Observability & Automated Reporting",
                    "session_type": "keynote",
                    "speaker_id": speaker_id,
                    "start_time": (start_dt + timedelta(hours=1)).isoformat(),
                    "end_time": (start_dt + timedelta(hours=2, minutes=30)).isoformat(),
                    "location": "Seminar Hall A",
                    "description": "Hands-on walkthrough of telemetry and structured reporting.",
                },
            )
            record("Add session", r.status_code == 201, f"status={r.status_code}")

            # 7. Import participants from CSV
            participants_csv = (
                "full_name,email,department,year_of_study,institution,role,registered,attended\n"
                "Aarav Sharma,aarav@test.edu,CSE,3rd Year,Test Institute,student,true,true\n"
                "Diya Verma,diya@test.edu,ECE,2nd Year,Test Institute,student,true,true\n"
                "Rohan Gupta,rohan@test.edu,CSE,4th Year,Test Institute,student,true,false\n"
            )
            r = client.post(
                f"/workshops/{ws_id}/participants/import",
                headers=headers,
                files={"file": ("participants.csv", participants_csv.encode("utf-8"), "text/csv")},
            )
            p_imp_ok = r.status_code == 200 and r.json().get("imported_count") == 3
            record(
                "Import participants CSV",
                p_imp_ok,
                f"imported={r.json().get('imported_count') if r.status_code == 200 else r.status_code}",
            )

            # 8. Import feedback from CSV
            feedback_csv = (
                "overall_rating,content_rating,speaker_rating,organization_rating,would_recommend,comments,highlights,suggestions\n"
                "5,5,5,4,true,Excellent session pacing,Live architecture demo,Share slides early\n"
                "4,4,5,4,true,Clear explanations,Practical examples,More Q&A time\n"
            )
            r = client.post(
                f"/workshops/{ws_id}/feedback/import",
                headers=headers,
                files={"file": ("feedback.csv", feedback_csv.encode("utf-8"), "text/csv")},
            )
            f_imp_ok = r.status_code == 200 and r.json().get("imported_count") == 2
            record(
                "Import feedback CSV",
                f_imp_ok,
                f"imported={r.json().get('imported_count') if r.status_code == 200 else r.status_code}",
            )

            # 9. Submit public feedback with token
            r_info = client.get(f"/public/feedback/{feedback_token}")
            r_sub = client.post(
                f"/public/feedback/{feedback_token}",
                json={
                    "overall_rating": 5,
                    "content_rating": 4,
                    "speaker_rating": 5,
                    "organization_rating": 5,
                    "would_recommend": True,
                    "comments": "Very informative public feedback test submission.",
                },
            )
            pub_ok = r_info.status_code == 200 and r_sub.status_code == 201 and r_sub.json().get("accepted") is True
            record("Submit public feedback", pub_ok, f"get={r_info.status_code}, post={r_sub.status_code}")

            # 10. View stats
            r = client.get(f"/workshops/{ws_id}/stats", headers=headers)
            stats_ok = (
                r.status_code == 200
                and r.json().get("registered_count") == 3
                and r.json().get("attended_count") == 2
                and r.json().get("feedback_count") == 3
            )
            record(
                "View stats",
                stats_ok,
                f"reg={r.json().get('registered_count')}, att={r.json().get('attended_count')}, fb={r.json().get('feedback_count')}"
                if r.status_code == 200
                else f"status={r.status_code}",
            )

            # 11. Generate report
            r = client.post(
                f"/workshops/{ws_id}/reports/generate",
                headers=headers,
                json={"signatory_name": "E2E Organizer", "signatory_title": "Coordinator"},
            )
            rep_ok = r.status_code == 201 and "sections" in r.json()
            mode_note = "real Groq" if real_groq else "mocked Groq"
            detail = f"status={r.status_code} ({mode_note})"
            if not rep_ok:
                detail = f"status={r.status_code} ({mode_note}): {r.text[:240]}"
            record("Generate report", rep_ok, detail)
            if not rep_ok:
                return 1
            report_id = r.json()["id"]

            # 12. Edit a section
            edited_summary = "Edited executive summary confirmed by E2E verification."
            r = client.put(
                f"/reports/{report_id}",
                headers=headers,
                json={
                    "status": "reviewed",
                    "sections": {"executive_summary": edited_summary},
                },
            )
            edit_ok = (
                r.status_code == 200
                and r.json().get("status") == "reviewed"
                and r.json().get("sections", {}).get("executive_summary") == edited_summary
            )
            record("Edit report section", edit_ok, f"status={r.status_code}")

            # 13. Export DOCX
            r = client.get(f"/reports/{report_id}/export", headers=headers, params={"format": "docx"})
            docx_ok = r.status_code == 200 and r.content[:2] == b"PK" and len(r.content) > 1000
            record("Export DOCX", docx_ok, f"status={r.status_code}, bytes={len(r.content)}")

            # 14. Export PDF
            r = client.get(f"/reports/{report_id}/export", headers=headers, params={"format": "pdf"})
            pdf_ok = r.status_code == 200 and r.content[:5] == b"%PDF-" and len(r.content) > 1000
            record("Export PDF", pdf_ok, f"status={r.status_code}, bytes={len(r.content)}")

    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        if temp_ctx is not None:
            temp_ctx.cleanup()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\nE2E Summary: {passed}/{total} steps passed.")
    return 0 if passed == total and total > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
