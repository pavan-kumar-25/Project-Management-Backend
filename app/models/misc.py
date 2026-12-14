from datetime import date

from sqlalchemy import BigInteger, Boolean, Date, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk


class EmployeeRate(DocumentMixin, Base):
    __tablename__ = "employee_rates"

    designation: Mapped[str | None] = mapped_column(String(255))
    experience: Mapped[str | None] = mapped_column(String(255))
    indian_rate: Mapped[int | None] = mapped_column(Integer)
    uae_rate: Mapped[int | None] = mapped_column(Integer)


class Feedback(DocumentMixin, Base):
    __tablename__ = "feedbacks"

    name: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))
    feedback: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(255))
    rating_text: Mapped[str | None] = mapped_column(String(255))
    rating: Mapped[int | None] = mapped_column(Integer)


class MciClaimInfo(DocumentMixin, Base):
    __tablename__ = "mci_claim_infos"

    claim_name: Mapped[str | None] = mapped_column(String(255))
    customer_id: Mapped[int | None] = mapped_column(BigInteger)
    customer_contact_name: Mapped[str | None] = mapped_column(String(255))
    customer_email_id: Mapped[str | None] = mapped_column(String(255))
    customer_contact_work_title: Mapped[str | None] = mapped_column(String(255))
    point_of_contact_for_consumption_tracking: Mapped[str | None] = mapped_column(String(255))
    project_description: Mapped[str | None] = mapped_column(Text)
    dpor: Mapped[bool | None] = mapped_column(Boolean)
    pal: Mapped[bool | None] = mapped_column(Boolean)
    consent_received: Mapped[bool | None] = mapped_column(Boolean)
    project_id: Mapped[int | None] = project_fk()


class ChangeRequest(DocumentMixin, Base):
    __tablename__ = "change_requests"

    requested_by: Mapped[str | None] = mapped_column(String(255))
    request_date: Mapped[date | None] = mapped_column(Date)
    sow_reference: Mapped[str | None] = mapped_column(Text)
    change_description: Mapped[str | None] = mapped_column(Text)
    reason_for_change: Mapped[str | None] = mapped_column(Text)
    pm_name: Mapped[str | None] = mapped_column(String(255))
    analysis_date: Mapped[date | None] = mapped_column(Date)
    impact_scope: Mapped[str | None] = mapped_column(Text)
    impact_timeline: Mapped[str | None] = mapped_column(Text)
    impact_cost: Mapped[str | None] = mapped_column(String(255))
    other_considerations: Mapped[str | None] = mapped_column(Text)
    review_date: Mapped[date | None] = mapped_column(Date)
    decision: Mapped[str | None] = mapped_column(String(255))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    org_signature: Mapped[str | None] = mapped_column(String(255))
    customer_signature: Mapped[str | None] = mapped_column(String(255))
    internal_decision: Mapped[str | None] = mapped_column(String(255))
    internal_decision_reason: Mapped[str | None] = mapped_column(Text)
    internal_approval_date: Mapped[date | None] = mapped_column(Date)
    client_decision: Mapped[str | None] = mapped_column(String(255))
    client_decision_reason: Mapped[str | None] = mapped_column(Text)
    client_approval_date: Mapped[date | None] = mapped_column(Date)
    project_id: Mapped[int | None] = project_fk()
