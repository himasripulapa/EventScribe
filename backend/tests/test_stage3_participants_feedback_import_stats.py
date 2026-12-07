"""Stage 3 tests: Participants & Feedback CRUD, CSV/XLSX import & templates, formula protection, and Stats."""

import io

from openpyxl import Workbook, load_workbook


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


def _create_workshop(client, headers, title="Data Science Bootcamp"):
    resp = client.post(
        "/workshops",
        json={
            "title": title,
            "start_date": "2026-12-15",
            "end_date": "2026-12-16",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()


def _make_xlsx_bytes(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_participants_and_feedback_crud_and_ownership(client):
    """Participants and Feedback support full CRUD, strict rating checks, and 404 ownership isolation."""
    headers = _register_and_headers(client, "p_owner@uni.edu", "Owner")
    other_headers = _register_and_headers(client, "p_other@uni.edu", "Other")
    w1 = _create_workshop(client, headers)
    w2 = _create_workshop(client, other_headers, title="Other Workshop")
    wid = w1["id"]

    # Create participant
    p1_resp = client.post(
        f"/workshops/{wid}/participants",
        json={
            "full_name": "Rohan Verma",
            "email": "ROHAN@UNI.EDU",
            "department": "CSE",
            "year_of_study": "3rd Year",
            "institution": "NIT",
            "role": "student",
            "registered": True,
            "attended": True,
        },
        headers=headers,
    )
    assert p1_resp.status_code == 201
    p1 = p1_resp.json()
    assert p1["email"] == "rohan@uni.edu"

    # Duplicate email in same workshop -> 409
    dup = client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "Rohan Clone", "email": "rohan@uni.edu"},
        headers=headers,
    )
    assert dup.status_code == 409

    # List, Get, Update participant
    assert len(client.get(f"/workshops/{wid}/participants", headers=headers).json()) == 1
    assert client.get(f"/workshops/{wid}/participants/{p1['id']}", headers=headers).status_code == 200
    upd_p = client.put(
        f"/workshops/{wid}/participants/{p1['id']}",
        json={"department": "AI & DS", "attended": False},
        headers=headers,
    )
    assert upd_p.status_code == 200
    assert upd_p.json()["department"] == "AI & DS"
    assert upd_p.json()["attended"] is False

    # Other user gets 404 on participants
    assert client.get(f"/workshops/{wid}/participants", headers=other_headers).status_code == 404
    assert (
        client.get(f"/workshops/{wid}/participants/{p1['id']}", headers=other_headers).status_code
        == 404
    )

    # Feedback validation: float / out-of-range / bool rejected
    for bad_rating in [0, 6, 4.5, True]:
        bad_fb = client.post(
            f"/workshops/{wid}/feedback",
            json={
                "overall_rating": bad_rating,
                "content_rating": 5,
                "speaker_rating": 5,
                "organization_rating": 5,
            },
            headers=headers,
        )
        assert bad_fb.status_code == 422

    # Participant from another workshop cannot be linked -> 404
    other_p = client.post(
        f"/workshops/{w2['id']}/participants",
        json={"full_name": "External Person"},
        headers=other_headers,
    ).json()
    cross_fb = client.post(
        f"/workshops/{wid}/feedback",
        json={
            "participant_id": other_p["id"],
            "overall_rating": 5,
            "content_rating": 5,
            "speaker_rating": 5,
            "organization_rating": 5,
        },
        headers=headers,
    )
    assert cross_fb.status_code == 404

    # Create, List, Get, Update, Delete feedback
    fb_resp = client.post(
        f"/workshops/{wid}/feedback",
        json={
            "participant_id": p1["id"],
            "overall_rating": 5,
            "content_rating": 4,
            "speaker_rating": 5,
            "organization_rating": 4,
            "would_recommend": True,
            "comments": "Well structured labs.",
        },
        headers=headers,
    )
    assert fb_resp.status_code == 201
    fb = fb_resp.json()
    assert fb["source"] == "manual"

    assert len(client.get(f"/workshops/{wid}/feedback", headers=headers).json()) == 1
    assert client.get(f"/workshops/{wid}/feedback/{fb['id']}", headers=headers).status_code == 200
    assert client.get(f"/workshops/{wid}/feedback/{fb['id']}", headers=other_headers).status_code == 404

    upd_fb = client.put(
        f"/workshops/{wid}/feedback/{fb['id']}",
        json={"organization_rating": 5, "comments": "Updated review"},
        headers=headers,
    )
    assert upd_fb.status_code == 200
    assert upd_fb.json()["organization_rating"] == 5

    # Deleting linked participant sets feedback.participant_id to None
    assert client.delete(f"/workshops/{wid}/participants/{p1['id']}", headers=headers).status_code == 204
    fb_after = client.get(f"/workshops/{wid}/feedback/{fb['id']}", headers=headers).json()
    assert fb_after["participant_id"] is None

    # Delete feedback
    assert client.delete(f"/workshops/{wid}/feedback/{fb['id']}", headers=headers).status_code == 204
    assert client.get(f"/workshops/{wid}/feedback/{fb['id']}", headers=headers).status_code == 404


def test_downloadable_templates_csv_and_xlsx(client):
    """All four entity templates download cleanly in both CSV (utf-8-sig) and XLSX formats."""
    for entity in ("participants", "feedback", "speakers", "sessions"):
        csv_resp = client.get(f"/templates/{entity}?format=csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert csv_resp.content.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
        text = csv_resp.content.decode("utf-8-sig")
        assert len(text.splitlines()) >= 2

        xlsx_resp = client.get(f"/templates/{entity}?format=xlsx")
        assert xlsx_resp.status_code == 200
        wb = load_workbook(io.BytesIO(xlsx_resp.content))
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        assert len(rows) >= 2
        wb.close()


def test_import_file_limits_format_and_encoding_validation(client):
    """Import rejects >2MB files, >5000 rows, unsupported types, bad UTF-8, and missing headers."""
    headers = _register_and_headers(client, "imp_limits@uni.edu", "Limits")
    wid = _create_workshop(client, headers)["id"]

    # 1. Unsupported file extension
    bad_ext = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("data.txt", b"full_name\nAlice\n", "text/plain")},
        headers=headers,
    )
    assert bad_ext.status_code == 400

    # 2. Corrupted xlsx
    bad_xlsx = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("broken.xlsx", b"not-a-zip", "application/octet-stream")},
        headers=headers,
    )
    assert bad_xlsx.status_code == 400

    # 3. Invalid UTF-8 CSV
    bad_utf8 = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("bad.csv", b"full_name\n\xff\xfe\xfd\n", "text/csv")},
        headers=headers,
    )
    assert bad_utf8.status_code == 400

    # 4. File larger than 2 MB
    oversized = b"full_name\n" + (b"Alice\n" * 400_000)  # > 2 MB
    too_big = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("huge.csv", oversized, "text/csv")},
        headers=headers,
    )
    assert too_big.status_code == 413

    # 5. More than 5000 rows (<= 2 MB)
    many_rows = "full_name\n" + "\n".join(f"Student {i}" for i in range(5001))
    too_many = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("5001.csv", many_rows.encode("utf-8"), "text/csv")},
        headers=headers,
    )
    assert too_many.status_code == 422

    # 6. Missing required header
    missing_hdr = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("nohdr.csv", b"email\na@b.com\n", "text/csv")},
        headers=headers,
    )
    assert missing_hdr.status_code == 422


