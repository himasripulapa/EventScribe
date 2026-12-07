"""Idempotent seed script populating one realistic demo workshop for EventScribe."""

from datetime import datetime, timezone
from pathlib import Path
import secrets
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from app.core.database import SessionLocal, init_db
from app.core.security import hash_password
from app.models import (
    Feedback,
    Participant,
    Session as WorkshopSession,
    Speaker,
    UploadedDocument,
    User,
    Workshop,
)

DEMO_EMAIL = "demo.organizer@eventscribe.local"


def seed_demo() -> int:
    """Create the demo organizer and workshop if absent; safe to run multiple times."""
    init_db()
    db = SessionLocal()
    try:
        existing_user = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if existing_user:
            existing_workshop = (
                db.query(Workshop)
                .filter(Workshop.owner_id == existing_user.id)
                .order_by(Workshop.id.asc())
                .first()
            )
            print(f"Demo organizer already exists ({DEMO_EMAIL}); skipping seed.")
            if existing_workshop:
                print(
                    f"Existing demo workshop ID: {existing_workshop.id} "
                    f"('{existing_workshop.title}')"
                )
            return 0

        demo_password = f"Demo!{secrets.token_hex(6)}"
        organizer = User(
            email=DEMO_EMAIL,
            full_name="Dr. Kavita Krishnan",
            organization="National Institute of Technology",
            hashed_password=hash_password(demo_password),
        )
        db.add(organizer)
        db.flush()

        workshop = Workshop(
            owner_id=organizer.id,
            title="National Workshop on Cloud-Native Systems & Applied AI",
            subtitle="From Resilient Microservices to Observable LLM Pipelines",
            description=(
                "A two-day technical workshop introducing engineering students and faculty "
                "to containerized microservices, OpenTelemetry observability, and practical "
                "LLM evaluation workflows."
            ),
            objectives=(
                "1. Teach container orchestration and health-check patterns.\n"
                "2. Demonstrate OpenTelemetry distributed tracing and Prometheus dashboards.\n"
                "3. Guide participants through building and evaluating structured LLM workflows."
            ),
            category="Technical Workshop",
            organizer_department="CSE",
            institution_name="National Institute of Technology",
            venue="Main Auditorium & Computing Lab 2",
            mode="hybrid",
            start_date=datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc),
            end_date=datetime(2026, 11, 21, 17, 0, tzinfo=timezone.utc),
            target_audience="Undergraduate & Postgraduate Engineering Students and Faculty",
            feedback_enabled=True,
        )
        db.add(workshop)
        db.flush()

        sp1 = Speaker(
            workshop_id=workshop.id,
            name="Arjun Mehta",
            title="Principal Platform Engineer",
            organization="ScaleGrid Systems",
            email="arjun.mehta@scalegrid.example",
            bio=(
                "Arjun Mehta leads cloud platform reliability at ScaleGrid Systems with "
                "12 years of experience in Kubernetes, distributed tracing, and production SRE."
            ),
            expertise="Kubernetes, OpenTelemetry, Distributed Systems",
        )
        sp2 = Speaker(
            workshop_id=workshop.id,
            name="Dr. Elena Rostova",
            title="Applied AI Lead",
            organization="Veritas Research Labs",
            email="elena.rostova@veritas.example",
            bio=(
                "Dr. Elena Rostova directs applied machine learning engineering at Veritas "
                "Research Labs, specializing in structured LLM outputs and evaluation harnesses."
            ),
            expertise="Applied LLMs, Evaluation, Python Backend Systems",
        )
        db.add_all([sp1, sp2])
        db.flush()

        sessions = [
            WorkshopSession(
                workshop_id=workshop.id,
                speaker_id=sp1.id,
                title="Keynote: Architecting Resilient Cloud-Native Services",
                description="Core principles of fault tolerance, timeouts, and observability.",
                session_type="keynote",
                start_time=datetime(2026, 11, 20, 9, 30, tzinfo=timezone.utc),
                end_time=datetime(2026, 11, 20, 11, 0, tzinfo=timezone.utc),
                location="Main Auditorium",
                sort_order=1,
            ),
            WorkshopSession(
                workshop_id=workshop.id,
                speaker_id=sp1.id,
                title="Hands-on Lab: OpenTelemetry Tracing & Prometheus Metrics",
                description="Instrumenting FastAPI services and inspecting live traces.",
                session_type="hands-on",
                start_time=datetime(2026, 11, 20, 13, 30, tzinfo=timezone.utc),
                end_time=datetime(2026, 11, 20, 16, 30, tzinfo=timezone.utc),
                location="Computing Lab 2",
                sort_order=2,
            ),
            WorkshopSession(
                workshop_id=workshop.id,
                speaker_id=sp2.id,
                title="Technical Talk: Structured LLM Workflows Without Hallucinations",
                description="Schema validation, prompt boundaries, and deterministic analytics.",
                session_type="talk",
                start_time=datetime(2026, 11, 21, 9, 30, tzinfo=timezone.utc),
                end_time=datetime(2026, 11, 21, 11, 30, tzinfo=timezone.utc),
                location="Main Auditorium",
                sort_order=3,
            ),
            WorkshopSession(
                workshop_id=workshop.id,
                speaker_id=sp2.id,
                title="Capstone Panel & Project Review",
                description="Participant Q&A and architecture review panel.",
                session_type="panel",
                start_time=datetime(2026, 11, 21, 14, 0, tzinfo=timezone.utc),
                end_time=datetime(2026, 11, 21, 16, 0, tzinfo=timezone.utc),
                location="Main Auditorium",
                sort_order=4,
            ),
        ]
        db.add_all(sessions)

        # 12 participants across CSE, ECE, IT, MECH; 9 attended, 3 absent
        participant_specs = [
            ("Aarav Sharma", "aarav.sharma@nit.example", "CSE", "3rd Year", "NIT", "student", True, True),
            ("Diya Patel", "diya.patel@nit.example", "CSE", "3rd Year", "NIT", "student", True, True),
            ("Kabir Rao", "kabir.rao@nit.example", "CSE", "4th Year", "NIT", "student", True, True),
            ("Meera Iyer", "meera.iyer@nit.example", "CSE", "4th Year", "NIT", "student", True, False),
            ("Rohan Das", "rohan.das@nit.example", "CSE", "2nd Year", "NIT", "student", True, True),
            ("Sneha Nair", "sneha.nair@nit.example", "ECE", "3rd Year", "NIT", "student", True, True),
            ("Vikram Joshi", "vikram.joshi@nit.example", "ECE", "4th Year", "NIT", "student", True, True),
            ("Ananya Verma", "ananya.verma@nit.example", "ECE", "2nd Year", "NIT", "student", True, False),
            ("Karthik Menon", "karthik.menon@nit.example", "IT", "3rd Year", "IIIT", "student", True, True),
            ("Neha Kulkarni", "neha.kulkarni@nit.example", "IT", "4th Year", "IIIT", "student", True, True),
            ("Prof. Suresh Babu", "suresh.babu@nit.example", "MECH", "Faculty", "NIT", "faculty", True, True),
            ("Pooja Hegde", "pooja.hegde@nit.example", "MECH", "3rd Year", "NIT", "student", True, False),
        ]
        participants = [
            Participant(
                workshop_id=workshop.id,
                full_name=name,
                email=email,
                department=dept,
                year_of_study=year,
                institution=inst,
                role=role,
                registered=reg,
                attended=att,
            )
            for name, email, dept, year, inst, role, reg, att in participant_specs
        ]
        db.add_all(participants)

        # 8 feedback entries with known ratings
        feedback_specs = [
            (5, 5, 5, 5, True, "Outstanding hands-on OpenTelemetry lab and structured LLM walkthrough.", "Live Prometheus dashboard demo", None),
            (5, 5, 5, 4, True, "Both speakers explained trade-offs clearly with practical examples.", "Tracing FastAPI endpoints", "Share slide decks earlier."),
            (4, 5, 5, 4, True, "Great technical depth on schema validation and observability.", "Capstone architecture review", None),
            (4, 4, 4, 4, True, "Well-organized two-day schedule with helpful lab assistants.", "Container debugging exercises", "Provide extra 30 minutes for lab 2."),
            (5, 4, 5, 5, True, "Learned practical SRE patterns I can apply in my final-year project.", "Resilient microservice patterns", None),
            (4, 4, 4, 3, True, "Content was strong, though Wi-Fi in Computing Lab 2 slowed down briefly.", "OpenTelemetry instrumentation", "Test lab Wi-Fi capacity in advance."),
            (3, 4, 4, 4, False, "Helpful topics, but the afternoon session moved fast for 2nd-year students.", "Clear keynote overview", "Publish a pre-workshop Docker setup guide."),
            (5, 5, 5, 4, True, "Very practical workshop bridging backend engineering and applied AI.", "End-to-end evaluation examples", None),
        ]
        feedback_rows = [
            Feedback(
                workshop_id=workshop.id,
                overall_rating=ov,
                content_rating=ct,
                speaker_rating=sp_r,
                organization_rating=org_r,
                would_recommend=rec,
                comments=comm,
                highlights=hl,
                suggestions=sug,
                source="manual",
            )
            for ov, ct, sp_r, org_r, rec, comm, hl, sug in feedback_specs
        ]
        db.add_all(feedback_rows)

        brochure_text = (
            "Event Brief: National Workshop on Cloud-Native Systems & Applied AI. "
            "Organized by CSE at National Institute of Technology. "
            "Focus areas: container orchestration, OpenTelemetry tracing, Prometheus metrics, "
            "and structured LLM output validation."
        )
        db.add(
            UploadedDocument(
                workshop_id=workshop.id,
                original_filename="workshop_brochure.txt",
                content_type="text/plain",
                file_size_bytes=len(brochure_text.encode("utf-8")),
                extracted_text=brochure_text,
                char_count=len(brochure_text),
            )
        )

        db.commit()

        print("=== EventScribe Demo Data Seeded ===")
        print(f"Organizer Email   : {DEMO_EMAIL}")
        print(f"Organizer Password: {demo_password}")
        print(f"Workshop ID       : {workshop.id} ({workshop.title})")
        print(f"Feedback Token    : {workshop.feedback_token}")
        print("Counts            : 2 speakers, 4 sessions, 12 participants (9 attended), 8 feedback entries")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(seed_demo())
