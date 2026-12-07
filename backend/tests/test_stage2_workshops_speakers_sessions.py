"""Stage 2 tests: Workshops, Speakers, Sessions CRUD, date validation, and 404 ownership isolation."""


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
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_workshop(client, headers, **overrides):
    payload = {
        "title": "Cloud Native Systems Workshop",
        "subtitle": "Hands-on Kubernetes & Observability",
        "description": "Two-day intensive workshop for engineering students.",
        "objectives": "Deploy and monitor microservices.",
        "category": "Technical Workshop",
        "organizer_department": "Computer Science",
        "institution_name": "National Institute of Tech",
        "venue": "Auditorium A",
        "mode": "hybrid",
        "start_date": "2026-08-10T09:00:00Z",
        "end_date": "2026-08-11T17:00:00Z",
        "target_audience": "3rd & 4th Year B.Tech Students",
    }
    payload.update(overrides)
    return client.post("/workshops", json=payload, headers=headers)


def test_workshop_crud_and_date_validation(client):
    """Organizer can CRUD workshops and invalid date ranges return 422."""
    headers = _register_and_headers(client, "alice@uni.edu", "Alice")

    # Invalid dates on create: end_date before start_date -> 422
    bad = _create_workshop(
        client,
        headers,
        start_date="2026-08-12T09:00:00Z",
        end_date="2026-08-10T17:00:00Z",
    )
    assert bad.status_code == 422

    # Valid create
    created = _create_workshop(client, headers)
    assert created.status_code == 201
    w = created.json()
    wid = w["id"]
    assert w["title"] == "Cloud Native Systems Workshop"
    assert w["feedback_token"]
    assert w["feedback_enabled"] is True

    # Same start_date and end_date is valid (not before start_date)
    same_dt = _create_workshop(
        client,
        headers,
        title="One Moment Workshop",
        start_date="2026-09-01T10:00:00Z",
        end_date="2026-09-01T10:00:00Z",
    )
    assert same_dt.status_code == 201

    # List returns both owned workshops
    listed = client.get("/workshops", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    # Get single
    fetched = client.get(f"/workshops/{wid}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == wid

    # Partial update: valid
    updated = client.put(
        f"/workshops/{wid}",
        json={"venue": "Main Seminar Hall", "mode": "in-person"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["venue"] == "Main Seminar Hall"
    assert updated.json()["mode"] == "in-person"

    # Partial update: pushing start_date past existing end_date -> 422
    bad_partial = client.put(
        f"/workshops/{wid}",
        json={"start_date": "2026-08-20T09:00:00Z"},
        headers=headers,
    )
    assert bad_partial.status_code == 422

    # Delete
    deleted = client.delete(f"/workshops/{wid}", headers=headers)
    assert deleted.status_code == 204
    assert client.get(f"/workshops/{wid}", headers=headers).status_code == 404


def test_speaker_and_session_crud_and_validations(client):
    """Speakers and Sessions support full CRUD, ordering, speaker linking, and date bounds."""
    headers = _register_and_headers(client, "bob@uni.edu", "Bob")
    w1 = _create_workshop(client, headers).json()
    w2 = _create_workshop(client, headers, title="Second Workshop").json()
    wid = w1["id"]

    # Create speaker in w1 and another in w2
    sp1_resp = client.post(
        f"/workshops/{wid}/speakers",
        json={
            "name": "Dr. Maya Lin",
            "title": "Principal Architect",
            "organization": "CloudWorks",
            "email": "MAYA@CLOUDWORKS.IO",
            "bio": "15 years in distributed systems.",
            "expertise": "Kubernetes, Distributed Tracing",
        },
        headers=headers,
    )
    assert sp1_resp.status_code == 201
    sp1 = sp1_resp.json()
    assert sp1["email"] == "maya@cloudworks.io"

    sp_other = client.post(
        f"/workshops/{w2['id']}/speakers",
        json={"name": "External Speaker"},
        headers=headers,
    ).json()

    # List & Get & Update speaker
    assert len(client.get(f"/workshops/{wid}/speakers", headers=headers).json()) == 1
    assert client.get(f"/workshops/{wid}/speakers/{sp1['id']}", headers=headers).status_code == 200
    upd_sp = client.put(
        f"/workshops/{wid}/speakers/{sp1['id']}",
        json={"title": "Distinguished Engineer"},
        headers=headers,
    )
    assert upd_sp.status_code == 200
    assert upd_sp.json()["title"] == "Distinguished Engineer"

    # Session validation: end_time <= start_time -> 422
    bad_time = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "title": "Invalid Session",
            "start_time": "2026-08-10T11:00:00Z",
            "end_time": "2026-08-10T11:00:00Z",
        },
        headers=headers,
    )
    assert bad_time.status_code == 422

    # Session validation: before workshop start_date -> 422
    too_early = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "title": "Too Early",
            "start_time": "2026-08-10T08:00:00Z",
            "end_time": "2026-08-10T09:30:00Z",
        },
        headers=headers,
    )
    assert too_early.status_code == 422

    # Session validation: after workshop end_date -> 422
    too_late = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "title": "Too Late",
            "start_time": "2026-08-11T16:00:00Z",
            "end_time": "2026-08-11T18:00:00Z",
        },
        headers=headers,
    )
    assert too_late.status_code == 422

    # Session validation: speaker from another workshop -> 404
    wrong_speaker = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": sp_other["id"],
            "title": "Cross-workshop Speaker",
            "start_time": "2026-08-10T10:00:00Z",
            "end_time": "2026-08-10T11:30:00Z",
        },
        headers=headers,
    )
    assert wrong_speaker.status_code == 404

    # Create valid sessions
    s2 = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": sp1["id"],
            "title": "Hands-on Kubernetes Lab",
            "session_type": "hands-on",
            "start_time": "2026-08-10T13:00:00Z",
            "end_time": "2026-08-10T15:30:00Z",
            "location": "Lab 2",
            "sort_order": 2,
        },
        headers=headers,
    )
    assert s2.status_code == 201
    assert s2.json()["speaker_name"] == "Dr. Maya Lin"

    s1 = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": sp1["id"],
            "title": "Opening Keynote",
            "session_type": "keynote",
            "start_time": "2026-08-10T09:30:00Z",
            "end_time": "2026-08-10T11:00:00Z",
            "location": "Auditorium A",
            "sort_order": 1,
        },
        headers=headers,
    )
    assert s1.status_code == 201

    # List sessions returns them ordered by sort_order
    sess_list = client.get(f"/workshops/{wid}/sessions", headers=headers).json()
    assert [s["title"] for s in sess_list] == [
        "Opening Keynote",
        "Hands-on Kubernetes Lab",
    ]

    # Narrowing workshop dates so a session falls outside -> 422
    narrow_w = client.put(
        f"/workshops/{wid}",
        json={"end_date": "2026-08-10T12:00:00Z"},
        headers=headers,
    )
    assert narrow_w.status_code == 422

    # Partial session update (change times & unlink speaker)
    upd_sess = client.put(
        f"/workshops/{wid}/sessions/{s1.json()['id']}",
        json={"speaker_id": None, "location": "Main Hall"},
        headers=headers,
    )
    assert upd_sess.status_code == 200
    assert upd_sess.json()["speaker_id"] is None
    assert upd_sess.json()["speaker_name"] is None
    assert upd_sess.json()["location"] == "Main Hall"

    # Deleting speaker keeps remaining linked session alive with speaker_id=None
    del_sp = client.delete(f"/workshops/{wid}/speakers/{sp1['id']}", headers=headers)
    assert del_sp.status_code == 204
    s2_after = client.get(
        f"/workshops/{wid}/sessions/{s2.json()['id']}", headers=headers
    )
    assert s2_after.status_code == 200
    assert s2_after.json()["speaker_id"] is None

    # Delete session
    del_sess = client.delete(
        f"/workshops/{wid}/sessions/{s2.json()['id']}", headers=headers
    )
    assert del_sess.status_code == 204
    assert (
        client.get(
            f"/workshops/{wid}/sessions/{s2.json()['id']}", headers=headers
        ).status_code
        == 404
    )


