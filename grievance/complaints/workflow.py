from datetime import timedelta
from django.db.models import Q
from django.utils import timezone

from departments.models import SLAPolicy

DEFAULT_SLA_HOURS = {
    "EMERGENCY": (6, 12),
    "HIGH": (24, 48),
    "MEDIUM": (72, 96),
    "LOW": (120, 168),
}

# Server-enforced lifecycle transition matrix
ALLOWED_TRANSITIONS = {
    "PENDING": {"UNDER_REVIEW", "ASSIGNED", "ON_HOLD", "REJECTED", "ESCALATED"},
    "SUBMITTED": {"UNDER_REVIEW", "ASSIGNED", "ON_HOLD", "REJECTED", "ESCALATED"},
    "UNDER_REVIEW": {"ASSIGNED", "ON_HOLD", "REJECTED", "ESCALATED"},
    "ASSIGNED": {"ACCEPTED", "UNDER_REVIEW", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "ESCALATED"},
    "ACCEPTED": {"IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "ESCALATED"},
    "IN_PROGRESS": {"ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "ESCALATED"},
    "ON_HOLD": {"IN_PROGRESS", "ASSIGNED", "REJECTED", "ESCALATED"},
    "RESOLUTION_SUBMITTED": {"RESOLVED", "IN_PROGRESS", "REJECTED", "CLOSED"},
    "REOPENED": {"UNDER_REVIEW", "ASSIGNED", "ACCEPTED", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "ESCALATED"},
    "ESCALATED": {"UNDER_REVIEW", "ASSIGNED", "ACCEPTED", "IN_PROGRESS", "ON_HOLD", "RESOLUTION_SUBMITTED", "RESOLVED", "REJECTED", "CLOSED"},
    "RESOLVED": {"CLOSED", "REOPENED"},
    "REJECTED": {"REOPENED", "CLOSED"},
    "CLOSED": {"REOPENED"},
}

OFFICER_ALLOWED_TARGETS = {
    "ACCEPTED",
    "UNDER_REVIEW",
    "IN_PROGRESS",
    "ON_HOLD",
    "RESOLUTION_SUBMITTED",
    "RESOLVED",
    "REJECTED",
}

SUPERVISOR_ALLOWED_TARGETS = OFFICER_ALLOWED_TARGETS | {"ASSIGNED", "ESCALATED", "CLOSED"}


def validate_status_transition(current_status, target_status, user_role):
    """Validate workflow state transitions and role authorization strictly server-side."""
    if target_status == current_status:
        return True, ""

    if user_role == "OFFICER" and target_status not in OFFICER_ALLOWED_TARGETS:
        return False, f"Status '{target_status}' is not permitted for your role."

    if user_role in ("ADMIN", "DEPARTMENT_HEAD") and target_status not in SUPERVISOR_ALLOWED_TARGETS:
        return False, f"Status '{target_status}' is not permitted for your role."

    allowed_next = ALLOWED_TRANSITIONS.get(current_status, set())
    if target_status not in allowed_next:
        return False, f"Invalid transition from {current_status} to {target_status}."

    return True, ""


def compute_sla_deadlines(department, priority, base_time=None):
    """Return (due_at, escalation_hours) from department SLAPolicy or default SLA."""
    now = base_time or timezone.now()
    policy = SLAPolicy.objects.filter(department=department, priority=priority, is_active=True).first()
    if policy:
        res_h, esc_h = policy.resolution_hours, policy.escalation_hours
    else:
        res_h, esc_h = DEFAULT_SLA_HOURS.get(priority, (72, 96))
    return now + timedelta(hours=res_h), esc_h


def find_similar_complaints(ComplaintModel, department_id, title, location, district="", exclude_pk=None):
    """Find open recent complaints in the same department sharing location/keywords."""
    since = timezone.now() - timedelta(days=30)
    qs = ComplaintModel.objects.filter(
        department_id=department_id,
        created_at__gte=since,
    ).exclude(status__in=["CLOSED", "REJECTED"])
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)

    loc_token = (location or "").strip().split(",")[0].strip()
    words = [w for w in (title or "").split() if len(w) >= 4][:3]

    cond = Q()
    if district:
        cond |= Q(district__iexact=district.strip())
    if loc_token and len(loc_token) >= 3:
        cond |= Q(location__icontains=loc_token)
    for w in words:
        cond |= Q(title__icontains=w)

    if not cond:
        return []
    return list(
        qs.filter(cond).order_by("-created_at").values("complaint_id", "title", "location", "status", "created_at")[:5]
    )
