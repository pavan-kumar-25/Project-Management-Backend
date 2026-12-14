# Authentication Architecture & Implementation Guide

This document describes every backend and frontend method, database schema element, cookie policy, and security mechanism used for authentication in this application.

## 1. Architecture & Security Model

Authentication is **100% server-side** using **HttpOnly JWT cookies** (short-lived access token + rotating refresh token). No tokens, passwords, or session records are ever stored in `localStorage`, `sessionStorage`, or JS-readable cookies.

### Why HttpOnly Cookies
- **XSS resilience**: `HttpOnly` prevents JavaScript (`document.cookie`) from reading either token.
- **CSRF mitigation**: `SameSite=lax` (configurable via `COOKIE_SAMESITE`) blocks cross-site POST requests from carrying cookies.
- **Transport security**: `Secure` is automatically `True` when `ENV=prod` (`False` in `dev`/`test` for `http://localhost`, overridable via `COOKIE_SECURE`).
- **Scoped cookie paths**:
  - `access_token`: `Path=/` — sent on all API requests, expires in 15 minutes (`JWT_ACCESS_TTL_MINUTES`).
  - `refresh_token`: `Path=/auth` — only sent to `/auth/*` endpoints (`/auth/refresh`, `/auth/logout`), expires in 7 days (`JWT_REFRESH_TTL_DAYS`).
- **Refresh token rotation & reuse detection**: Every `/auth/refresh` revokes the presented refresh token and issues a new pair. If a previously revoked refresh token is presented again, **all** active refresh tokens for that user are revoked immediately.

### Environment Behavior (`dev` | `test` | `prod`)
- `JWT_SECRET_KEY`: Uses a dev-only fallback in `dev`/`test`. In `prod`, `Settings.model_post_init()` raises `ValueError` on startup if `JWT_SECRET_KEY` is not explicitly set.
- `COOKIE_SECURE`: Defaults to `True` in `prod`, `False` in `dev`/`test` unless explicitly overridden.
- `COOKIE_SAMESITE`: Defaults to `"lax"`.
- `COOKIE_DOMAIN`: Optional; omitted for localhost.

---

## 2. Database Schema (`alembic/versions/0004_jwt_auth.py`)

### `neo_stats_users.password_hash` (`app/models/user.py`)
- Column: `password_hash VARCHAR(255) NULL`
- Stores the salted `bcrypt` hash. Users without a `password_hash` cannot log in (`401`).

### `refresh_tokens` (`app/models/auth.py` → `RefreshToken`)
| Column | Type | Purpose |
| --- | --- | --- |
| `id` | `INTEGER` PK | Auto-increment primary key |
| `user_id` | `INTEGER` FK → `neo_stats_users.id` (`ON DELETE CASCADE`) | Owner of the refresh token (indexed) |
| `token_hash` | `VARCHAR(64)` UNIQUE | SHA-256 hex digest of the raw refresh JWT (never stored in plaintext) |
| `expires_at` | `TIMESTAMPTZ` | Expiration timestamp matching the JWT `exp` claim |
| `revoked_at` | `TIMESTAMPTZ` NULL | Set when rotated, logged out, expired, or revoked via reuse detection |
| `created_at` | `TIMESTAMPTZ` | Creation timestamp (UTC) |

---

## 3. Backend Methods & Functionality

### `app/core/security.py`
| Function | Purpose & Details |
| --- | --- |
| `hash_password(password: str) -> str` | Hashes a plaintext password using `bcrypt.hashpw` with `bcrypt.gensalt()` and returns a UTF-8 string. |
| `verify_password(password: str, password_hash: str) -> bool` | Verifies a plaintext password against a stored bcrypt hash using `bcrypt.checkpw`. Returns `False` on invalid hash format (`ValueError`). |
| `verify_password_constant_time(password: str, password_hash: str \| None) -> bool` | Runs `verify_password` against a precomputed `_DUMMY_PASSWORD_HASH` when `password_hash` is `None` so `/auth/login` timing does not reveal whether an email exists or lacks a password. |
| `hash_token(token: str) -> str` | Computes `hashlib.sha256(token.encode("utf-8")).hexdigest()` so only the digest is stored in `refresh_tokens.token_hash`. |
| `create_access_token(user_document_id: str) -> str` | Signs an `HS256` JWT with claims: `sub` (`user.document_id`), `type: "access"`, `iat`, and `exp` (`now + JWT_ACCESS_TTL_MINUTES`). |
| `create_refresh_token(user_document_id: str) -> tuple[str, datetime]` | Signs an `HS256` JWT with claims: `sub` (`user.document_id`), `type: "refresh"`, `jti` (`uuid4().hex`), `iat`, and `exp` (`now + JWT_REFRESH_TTL_DAYS`). Returns `(token, expires_at)`. |
| `decode_token(token: str, *, expected_type: str) -> dict` | Verifies `HS256` signature, expiration, and required claims (`sub`, `exp`, `iat`, `type`), and asserts `payload["type"] == expected_type`. Raises `jwt.PyJWTError` on any failure. |
| `set_auth_cookies(response: Response, access_token: str, refresh_token: str)` | Sets `access_token` (`Path=/`, `max_age=JWT_ACCESS_TTL_MINUTES * 60`) and `refresh_token` (`Path=/auth`, `max_age=JWT_REFRESH_TTL_DAYS * 86400`) with `httponly=True`, `secure`, `samesite`, and optional `domain`. |
| `clear_auth_cookies(response: Response)` | Deletes both `access_token` (`Path=/`) and `refresh_token` (`Path=/auth`) cookies using matching cookie attributes. |