def test_import_preview_formula_injection_duplicates_and_valid_only(client):
    """Preview does not write DB; formula injection is neutralized; duplicates & bad rows behave properly."""
    headers = _register_and_headers(client, "imp_flow@uni.edu", "Importer")
    wid = _create_workshop(client, headers)["id"]

    # Seed one existing participant to test DB duplicate email check
    client.post(
        f"/workshops/{wid}/participants",
        json={"full_name": "Existing User", "email": "existing@uni.edu"},
        headers=headers,
    )

    # UTF-8 with BOM CSV testing:
    # - row 2: valid with formula injection in department/institution (=, +, -, @) and boolean yes/1
    # - row 3: duplicate against existing DB email
    # - row 4: valid new participant with false/0 booleans
    # - row 5: duplicate email within the same CSV file (matches row 4)
    # - row 6: invalid attended value ('maybe') & invalid email
    csv_body = (
        "\ufefffull_name,email,department,year_of_study,institution,role,registered,attended\n"
        "=Alice Hacker,alice@uni.edu,+CSE,-3rd Year,@MIT,student,yes,1\n"
        "Dup DB,EXISTING@uni.edu,ECE,2nd Year,NIT,student,true,false\n"
        "Bob Builder,bob@uni.edu,Mechanical,4th Year,NIT,industry,1,no\n"
        "Bob Dup,bob@uni.edu,Mechanical,4th Year,NIT,student,yes,yes\n"
        "Invalid Row,not-an-email,CSE,1st Year,NIT,student,yes,maybe\n"
    ).encode("utf-8")

    # Preview must validate without writing anything to DB
    preview = client.post(
        f"/workshops/{wid}/participants/preview-import",
        files={"file": ("participants.csv", csv_body, "text/csv")},
        headers=headers,
    )
    assert preview.status_code == 200
    pdata = preview.json()
    assert pdata["total_rows"] == 5
    assert pdata["valid_count"] == 2
    assert pdata["error_count"] == 4  # row 3 (dup), row 5 (dup), row 6 (email + attended)
    assert [e["row"] for e in pdata["errors"]] == [3, 5, 6, 6]

    # DB still has only the 1 seeded participant
    assert len(client.get(f"/workshops/{wid}/participants", headers=headers).json()) == 1

    # Strict import (import_valid_only=false) must abort and save nothing
    aborted = client.post(
        f"/workshops/{wid}/participants/import?import_valid_only=false",
        files={"file": ("participants.csv", csv_body, "text/csv")},
        headers=headers,
    )
    assert aborted.status_code == 422
    assert len(client.get(f"/workshops/{wid}/participants", headers=headers).json()) == 1

    # Valid-only import inserts only the 2 valid rows and neutralizes formula cells
    committed = client.post(
        f"/workshops/{wid}/participants/import?import_valid_only=true",
        files={"file": ("participants.csv", csv_body, "text/csv")},
        headers=headers,
    )
    assert committed.status_code == 200
    cdata = committed.json()
    assert cdata["imported_count"] == 2
    assert cdata["skipped_count"] == 3

    saved = client.get(f"/workshops/{wid}/participants", headers=headers).json()
    assert len(saved) == 3
    alice = next(p for p in saved if p["email"] == "alice@uni.edu")
    assert alice["full_name"] == "'=Alice Hacker"
    assert alice["department"] == "'+CSE"
    assert alice["year_of_study"] == "'-3rd Year"
    assert alice["institution"] == "'@MIT"
    assert alice["registered"] is True
    assert alice["attended"] is True