def test_ownership_isolation_returns_404_not_403(client):
    """Another organizer accessing workshops, speakers, or sessions receives 404 (not 403)."""
    owner_headers = _register_and_headers(client, "owner1@uni.edu", "Owner One")
    other_headers = _register_and_headers(client, "other2@uni.edu", "Other Two")

    workshop = _create_workshop(client, owner_headers).json()
    wid = workshop["id"]

    speaker = client.post(
        f"/workshops/{wid}/speakers",
        json={"name": "Owner Speaker"},
        headers=owner_headers,
    ).json()

    session_item = client.post(
        f"/workshops/{wid}/sessions",
        json={
            "speaker_id": speaker["id"],
            "title": "Owner Session",
            "start_time": "2026-08-10T10:00:00Z",
            "end_time": "2026-08-10T11:00:00Z",
        },
        headers=owner_headers,
    ).json()

    # Other user sees empty list for their own /workshops
    assert client.get("/workshops", headers=other_headers).json() == []

    # Unauthenticated requests return 401
    assert client.get(f"/workshops/{wid}").status_code == 401
    assert client.get(f"/workshops/{wid}/speakers").status_code == 401
    assert client.get(f"/workshops/{wid}/sessions").status_code == 401

    # Other user attempting any workshop, speaker, or session route receives 404
    assert client.get(f"/workshops/{wid}", headers=other_headers).status_code == 404
    assert (
        client.put(f"/workshops/{wid}", json={"title": "Hijacked"}, headers=other_headers).status_code
        == 404
    )
    assert client.delete(f"/workshops/{wid}", headers=other_headers).status_code == 404

    assert client.get(f"/workshops/{wid}/speakers", headers=other_headers).status_code == 404
    assert (
        client.post(
            f"/workshops/{wid}/speakers",
            json={"name": "Intruder"},
            headers=other_headers,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/workshops/{wid}/speakers/{speaker['id']}", headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/workshops/{wid}/speakers/{speaker['id']}",
            json={"name": "Edited"},
            headers=other_headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/workshops/{wid}/speakers/{speaker['id']}", headers=other_headers
        ).status_code
        == 404
    )

    assert client.get(f"/workshops/{wid}/sessions", headers=other_headers).status_code == 404
    assert (
        client.post(
            f"/workshops/{wid}/sessions",
            json={
                "title": "Intruder Session",
                "start_time": "2026-08-10T12:00:00Z",
                "end_time": "2026-08-10T13:00:00Z",
            },
            headers=other_headers,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/workshops/{wid}/sessions/{session_item['id']}", headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/workshops/{wid}/sessions/{session_item['id']}",
            json={"title": "Hijacked Session"},
            headers=other_headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/workshops/{wid}/sessions/{session_item['id']}", headers=other_headers
        ).status_code
        == 404
    )


