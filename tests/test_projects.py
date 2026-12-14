from sqlalchemy import select

from app.models.project import Project


def _create_payload(ae_id: int | None, **overrides):
    data = {
        "name": "Created Via API",
        "client": "Client X",
        "projectType": "Internal",
        "technicalCategory": "Gen AI",
        "microsoftCategory": "Not Applicable",
        "region": "Asia",
        "country": "India",
        "lifecycleStatus": "In Progress",
        "startDate": "2026-02-01",
        "endDate": "2026-08-01",
        "ae": ae_id,
    }
    data.update(overrides)
    return {"data": data}


def test_super_admin_sees_all(client, factory):
    admin = factory.user("Super Admin")
    ae = factory.user("AE")
    outsider = factory.user("User")
    factory.project(ae=ae, name="Visible To Admin")

    response = client.get(
        "/projects",
        headers=factory.headers(admin),
        params={"pageSize": 100, "search": "Visible To Admin"},
    )
    assert response.status_code == 200
    assert response.json()["meta"]["pagination"]["total"] >= 1

    outsider_resp = client.get(
        "/projects",
        headers=factory.headers(outsider),
        params={"pageSize": 100, "search": "Visible To Admin"},
    )
    assert outsider_resp.status_code == 200
    assert outsider_resp.json()["meta"]["pagination"]["total"] == 0


def test_core_and_roster_visibility(client, factory):
    ae = factory.user("AE")
    pm = factory.user("PM")
    tl = factory.user("TL")
    member = factory.user("User")
    stranger = factory.user("User")
    project = factory.project(ae=ae, pm=pm, tl=tl, name="Scoped Visibility")
    factory.add_roster(project, member)

    for user in (ae, pm, tl, member):
        response = client.get(
            f"/projects/{project.document_id}",
            headers=factory.headers(user),
        )
        assert response.status_code == 200, user.role

    denied = client.get(
        f"/projects/{project.document_id}",
        headers=factory.headers(stranger),
    )
    assert denied.status_code == 404


def test_list_does_not_duplicate_when_user_is_ae_and_roster(client, factory):
    ae = factory.user("AE")
    project = factory.project(ae=ae, name="No Dup Project")
    factory.add_roster(project, ae)

    response = client.get(
        "/projects",
        headers=factory.headers(ae),
        params={"pageSize": 100, "search": "No Dup Project"},
    )
    assert response.status_code == 200
    matches = [p for p in response.json()["data"] if p["documentId"] == project.document_id]
    assert len(matches) == 1


def test_create_requires_role_and_ae(client, factory, db):
    user = factory.user("User")
    ae = factory.user("AE")
    admin = factory.user("Admin")

    forbidden = client.post(
        "/projects",
        headers=factory.headers(user),
        json=_create_payload(ae.id),
    )
    assert forbidden.status_code == 403

    missing_ae = client.post(
        "/projects",
        headers=factory.headers(admin),
        json=_create_payload(None),
    )
    assert missing_ae.status_code == 422

    created = client.post(
        "/projects",
        headers=factory.headers(admin),
        json=_create_payload(ae.id, name="Admin Created"),
    )
    assert created.status_code == 201
    body = created.json()["data"]
    assert body["name"] == "Admin Created"
    assert body["lifecycleStatus"] == "In Progress"
    assert body["team"]["AE"]["id"] == ae.id
    assert body["permissions"]["canEdit"] is True
    project = db.scalars(select(Project).where(Project.document_id == body["documentId"])).one()
    factory.track_project(project)


def test_ae_create_auto_assigns_self(client, factory, db):
    ae = factory.user("AE")
    created = client.post(
        "/projects",
        headers=factory.headers(ae),
        json=_create_payload(None, name="AE Owned"),
    )
    assert created.status_code == 201
    body = created.json()["data"]
    assert body["team"]["AE"]["id"] == ae.id
    project = db.scalars(select(Project).where(Project.document_id == body["documentId"])).one()
    factory.track_project(project)


def test_pm_edit_scope_and_optimistic_lock(client, factory):
    ae = factory.user("AE")
    pm = factory.user("PM")
    other_pm = factory.user("PM")
    project = factory.project(ae=ae, pm=pm, name="Edit Lock")

    ok = client.put(
        f"/projects/{project.document_id}/metadata",
        headers=factory.headers(pm),
        json={"data": {"version": 1, "lifecycleStatus": "Delayed"}},
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["lifecycleStatus"] == "Delayed"
    assert ok.json()["data"]["version"] == 2

    stale = client.put(
        f"/projects/{project.document_id}/metadata",
        headers=factory.headers(pm),
        json={"data": {"version": 1, "name": "Stale"}},
    )
    assert stale.status_code == 409

    # Out-of-scope projects return 404 (do not leak existence).
    denied = client.put(
        f"/projects/{project.document_id}/metadata",
        headers=factory.headers(other_pm),
        json={"data": {"version": 2, "name": "Nope"}},
    )
    assert denied.status_code == 404


def test_summary_and_form_options(client, factory):
    admin = factory.user("Super Admin")
    summary = client.get("/projects/summary", headers=factory.headers(admin))
    assert summary.status_code == 200
    assert "byLifecycleStatus" in summary.json()["data"]

    options = client.get("/projects/form-options", headers=factory.headers(admin))
    assert options.status_code == 200
    data = options.json()["data"]
    assert "Not Started" in data["lifecycleStatuses"]
    assert "POC" in data["projectTypes"]
