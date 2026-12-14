import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.database import SessionLocal
from app.core.security import ACCESS_COOKIE_NAME, create_access_token, hash_password
from app.main import app
from app.models.auth import RefreshToken
from app.models.logs import AuditLog
from app.models.project import Project, ProjectTeamMember
from app.models.user import NeoStatsUser

DEFAULT_TEST_PASSWORD = "TestPassword123!"


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _make_user(
    db,
    *,
    role: str,
    password: str | None = DEFAULT_TEST_PASSWORD,
    employment_status: str = "active",
) -> NeoStatsUser:
    suffix = uuid.uuid4().hex[:8]
    user = NeoStatsUser(
        email=f"pytest.{role.lower().replace(' ', '_')}.{suffix}@example.com",
        username=f"pytest-{suffix}",
        full_name=f"Pytest {role}",
        role=role,
        password_hash=hash_password(password) if password is not None else None,
        employment_status=employment_status,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def factory(db):
    created_users: list[NeoStatsUser] = []
    created_projects: list[Project] = []

    class Factory:
        def __init__(self) -> None:
            self.created_projects = created_projects
            self.created_users = created_users

        def user(
            self,
            role: str,
            *,
            password: str | None = DEFAULT_TEST_PASSWORD,
            employment_status: str = "active",
        ) -> NeoStatsUser:
            user = _make_user(
                db,
                role=role,
                password=password,
                employment_status=employment_status,
            )
            created_users.append(user)
            return user

        def headers(self, user: NeoStatsUser) -> dict[str, str]:
            token = create_access_token(user.document_id)
            return {"Cookie": f"{ACCESS_COOKIE_NAME}={token}"}

        def track_project(self, project: Project) -> Project:
            created_projects.append(project)
            return project

        def project(
            self,
            *,
            ae: NeoStatsUser,
            pm: NeoStatsUser | None = None,
            tl: NeoStatsUser | None = None,
            name: str | None = None,
            created_by: NeoStatsUser | None = None,
        ) -> Project:
            project = Project(
                name=name or f"Pytest Project {uuid.uuid4().hex[:6]}",
                client="Pytest Client",
                project_type="POC",
                technical_category="Gen AI",
                microsoft_category="Not Applicable",
                region="Asia",
                country="India",
                lifecycle_status="Not Started",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                ae_id=ae.id,
                pm_id=pm.id if pm else None,
                tl_id=tl.id if tl else None,
                version=1,
                created_by_id=(created_by or ae).id,
            )
            db.add(project)
            db.commit()
            db.refresh(project)
            created_projects.append(project)
            return project

        def add_roster(self, project: Project, user: NeoStatsUser) -> None:
            db.add(
                ProjectTeamMember(
                    project_id=project.id,
                    user_id=user.id,
                    capacity=50,
                    position=0,
                )
            )
            db.commit()

    fac = Factory()
    yield fac

    for project in created_projects:
        db.execute(delete(AuditLog).where(AuditLog.project_id == project.id))
        db.execute(delete(ProjectTeamMember).where(ProjectTeamMember.project_id == project.id))
        db.execute(delete(Project).where(Project.id == project.id))
    for user in created_users:
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        db.execute(delete(NeoStatsUser).where(NeoStatsUser.id == user.id))
    db.commit()