def test_date_only_end_date_session_range_regression(client):
    """Date-only end_date allows sessions until 23:59:59 while explicit times keep exact bounds."""
    headers = _register_and_headers(client, "dateonly@uni.edu", "DateOnly User")

    # 1. Date-only same-day workshop accepts a session 14:00 to 15:00 that day
    same_day = _create_workshop(
        client,
        headers,
        title="Same-Day Workshop",
        start_date="2026-12-15",
        end_date="2026-12-15",
    )
    assert same_day.status_code == 201
    same_day_id = same_day.json()["id"]
    # Stored/returned API value remains unchanged at midnight
    assert same_day.json()["end_date"].startswith("2026-12-15T00:00:00")

    s_same = client.post(
        f"/workshops/{same_day_id}/sessions",
        json={
            "title": "Afternoon Lab",
            "start_time": "2026-12-15T14:00:00Z",
            "end_time": "2026-12-15T15:00:00Z",
        },
        headers=headers,
    )
    assert s_same.status_code == 201

    # Updating workshop with date-only bounds keeps existing afternoon session valid
    upd_same = client.put(
        f"/workshops/{same_day_id}",
        json={"title": "Same-Day Workshop Updated", "end_date": "2026-12-15"},
        headers=headers,
    )
    assert upd_same.status_code == 200

    # 2. Date-only multi-day workshop accepts a session on its last day
    multi_day = _create_workshop(
        client,
        headers,
        title="Multi-Day Workshop",
        start_date="2026-12-15",
        end_date="2026-12-17",
    )
    assert multi_day.status_code == 201
    multi_day_id = multi_day.json()["id"]

    s_last_day = client.post(
        f"/workshops/{multi_day_id}/sessions",
        json={
            "title": "Closing Session",
            "start_time": "2026-12-17T15:00:00Z",
            "end_time": "2026-12-17T17:00:00Z",
        },
        headers=headers,
    )
    assert s_last_day.status_code == 201

    # 3. A session on the day after end_date is still rejected
    s_next_day = client.post(
        f"/workshops/{multi_day_id}/sessions",
        json={
            "title": "Too Late Day",
            "start_time": "2026-12-18T09:00:00Z",
            "end_time": "2026-12-18T10:00:00Z",
        },
        headers=headers,
    )
    assert s_next_day.status_code == 422

    # 4. A workshop with explicit end_date 17:00 still rejects a session at 18:00 that day
    explicit_end = _create_workshop(
        client,
        headers,
        title="Timed Workshop",
        start_date="2026-12-15T09:00:00Z",
        end_date="2026-12-15T17:00:00Z",
    )
    assert explicit_end.status_code == 201
    explicit_id = explicit_end.json()["id"]

    s_after_five = client.post(
        f"/workshops/{explicit_id}/sessions",
        json={
            "title": "Evening Session",
            "start_time": "2026-12-15T18:00:00Z",
            "end_time": "2026-12-15T19:00:00Z",
        },
        headers=headers,
    )
    assert s_after_five.status_code == 422

