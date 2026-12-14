from app.core.security import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from tests.conftest import DEFAULT_TEST_PASSWORD


def test_login_sets_httponly_cookies_and_me_succeeds(client, factory):
    user = factory.user("User")

    res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert res.status_code == 200
    assert res.json()["data"]["email"] == user.email
    assert ACCESS_COOKIE_NAME in res.cookies
    assert REFRESH_COOKIE_NAME in res.cookies

    me_res = client.get("/neo-stats-users/me")
    assert me_res.status_code == 200
    assert me_res.json()["data"]["documentId"] == user.document_id


def test_login_rejects_wrong_password(client, factory):
    user = factory.user("User")

    res = client.post(
        "/auth/login",
        json={"email": user.email, "password": "wrong-password"},
    )
    assert res.status_code == 401
    assert ACCESS_COOKIE_NAME not in res.cookies


def test_login_rejects_user_without_password_hash(client, factory):
    user = factory.user("User", password=None)

    res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert res.status_code == 401


def test_login_rejects_deactivated_user(client, factory):
    user = factory.user("User", employment_status="deactivated")

    res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert res.status_code == 403


def test_me_requires_jwt_cookie_and_ignores_legacy_headers(client, factory):
    user = factory.user("User")

    res = client.get(
        "/neo-stats-users/me",
        headers={
            "x-user-document-id": user.document_id,
            "x-user-email": user.email,
        },
    )
    assert res.status_code == 401


def test_refresh_rotates_tokens_and_blocks_reuse(client, factory):
    user = factory.user("User")

    login_res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert login_res.status_code == 200
    old_refresh = login_res.cookies[REFRESH_COOKIE_NAME]

    refresh_res = client.post("/auth/refresh")
    assert refresh_res.status_code == 200
    new_refresh = refresh_res.cookies[REFRESH_COOKIE_NAME]
    assert new_refresh != old_refresh

    # Reusing the revoked refresh token must fail and revoke active tokens too.
    reuse_res = client.post(
        "/auth/refresh",
        headers={"Cookie": f"{REFRESH_COOKIE_NAME}={old_refresh}"},
    )
    assert reuse_res.status_code == 401

    # The previously valid rotated token should also now be revoked.
    after_reuse_res = client.post(
        "/auth/refresh",
        headers={"Cookie": f"{REFRESH_COOKIE_NAME}={new_refresh}"},
    )
    assert after_reuse_res.status_code == 401


def test_logout_revokes_refresh_and_clears_cookies(client, factory):
    user = factory.user("User")

    login_res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert login_res.status_code == 200
    saved_refresh = login_res.cookies[REFRESH_COOKIE_NAME]

    logout_res = client.post("/auth/logout")
    assert logout_res.status_code == 200
    assert logout_res.json() == {"data": {"ok": True}}

    # Access cookie cleared -> /me returns 401
    assert client.get("/neo-stats-users/me").status_code == 401

    # Saved refresh token revoked -> /auth/refresh returns 401
    assert (
        client.post(
            "/auth/refresh",
            headers={"Cookie": f"{REFRESH_COOKIE_NAME}={saved_refresh}"},
        ).status_code
        == 401
    )


def test_set_password_succeeds_for_null_password_and_logs_in(client, factory):
    user = factory.user("User", password=None)
    new_password = "NewSecurePassword123!"

    res = client.post(
        "/auth/set-password",
        json={"email": user.email, "password": new_password},
    )
    assert res.status_code == 200
    assert res.json()["data"]["email"] == user.email
    assert ACCESS_COOKIE_NAME in res.cookies
    assert REFRESH_COOKIE_NAME in res.cookies

    # Immediate session works
    assert client.get("/neo-stats-users/me").status_code == 200

    # Subsequent login with the new password works
    client.post("/auth/logout")
    login_res = client.post(
        "/auth/login",
        json={"email": user.email, "password": new_password},
    )
    assert login_res.status_code == 200


def test_set_password_blocks_overwrite_when_password_exists(client, factory):
    user = factory.user("User")

    res = client.post(
        "/auth/set-password",
        json={"email": user.email, "password": "AttemptedOverwrite123!"},
    )
    assert res.status_code == 400
    assert ACCESS_COOKIE_NAME not in res.cookies

    # Original password still works
    login_res = client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_TEST_PASSWORD},
    )
    assert login_res.status_code == 200


def test_set_password_rejects_unknown_deactivated_and_short(client, factory):
    deactivated = factory.user("User", password=None, employment_status="deactivated")
    active = factory.user("User", password=None)

    assert (
        client.post(
            "/auth/set-password",
            json={"email": "nobody@example.com", "password": "ValidPassword123!"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/auth/set-password",
            json={"email": deactivated.email, "password": "ValidPassword123!"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/auth/set-password",
            json={"email": active.email, "password": "short"},
        ).status_code
        == 422
    )
