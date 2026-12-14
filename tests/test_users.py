import uuid

from sqlalchemy import delete

from app.core.security import REFRESH_COOKIE_NAME
from app.models.user import NeoStatsUser
from tests.conftest import DEFAULT_TEST_PASSWORD


def test_list_users_supports_search_and_status_filter(client, factory):
    viewer = factory.user("User")
    deactivated = factory.user("PM", employment_status="deactivated")

    res = client.get(
        "/neo-stats-users",
        params={"search": viewer.email},
        headers=factory.headers(viewer),
    )
    assert res.status_code == 200
    body = res.json()
    assert any(u["documentId"] == viewer.document_id for u in body["data"])
    assert body["meta"]["pagination"]["total"] >= 1

    deact_res = client.get(
        "/neo-stats-users",
        params={"employmentStatus": "deactivated", "search": deactivated.email},
        headers=factory.headers(viewer),
    )
    assert deact_res.status_code == 200
    assert [u["documentId"] for u in deact_res.json()["data"]] == [deactivated.document_id]


def test_create_user_permissions_and_duplicate_check(client, factory, db):
    hr = factory.user("HR")
    regular = factory.user("User")
    email = f"pytest.created.{uuid.uuid4().hex[:8]}@example.com"

    try:
        # Regular user cannot create users
        forbidden = client.post(
            "/neo-stats-users",
            json={"data": {"email": email, "fullName": "New Hire", "role": "User"}},
            headers=factory.headers(regular),
        )
        assert forbidden.status_code == 403

        # HR cannot create a Super Admin
        escalation = client.post(
            "/neo-stats-users",
            json={"data": {"email": email, "fullName": "New SA", "role": "Super Admin"}},
            headers=factory.headers(hr),
        )
        assert escalation.status_code == 403

        # HR can create a regular user
        created = client.post(
            "/neo-stats-users",
            json={
                "data": {
                    "email": email,
                    "fullName": "New Hire",
                    "role": "PM",
                    "designation": "Project Manager",
                }
            },
            headers=factory.headers(hr),
        )
        assert created.status_code == 201
        data = created.json()["data"]
        assert data["email"] == email
        assert data["role"] == "PM"
        assert data["employmentStatus"] == "active"

        # Duplicate email rejected with 409
        dup = client.post(
            "/neo-stats-users",
            json={"data": {"email": email, "fullName": "Dup User", "role": "User"}},
            headers=factory.headers(hr),
        )
        assert dup.status_code == 409
    finally:
        db.execute(delete(NeoStatsUser).where(NeoStatsUser.email == email))
        db.commit()


def test_update_user_role_super_admin_only(client, factory):
    super_admin = factory.user("Super Admin")
    admin = factory.user("Admin")
    target = factory.user("User")

    # Admin cannot change roles
    assert (
        client.patch(
            f"/neo-stats-users/{target.document_id}/role",
            json={"data": {"role": "PM"}},
            headers=factory.headers(admin),
        ).status_code
        == 403
    )

    # Super Admin cannot demote themselves
    assert (
        client.patch(
            f"/neo-stats-users/{super_admin.document_id}/role",
            json={"data": {"role": "Admin"}},
            headers=factory.headers(super_admin),
        ).status_code
        == 400
    )

    # Super Admin can change another user's role
    res = client.patch(
        f"/neo-stats-users/{target.document_id}/role",
        json={"data": {"role": "AE"}},
        headers=factory.headers(super_admin),
    )
    assert res.status_code == 200
    assert res.json()["data"]["role"] == "AE"


def test_deactivate_revokes_access_and_reactivate_restores_it(client, factory):
    admin = factory.user("Admin")
    super_admin = factory.user("Super Admin")
    target = factory.user("User")

    # Target logs in and gets a refresh token
    login_res = client.post(
        "/auth/login",
        json={"email": target.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert login_res.status_code == 200
    target_refresh = login_res.cookies[REFRESH_COOKIE_NAME]

    # Admin cannot deactivate themselves
    assert (
        client.post(
            f"/neo-stats-users/{admin.document_id}/deactivate",
            headers=factory.headers(admin),
        ).status_code
        == 400
    )

    # Admin cannot deactivate a Super Admin
    assert (
        client.post(
            f"/neo-stats-users/{super_admin.document_id}/deactivate",
            headers=factory.headers(admin),
        ).status_code
        == 403
    )

    # Admin deactivates target
    deact = client.post(
        f"/neo-stats-users/{target.document_id}/deactivate",
        json={"data": {"reason": "Left company"}},
        headers=factory.headers(admin),
    )
    assert deact.status_code == 200
    assert deact.json()["data"]["employmentStatus"] == "deactivated"
    assert deact.json()["data"]["deactivationReason"] == "Left company"

    # Deactivated user is blocked on /me and refresh token is revoked
    assert (
        client.get("/neo-stats-users/me", headers=factory.headers(target)).status_code
        == 403
    )
    assert (
        client.post(
            "/auth/refresh",
            headers={"Cookie": f"{REFRESH_COOKIE_NAME}={target_refresh}"},
        ).status_code
        == 401
    )

    # Admin reactivates target
    react = client.post(
        f"/neo-stats-users/{target.document_id}/reactivate",
        headers=factory.headers(admin),
    )
    assert react.status_code == 200
    assert react.json()["data"]["employmentStatus"] == "active"

    # Target regains access
    assert (
        client.get("/neo-stats-users/me", headers=factory.headers(target)).status_code
        == 200
    )