### `app/core/deps.py`
| Function | Purpose & Details |
| --- | --- |
| `get_current_user(access_token, db) -> NeoStatsUser` | FastAPI dependency protecting all authenticated endpoints. Reads the `access_token` cookie, validates it via `decode_token(..., expected_type="access")`, queries `NeoStatsUser` by `document_id == claims["sub"]`, and rejects missing/invalid tokens (`401`) or deactivated accounts (`403`). |

### `app/routers/auth.py`
| Endpoint / Function | Method & Path | Behavior |
| --- | --- | --- |
| `login(payload: LoginIn, response, db)` | `POST /auth/login` | Validates `{ email, password }`. Looks up user by lowercased email, runs `verify_password_constant_time`, checks `employment_status != "deactivated"` (`403`), persists hashed refresh token in `refresh_tokens`, sets both HttpOnly cookies, and returns `{ data: UserOut }`. |
| `set_password(payload: SetPasswordIn, response, db)` | `POST /auth/set-password` | First-time password setup for pre-provisioned active users whose `password_hash IS NULL`. Rejects unknown emails or users who already have a password with a generic `400` (cannot overwrite existing passwords), rejects deactivated users (`403`), enforces min 8 / max 128 non-blank chars (`422`), atomically updates `WHERE id = :id AND password_hash IS NULL`, issues HttpOnly cookies, and returns `{ data: UserOut }`. |
| `refresh(response, refresh_token, db)` | `POST /auth/refresh` | Reads `refresh_token` cookie, validates JWT (`expected_type="refresh"`), looks up `RefreshToken` by `hash_token(refresh_token)`. If `revoked_at` is already set, revokes **all** active refresh tokens for that user (reuse detection) and returns `401`. If expired, marks revoked and returns `401`. Otherwise revokes the presented token, issues a new access + refresh cookie pair, and returns `{ data: UserOut }`. |
| `logout(response, refresh_token, db)` | `POST /auth/logout` | If a `refresh_token` cookie is present and active in DB, sets `revoked_at = now`. Always clears both HttpOnly cookies and returns `{ data: { ok: true } }`. |
| `_issue_session_cookies(response, user, db)` | Internal helper | Creates access + refresh tokens, inserts the hashed refresh token row into `refresh_tokens`, commits, and calls `set_auth_cookies`. |

### `app/routers/users.py`
| Endpoint | Method & Path | Behavior |
| --- | --- | --- |
| `me(user = Depends(get_current_user))` | `GET /neo-stats-users/me` | Returns `{ data: UserOut }` for the user authenticated by the `access_token` cookie. Used by the frontend to hydrate in-memory session state on page load. |

---

## 4. Frontend Methods & Functionality

### `home frontend/src/lib/auth/session.ts`
Holds `currentSessionUser: SessionUser | null` strictly in module memory (never `localStorage`).

| Function | Purpose & Details |
| --- | --- |
| `mapApiUserToSession(user)` | Maps backend `UserOut` (`MCI_ADMIN`, `fullName`, etc.) to the frontend `SessionUser` shape. |
| `getSessionUser()` | Returns the current in-memory `SessionUser | null`. |
| `setSessionUser(user)` | Updates in-memory `currentSessionUser` and dispatches `ngp-session-change` so subscribed UI components re-render. |
| `clearSessionUser()` | Sets `currentSessionUser = null` and dispatches `ngp-session-change`. |
| `fetchSessionUser(force = false)` | Deduplicated (single-flight) session hydration. Calls `GET /neo-stats-users/me` with `credentials: "include"`. If `401`, attempts `POST /auth/refresh` once and retries `/neo-stats-users/me`. Populates in-memory state on success or clears it and returns `null`. |
| `logout()` | Calls `POST /auth/logout` with `credentials: "include"` and clears in-memory session state in `finally`. |

### `home frontend/src/lib/api/client.ts`
| Function | Purpose & Details |
| --- | --- |
| `apiRequest(path, options)` | Sends all requests with `credentials: "include"` and no custom auth headers. If a non-public, non-`/auth/*` request receives `401`, calls `refreshSessionCookies()` once and retries the original request. |
| `refreshSessionCookies()` | Single-flight wrapper around `POST /auth/refresh` so concurrent `401` responses share one refresh call instead of triggering refresh-token reuse detection. Clears in-memory session state on failure. |

### UI Integration
- **`RequireSession` (`components/layout/require-session.tsx`)**: Calls `fetchSessionUser()` on mount/navigation. Renders `FullPageLoader` while hydrating; redirects to `/login?next=<path>` if unauthenticated.
- **`useSessionUser` (`components/layout/use-session-user.ts`)**: Subscribes to `ngp-session-change` to keep header/sidebar chrome in sync with in-memory session state.
- **`LoginPageClient` (`app/(public)/login/page-client.tsx`)**: Supports two modes:
  - **Sign in**: collects `email` and `password`, calls `login(email, password)` (`POST /auth/login`), stores the returned user in memory via `setSessionUser(mapApiUserToSession(user))`, and redirects to `nextPath`.
  - **Set password** (first-time setup): collects `email`, `newPassword` (min 8 chars), and `confirmPassword`, calls `setInitialPassword(email, password)` (`POST /auth/set-password`), signs the user in immediately on success, and reminds users who already have a password to contact an administrator for resets.
- **`AppHeader` (`components/layout/app-header.tsx`)**: Logout button calls `await logout()` and redirects to `/login`.
- **`HomePage` (`app/page.tsx`)**: Calls `fetchSessionUser()` to redirect authenticated users to `/projects` and unauthenticated users to `/login`.