def test_feedback_speakers_sessions_xlsx_import_validation(client):
    """XLSX imports validate integer ratings (1-5), booleans, speaker links, and session times."""
    headers = _register_and_headers(client, "xlsx_imp@uni.edu", "XLSX Imp")
    wid = _create_workshop(client, headers)["id"]

    # Import speakers via XLSX (with formula cell)
    sp_xlsx = _make_xlsx_bytes(
        [
            ["name", "title", "organization", "email", "bio"],
            ["Dr. Priya Nair", "AI Lead", "OpenLab", "priya@openlab.org", "=malicious()"],
            ["X", "Bad Name", "Org", "bad-email", "Short name & bad email"],
        ]
    )
    sp_res = client.post(
        f"/workshops/{wid}/speakers/import?import_valid_only=true",
        files={
            "file": (
                "speakers.xlsx",
                sp_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers=headers,
    )
    assert sp_res.status_code == 200
    assert sp_res.json()["imported_count"] == 1
    assert sp_res.json()["skipped_count"] == 1
    speakers = client.get(f"/workshops/{wid}/speakers", headers=headers).json()
    assert speakers[0]["bio"] == "'=malicious()"

    # Import sessions via XLSX linking by speaker_email and validating date range
    sess_xlsx = _make_xlsx_bytes(
        [
            ["title", "session_type", "start_time", "end_time", "speaker_email", "sort_order"],
            [
                "Intro to ML",
                "keynote",
                "2026-12-15T10:00:00Z",
                "2026-12-15T11:30:00Z",
                "priya@openlab.org",
                1,
            ],
            [
                "Out of Range Session",
                "talk",
                "2026-12-20T10:00:00Z",
                "2026-12-20T11:00:00Z",
                "priya@openlab.org",
                2,
            ],
        ]
    )
    sess_res = client.post(
        f"/workshops/{wid}/sessions/import?import_valid_only=true",
        files={"file": ("sessions.xlsx", sess_xlsx, "application/octet-stream")},
        headers=headers,
    )
    assert sess_res.status_code == 200
    assert sess_res.json()["imported_count"] == 1
    assert sess_res.json()["skipped_count"] == 1
    sessions = client.get(f"/workshops/{wid}/sessions", headers=headers).json()
    assert sessions[0]["speaker_name"] == "Dr. Priya Nair"

    # Import feedback via XLSX validating strict 1-5 integer ratings and yes/no/0/1
    fb_xlsx = _make_xlsx_bytes(
        [
            [
                "overall_rating",
                "content_rating",
                "speaker_rating",
                "organization_rating",
                "would_recommend",
                "comments",
            ],
            [5, 4, 5, 3, "yes", "@Great session!"],
            [4.5, 4, 5, 3, "yes", "Float rating must fail"],
            [6, 4, 5, 3, "no", "Out of range rating must fail"],
            [4, 4, 4, 4, 0, "Valid numeric boolean 0"],
        ]
    )
    fb_res = client.post(
        f"/workshops/{wid}/feedback/import?import_valid_only=true",
        files={"file": ("feedback.xlsx", fb_xlsx, "application/octet-stream")},
        headers=headers,
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["imported_count"] == 2
    assert fb_res.json()["skipped_count"] == 2
    feedback_list = client.get(f"/workshops/{wid}/feedback", headers=headers).json()
    assert any(f["comments"] == "'@Great session!" for f in feedback_list)


def test_stats_empty_and_hand_calculated_values(client):
    """Stats service handles empty workshops safely and matches hand-calculated numbers."""
    headers = _register_and_headers(client, "stats@uni.edu", "Stats Owner")
    wid = _create_workshop(client, headers)["id"]

    # 1. Empty workshop: zero errors, zero divide-by-zero
    empty_stats = client.get(f"/workshops/{wid}/stats", headers=headers)
    assert empty_stats.status_code == 200
    es = empty_stats.json()
    assert es["total_participants"] == 0
    assert es["registered_count"] == 0
    assert es["attended_count"] == 0
    assert es["attendance_rate"] == 0.0
    assert es["breakdown_by_department"] == []
    assert es["feedback_count"] == 0
    assert es["feedback_comment_count"] == 0
    assert es["recommendation_rate"] == 0.0
    assert es["average_ratings"] == {
        "overall": 0.0,
        "content": 0.0,
        "speaker": 0.0,
        "organization": 0.0,
        "combined_average": 0.0,
    }
    assert es["rating_distribution"]["overall"] == {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}

    # 2. Populate 4 participants:
    #    - 3 CSE (3 registered, 2 attended -> 66.67%)
    #    - 1 ECE (1 registered, 1 attended -> 100.0%)
    #    Totals: 4 registered, 3 attended -> 75.0%
    participants_payloads = [
        {"full_name": "P1", "department": "CSE", "year_of_study": "3rd Year", "institution": "NIT", "role": "student", "registered": True, "attended": True},
        {"full_name": "P2", "department": "CSE", "year_of_study": "3rd Year", "institution": "NIT", "role": "student", "registered": True, "attended": True},
        {"full_name": "P3", "department": "CSE", "year_of_study": "4th Year", "institution": "IIIT", "role": "student", "registered": True, "attended": False},
        {"full_name": "P4", "department": "ECE", "year_of_study": "Faculty", "institution": "NIT", "role": "faculty", "registered": True, "attended": True},
    ]
    for p in participants_payloads:
        assert client.post(f"/workshops/{wid}/participants", json=p, headers=headers).status_code == 201

    # 3. Populate 3 feedback entries:
    #    overall:      [5, 4, 3] -> avg 4.0
    #    content:      [5, 5, 2] -> avg 4.0
    #    speaker:      [4, 4, 4] -> avg 4.0
    #    organization: [5, 3, 2] -> avg 3.33
    #    combined: (4.0 + 4.0 + 4.0 + 3.33) / 4 = 3.83
    #    would_recommend: [True, True, False] -> 2/3 = 66.67%
    #    comments: ["Great!", "  ", None] -> comment_count = 1
    feedback_payloads = [
        {"overall_rating": 5, "content_rating": 5, "speaker_rating": 4, "organization_rating": 5, "would_recommend": True, "comments": "Great!"},
        {"overall_rating": 4, "content_rating": 5, "speaker_rating": 4, "organization_rating": 3, "would_recommend": True, "comments": "   "},
        {"overall_rating": 3, "content_rating": 2, "speaker_rating": 4, "organization_rating": 2, "would_recommend": False},
    ]
    for f in feedback_payloads:
        assert client.post(f"/workshops/{wid}/feedback", json=f, headers=headers).status_code == 201

    stats_resp = client.get(f"/workshops/{wid}/stats", headers=headers)
    assert stats_resp.status_code == 200
    s = stats_resp.json()

    assert s["total_participants"] == 4
    assert s["registered_count"] == 4
    assert s["attended_count"] == 3
    assert s["attendance_rate"] == 75.0

    dept_map = {item["label"]: item for item in s["breakdown_by_department"]}
    assert dept_map["CSE"] == {"label": "CSE", "registered": 3, "attended": 2, "attendance_rate": 66.67}
    assert dept_map["ECE"] == {"label": "ECE", "registered": 1, "attended": 1, "attendance_rate": 100.0}

    role_map = {item["label"]: item for item in s["breakdown_by_role"]}
    assert role_map["student"] == {"label": "student", "registered": 3, "attended": 2, "attendance_rate": 66.67}
    assert role_map["faculty"] == {"label": "faculty", "registered": 1, "attended": 1, "attendance_rate": 100.0}

    assert s["feedback_count"] == 3
    assert s["feedback_comment_count"] == 1
    assert s["would_recommend_count"] == 2
    assert s["recommendation_rate"] == 66.67

    assert s["average_ratings"] == {
        "overall": 4.0,
        "content": 4.0,
        "speaker": 4.0,
        "organization": 3.33,
        "combined_average": 3.83,
    }
    assert s["rating_distribution"]["overall"] == {"1": 0, "2": 0, "3": 1, "4": 1, "5": 1}
    assert s["rating_distribution"]["content"] == {"1": 0, "2": 1, "3": 0, "4": 0, "5": 2}
    assert s["rating_distribution"]["speaker"] == {"1": 0, "2": 0, "3": 0, "4": 3, "5": 0}
    assert s["rating_distribution"]["organization"] == {"1": 0, "2": 1, "3": 1, "4": 0, "5": 1}
