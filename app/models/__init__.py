"""Import every model so Alembic autogenerate sees all tables."""
from app.models.allocation import AllocationClaim, TeamAllocationLog  # noqa: F401
from app.models.auth import RefreshToken  # noqa: F401
from app.models.logs import (  # noqa: F401
    AuditLog,
    FridayReminderEmailLog,
    HrEmployeeSyncLog,
    TimesheetUtilizationEmailLog,
    WeeklySummaryEmailLog,
)
from app.models.milestone import Milestone, Phase  # noqa: F401
from app.models.misc import ChangeRequest, EmployeeRate, Feedback, MciClaimInfo  # noqa: F401
from app.models.project import (  # noqa: F401
    Project,
    ProjectMembership,
    ProjectMeta,
    ProjectTeamMember,
    project_meta_users,
)
from app.models.timesheet import Timesheet, TimesheetEntry  # noqa: F401
from app.models.user import NeoStatsUser  # noqa: F401
from app.models.utilization import (  # noqa: F401
    TimesheetUtilizationMonthlySnapshot,
    TimesheetUtilizationWeeklySnapshot,
)
