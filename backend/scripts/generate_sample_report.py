"""Generate a real Groq-drafted report and write sample_report.docx and sample_report.pdf."""

import json
import os
from pathlib import Path
import re
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from app.ai.groq_client import GroqClient
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import User, Workshop
from app.routes.reports import _create_report_version, _load_workshop_ai_inputs
from app.services.report_builder import build_docx_report_bytes, build_pdf_report_bytes

DEMO_EMAIL = "demo.organizer@eventscribe.local"


def _collect_numbers(obj) -> set[str]:
    nums: set[str] = set()
    if isinstance(obj, bool):
        return nums
    if isinstance(obj, (int, float)):
        nums.add(str(obj))
        if isinstance(obj, float):
            if obj.is_integer():
                nums.add(str(int(obj)))
            nums.add(f"{obj:.1f}")
            nums.add(f"{obj:.2f}")
    elif isinstance(obj, dict):
        for val in obj.values():
            nums.update(_collect_numbers(val))
    elif isinstance(obj, list):
        for item in obj:
            nums.update(_collect_numbers(item))
    return nums


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    api_key = (settings.GROQ_API_KEY or os.getenv("GROQ_API_KEY", "")).strip()
    if not api_key or api_key == "your_groq_api_key_here":
        print(
            "ERROR: GROQ_API_KEY is missing or still set to the placeholder value. "
            "Set a valid GROQ_API_KEY in backend/.env and re-run."
        )
        return 1

    db = SessionLocal()
    try:
        organizer = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if not organizer:
            print(
                f"ERROR: Demo organizer ({DEMO_EMAIL}) not found. "
                "Run `python scripts/seed_demo_data.py` first."
            )
            return 1

        workshop = (
            db.query(Workshop)
            .filter(Workshop.owner_id == organizer.id)
            .order_by(Workshop.id.asc())
            .first()
        )
        if not workshop:
            print("ERROR: Demo workshop not found. Run `python scripts/seed_demo_data.py` first.")
            return 1

        report = _create_report_version(
            workshop=workshop,
            db=db,
            groq_client=GroqClient(),
            signatory_name=organizer.full_name,
            signatory_title="Workshop Coordinator",
        )

        speakers, sessions, _, _ = _load_workshop_ai_inputs(workshop, db)
        docx_bytes = build_docx_report_bytes(
            report=report,
            workshop=workshop,
            speakers=speakers,
            sessions=sessions,
        )
        pdf_bytes = build_pdf_report_bytes(
            report=report,
            workshop=workshop,
            speakers=speakers,
            sessions=sessions,
        )

        out_dir = BACKEND_DIR / "sample_output"
        out_dir.mkdir(parents=True, exist_ok=True)
        docx_path = out_dir / "sample_report.docx"
        pdf_path = out_dir / "sample_report.pdf"
        docx_path.write_bytes(docx_bytes)
        pdf_path.write_bytes(pdf_bytes)

        print(f"Generated Report ID: {report.id} (version {report.version})")
        print(f"AI Model Used      : {report.ai_model_used}")
        print(f"DOCX Written       : {docx_path} ({len(docx_bytes)} bytes)")
        print(f"PDF Written        : {pdf_path} ({len(pdf_bytes)} bytes)")

        print("\n=== STATS SNAPSHOT ===")
        print(json.dumps(report.stats_snapshot, indent=2))

        stats_nums = _collect_numbers(report.stats_snapshot)
        text_parts = []
        for key, val in (report.sections or {}).items():
            if isinstance(val, str):
                text_parts.append((key, val))
            elif isinstance(val, list):
                for item in val:
                    if isinstance(item, dict) and isinstance(item.get("polished_bio"), str):
                        text_parts.append((f"{key}:{item.get('name')}", item["polished_bio"]))

        print("\n=== NUMBERS IN TEXT NOT MATCHING STATS_SNAPSHOT ===")
        mismatches = []
        for label, text in text_parts:
            for m in re.finditer(r"\b\d+(?:\.\d+)?%?", text):
                token = m.group(0)
                if token.rstrip("%") not in stats_nums:
                    start = max(0, m.start() - 30)
                    end = min(len(text), m.end() + 30)
                    mismatches.append((label, token, text[start:end].replace("\n", " ")))

        if not mismatches:
            print("None! Every number in the generated text matched stats_snapshot.")
        else:
            for label, tok, snip in mismatches:
                print(f"  [{label}] '{tok}' -> ...{snip}...")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
