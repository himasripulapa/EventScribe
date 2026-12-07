"""Stage 7 tests: Automatic app.routes 401/404 ownership sweep and demo seed idempotency."""

import json

from fastapi.routing import APIRoute
import httpx

from app.ai.groq_client import GroqClient, get_groq_client
from app.core.config import get_settings


def _register_and_headers(client, email: str, full_name: str = "Organizer"):
    resp = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _discover_scoped_routes(app):
    """Automatically collect all (method, path) routes scoped by workshop_id, report_id, or doc_id."""
    discovered = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            for method in sorted(route.methods):
                discovered.append((method, route.path))
        elif hasattr(route, "effective_route_contexts"):
            for ctx in route.effective_route_contexts():
                for method in sorted(ctx.methods):
                    discovered.append((method, ctx.path))

    scoped = [
        (method, path)
        for method, path in discovered
        if method in {"GET", "POST", "PUT", "PATCH", "DELETE"}
        and any(
            param in path
            for param in ("{workshop_id}", "{report_id}", "{doc_id}")
        )
    ]
    return scoped


def test_automatic_ownership_sweep_401_and_404(client, monkeypatch):
    """Every workshop/report/document-scoped route in app.routes returns 401 unauth and 404 for another user."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_mock_key_value")
    get_settings.cache_clear()

    owner_headers = _register_and_headers(client, "sweep_owner@uni.edu", "Owner")
    other_headers = _register_and_headers(client, "sweep_other@uni.edu", "Other")

    # Create full set of resources owned by Owner
    w = client.post(
        "/workshops",
        json={
            "title": "Sweep Target Workshop",
            "start_date": "2026-12-15",
            "end_date": "2026-12-16",
        },
        headers=owner_headers,
    ).json()
    wid = w["id"]

    sp = client.post(
        f"/workshops/{wid}/speakers",
        json={"name": "Dr. Speaker"},
        headers=owner_headers,
    ).json()
    sess = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": sp["id"],
            "title": "Session One",
            "start_time": "2026-12-15T10:00:00Z",
            "end_time": "2026-12-15T11:00:00Z",
        },
        headers=owner_headers,
    ).json()
    part = client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "Participant One", "email": "p1@uni.edu"},
        headers=owner_headers,
    ).json()
    fb = client.post(
        f"/workshops/{wid}/feedback",
        json={
            "overall_rating": 5,
            "content_rating": 5,
            "speaker_rating": 5,
            "organization_rating": 5,
        },
        headers=owner_headers,
    ).json()
    doc = client.post(
        f"/workshops/{wid}/documents",
        files={"file": ("notes.txt", b"Workshop notes text", "text/plain")},
        headers=owner_headers,
    ).json()

    def ok_handler(_request: httpx.Request) -> httpx.Response:
        content = json.dumps(
            {
                "executive_summary": "Summary",
                "background_and_objectives": "Background",
                "key_outcomes": "Outcomes",
                "feedback_themes": "Themes",
                "recommendations": "Recommendations",
                "conclusion": "Conclusion",
                "speaker_bios": [
                    {"speaker_id": sp["id"], "name": sp["name"], "polished_bio": "Bio"}
                ],
            }
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client.app.dependency_overrides[get_groq_client] = lambda: GroqClient(
        sleep_fn=lambda _s: None,
        transport=httpx.MockTransport(ok_handler),
    )
    rep = client.post(f"/workshops/{wid}/reports/generate", headers=owner_headers).json()

    scoped_routes = _discover_scoped_routes(client.app)
    assert len(scoped_routes) >= 35, f"Expected >= 35 scoped routes, found {len(scoped_routes)}"

    def build_request_kwargs(method: str, raw_path: str):
        url = raw_path.format(
            workshop_id=wid,
            speaker_id=sp["id"],
            session_id=sess["id"],
            participant_id=part["id"],
            feedback_id=fb["id"],
            doc_id=doc["id"],
            report_id=rep["id"],
            entity_type="participants",
            section_name="conclusion",
        )
        kwargs = {}
        if raw_path.endswith("/export"):
            kwargs["params"] = {"format": "docx"}
        elif raw_path.endswith("/preview-import") or raw_path.endswith("/import"):
            kwargs["files"] = {"file": ("p.csv", b"full_name\nAlice\n", "text/csv")}
        elif raw_path.endswith("/documents") and method == "POST":
            kwargs["files"] = {"file": ("doc.txt", b"Sample text", "text/plain")}
        elif method in ("POST", "PUT"):
            if raw_path.endswith("/speakers") or "/speakers/" in raw_path:
                kwargs["json"] = {"name": "New Speaker"}
            elif raw_path.endswith("/sessions") or "/sessions/" in raw_path:
                kwargs["json"] = {
                    "title": "New Session",
                    "start_time": "2026-12-15T12:00:00Z",
                    "end_time": "2026-12-15T13:00:00Z",
                }
            elif raw_path.endswith("/participants") or "/participants/" in raw_path:
                kwargs["json"] = {"full_name": "Another Person"}
            elif raw_path.endswith("/feedback") or "/feedback/" in raw_path:
                kwargs["json"] = {
                    "overall_rating": 4,
                    "content_rating": 4,
                    "speaker_rating": 4,
                    "organization_rating": 4,
                }
            elif "/documents/" in raw_path:
                kwargs["json"] = {"original_filename": "renamed.txt"}
            elif raw_path == "/workshops/{workshop_id}":
                kwargs["json"] = {"title": "Renamed Workshop"}
            elif raw_path == "/reports/{report_id}":
                kwargs["json"] = {"status": "reviewed"}
            else:
                kwargs["json"] = {}
        return url, kwargs

    for method, raw_path in scoped_routes:
        url, req_kwargs = build_request_kwargs(method, raw_path)

        # 1. Unauthenticated request must return 401
        unauth_resp = client.request(method, url, **req_kwargs)
        assert unauth_resp.status_code == 401, (
            f"Expected 401 unauthenticated for {method} {raw_path}, got {unauth_resp.status_code}"
        )

        # 2. Second user accessing Owner's resource must return 404 (not 403 or 200)
        other_resp = client.request(method, url, headers=other_headers, **req_kwargs)
        assert other_resp.status_code == 404, (
            f"Expected 404 ownership isolation for {method} {raw_path}, got {other_resp.status_code}: {other_resp.text}"
        )


def test_seed_demo_data_is_idempotent_and_preserves_other_users(db_session, monkeypatch):
    """seed_demo_data creates exact expected counts, skips cleanly on re-run, and leaves other users untouched."""
    from datetime import datetime, timezone
    from app.core.security import hash_password
    from app.models import Feedback, Participant, Session as WorkshopSession, Speaker, User, Workshop
    import scripts.seed_demo_data as seed_mod

    # Pre-existing unrelated user & workshop
    other_user = User(
        email="unrelated@uni.edu",
        full_name="Unrelated User",
        hashed_password=hash_password("StrongPassword123!"),
    )
    db_session.add(other_user)
    db_session.flush()
    other_w = Workshop(
        owner_id=other_user.id,
        title="Existing Private Workshop",
        start_date=datetime(2026, 12, 1, tzinfo=timezone.utc),
        end_date=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    db_session.add(other_w)
    db_session.commit()

    # Point seed_demo_data at our isolated test DB session
    class _NoCloseSessionProxy:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, item):
            return getattr(self._inner, item)

        def close(self):
            pass

    monkeypatch.setattr(seed_mod, "init_db", lambda: None)
    monkeypatch.setattr(seed_mod, "SessionLocal", lambda: _NoCloseSessionProxy(db_session))

    assert seed_mod.seed_demo() == 0
    demo_user = db_session.query(User).filter(User.email == seed_mod.DEMO_EMAIL).first()
    assert demo_user is not None

    demo_w = db_session.query(Workshop).filter(Workshop.owner_id == demo_user.id).first()
    assert demo_w is not None
    assert db_session.query(Speaker).filter(Speaker.workshop_id == demo_w.id).count() == 2
    assert db_session.query(WorkshopSession).filter(WorkshopSession.workshop_id == demo_w.id).count() == 4
    parts = db_session.query(Participant).filter(Participant.workshop_id == demo_w.id).all()
    assert len(parts) == 12
    assert sum(1 for p in parts if p.attended) == 9
    assert db_session.query(Feedback).filter(Feedback.workshop_id == demo_w.id).count() == 8

    # Second run skips cleanly and preserves counts and unrelated user's workshop
    assert seed_mod.seed_demo() == 0
    assert db_session.query(User).count() == 2
    assert db_session.query(Workshop).filter(Workshop.owner_id == other_user.id).count() == 1
    assert db_session.query(Participant).filter(Participant.workshop_id == demo_w.id).count() == 12
