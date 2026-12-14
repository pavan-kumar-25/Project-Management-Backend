# Home Backend (FastAPI)

Backend for `home frontend` (Next.js). Built incrementally: login/session, health, and projects.

## Stack
FastAPI, SQLAlchemy 2, PostgreSQL (psycopg v3), Alembic, pydantic-settings. Tests: pytest + httpx.

## Run
```powershell
cd "home backend"
docker compose up -d --build  # local Postgres on localhost:5433, db `home_dev`
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
Swagger: http://localhost:8000/docs

Tests: `.\.venv\Scripts\pytest.exe`

Frontend talks to this API at `http://localhost:8000`.

## Git
Remote: `https://github.com/pavan-kumar-25/Project-Management-Backend.git`

If a local-only file or note is committed, follow [`docs/git-history-cleanup.md`](docs/git-history-cleanup.md). A new commit is not enough after the old history is already on GitHub.

## Structure
```
app/
  main.py          app, CORS, error handlers (errors returned as { message }), router registration
  core/config.py   application settings
  core/database.py engine, SessionLocal, Base, get_db
  core/deps.py     get_current_user (validates HttpOnly access_token JWT cookie)
  core/security.py bcrypt password hashing, HS256 JWT helpers, HttpOnly cookie helpers
  models/          SQLAlchemy models (import new ones in models/__init__.py for Alembic)
  schemas/         Pydantic schemas; common.py has DataEnvelope / ListEnvelope
  services/        business logic (projects scope, permissions, CRUD)
  routers/         one file per resource
alembic/versions/  migrations
tests/             pytest against local Docker Postgres
docker/            local Postgres Dockerfile
```

## API contract with the frontend
- Server-side HttpOnly JWT cookies (`access_token` on `/`, `refresh_token` on `/auth`). No tokens or credentials are stored in `localStorage`. Full auth details: [`docs/auth.md`](docs/auth.md).
- Responses: single item `{ data: {...} }`, list `{ data: [...], meta: { pagination } }`, errors `{ message }`.
- Mutations accept `{ data: {...} }` bodies (matches the frontend `apiMutateData` helper).
- User JSON fields: `id, documentId, username, email, fullName, role, MCI_ADMIN`.

## Endpoints done
- `GET  /health/db` - DB connectivity check
- `POST /auth/login` `{ email, password }` - email + password login; sets HttpOnly `access_token` + `refresh_token` cookies
- `POST /auth/set-password` `{ email, password }` - first-time password setup strictly for active users with `password_hash IS NULL`; sets HttpOnly cookies on success
- `POST /auth/refresh` - rotates HttpOnly `refresh_token` cookie and issues a fresh `access_token` cookie
- `POST /auth/logout` - revokes refresh token in DB and clears both auth cookies
- `GET  /neo-stats-users/me` - current user from HttpOnly `access_token` cookie
- **Users**
  - `GET /neo-stats-users` - paginated user directory (`page`, `pageSize` max 200, `search`, `employmentStatus`, `role`)
  - `POST /neo-stats-users` - create user (`{ data: UserCreateIn }`); roles HR/Admin/Super Admin (only Super Admin can assign Super Admin)
  - `PATCH /neo-stats-users/{documentId}/role` - change user role (`{ data: { role } }`); Super Admin only (cannot demote self)
  - `POST /neo-stats-users/{documentId}/deactivate` - deactivate user & revoke all active refresh tokens; HR/Admin/Super Admin
  - `POST /neo-stats-users/{documentId}/reactivate` - reactivate deactivated user; HR/Admin/Super Admin
- **Projects**
  - `GET /projects` - role-scoped list; query: `page`, `pageSize` (max 100), `search`, `lifecycleStatus` (repeatable), `projectType`, `client`, `sortBy`, `sortOrder`
  - `GET /projects/summary` - KPI counts + distinct types/clients for the same scope
  - `GET /projects/form-options` - dropdown lists (types, lifecycle, categories, regions)
  - `POST /projects` - create (`{ data: ProjectCreateIn }`); roles AE/PM/Admin/Super Admin; AE auto-set when creator is AE; otherwise `ae` required
  - `GET /projects/{documentId}` - detail graph (metadata, documents, team, roster, milestones, `version`, `permissions.canEdit`)
  - `PUT /projects/{documentId}/metadata` - partial metadata update with required `version` (409 on conflict); writes `audit_logs`

### Project visibility
- Super Admin, Admin, AE: all projects
- Other roles: projects where the user is `ae_id` / `pm_id` / `tl_id` or on `project_team_members`
- Out-of-scope detail/update → 404

### Project edit permission
- Super Admin, Admin, AE: any visible project
- PM: only when they are PM or AE on that project
- Others: read-only

### Lifecycle statuses
`Not Started`, `On Hold`, `In Progress`, `Delayed`, `Completed`, `Cancelled`

## Adding a new endpoint
1. Model in `app/models/`, import it in `app/models/__init__.py`
2. `alembic revision --autogenerate -m "..."` then `alembic upgrade head`
3. Schemas in `app/schemas/` (use frontend field names, wrap with the envelopes)
4. Prefer shared logic in `app/services/`; router stays thin
5. Router in `app/routers/`, register in `app/main.py`; protect with `Depends(get_current_user)`

## Next up
`/neo-stats-users` (list/update), `/milestones` writes, `/projects/:id/documents` and `/team`, `/audit-logs`, `/timesheets` (+ `/my-week`), `/timesheet-edit-access`, `/allocation-claims`, `/team-allocation-logs`, `/feedbacks`, `/mciclaiminfos`, `/employee-rates`, `/hr-sync/trigger`.

## Database schema
- `0001` - `neo_stats_users`
- `0002` - full domain schema from Strapi import
- `0003` - projects slim-down: add `lifecycle_status`, `version`, `created_by_id`; drop `project_code`, `project_category`, `priority`, `tags`, `partnership`, `department`, `tp_id`, `schedule_status`, RAG status/comment columns; CHECK `end_date >= start_date`; roster unique `(project_id, user_id)` after dedupe; widen audit value columns to text
- `0004` - JWT auth: add `password_hash` to `neo_stats_users` and create `refresh_tokens` table

`project_memberships` is **legacy** and is not used for access control.

## Sample data
Local Docker volume `home_db_data` may contain sample rows. `docker compose down -v` deletes it. Keep real employee data local.

## Status / notes
- All development and testing runs only against the local Docker Postgres (`docker-compose.yml`).
- Header-only auth is intentional for now; replace before production.
- GitHub remote is `Project-Management-Backend`.
