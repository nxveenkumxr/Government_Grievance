from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from complaints.models import Complaint, ComplaintHistory
from departments.models import ComplaintCategory, ComplaintSubcategory, Department, SLAPolicy
from notifications.models import Notification
from reports.models import Announcement, HelpFAQ

User = get_user_model()


class Command(BaseCommand):
    help = "Idempotently seed demo accounts for all 4 roles and sample complaints."

    def handle(self, *args, **options):
        dept_roads, _ = Department.objects.get_or_create(department_name="Roads & Transport")
        dept_water, _ = Department.objects.get_or_create(department_name="Water Supply")

        cat_pothole, _ = ComplaintCategory.objects.get_or_create(
            department=dept_roads, name="Potholes & Road Damage"
        )
        cat_leak, _ = ComplaintCategory.objects.get_or_create(
            department=dept_water, name="Pipe Leakage"
        )
        ComplaintSubcategory.objects.get_or_create(
            category=cat_pothole, name="Highway / Arterial Pothole",
            defaults={"routed_department": dept_roads},
        )
        ComplaintSubcategory.objects.get_or_create(
            category=cat_leak, name="Main Pipeline Burst",
            defaults={"routed_department": dept_water},
        )
        for dept in (dept_roads, dept_water):
            SLAPolicy.objects.get_or_create(
                department=dept, priority="HIGH",
                defaults={"resolution_hours": 24, "escalation_hours": 48},
            )
            SLAPolicy.objects.get_or_create(
                department=dept, priority="EMERGENCY",
                defaults={"resolution_hours": 6, "escalation_hours": 12},
            )

        Announcement.objects.get_or_create(
            title="24x7 Real-Time CivicConnect Grievance Tracking Active",
            defaults={
                "body": "Citizens can track public grievance IDs, upload geo-tagged photo/video evidence, and receive live resolution updates in English and Tamil.",
                "target_role": "ALL",
            },
        )
        for idx, (q_en, a_en, q_ta, a_ta) in enumerate([
            (
                "How do I track my grievance using Complaint ID?",
                "Use Public Track on the login screen or open the complaint in My Complaints to view real-time status milestones.",
                "புகார் எண் மூலம் எனது புகாரை எவ்வாறு கண்காணிப்பது?",
                "உள்நுழைவுத் திரையில் Public Track ஐப் பயன்படுத்தலாம் அல்லது My Complaints இல் நேரடி நிலையைப் பார்க்கலாம்.",
            ),
            (
                "What happens if an officer does not act before the SLA deadline?",
                "Overdue complaints are flagged automatically and escalated to the Department Head and Super Admin.",
                "காலக்கெடுவுக்குள் நடவடிக்கை எடுக்கப்படாவிட்டால் என்ன நடக்கும்?",
                "காலதாமதமான புகார்கள் தானாகவே துறைத் தலைவர் மற்றும் நிர்வாகிக்கு உயர்த்தப்படும்.",
            ),
            (
                "Can I submit a complaint without internet temporarily?",
                "Yes, save your grievance as an offline draft and it will sync securely once internet returns.",
                "இணையம் இல்லாதபோது புகாரை சேமிக்கலாமா?",
                "ஆம், ஆஃப்லைன் வரைவாக சேமிக்கலாம்; இணையம் கிடைத்தவுடன் தானாக சமர்ப்பிக்கப்படும்.",
            ),
        ], start=1):
            HelpFAQ.objects.get_or_create(
                question=q_en,
                defaults={
                    "answer": a_en,
                    "question_ta": q_ta,
                    "answer_ta": a_ta,
                    "display_order": idx,
                },
            )

        head, _ = self._ensure_user(
            username="dept_head",
            email="dept.head@civicresolve.local",
            phone="9800000002",
            role="DEPARTMENT_HEAD",
            department=dept_roads,
            first_name="Kavitha",
            last_name="Rao",
            password="Head@123",
        )
        officer1, _ = self._ensure_user(
            username="officer1",
            email="officer1@civicresolve.local",
            phone="9800000003",
            role="OFFICER",
            department=dept_roads,
            first_name="Arjun",
            last_name="Mehta",
            password="Officer@123",
        )
        officer2, _ = self._ensure_user(
            username="officer2",
            email="officer2@civicresolve.local",
            phone="9800000004",
            role="OFFICER",
            department=dept_water,
            first_name="Priya",
            last_name="Nair",
            password="Officer@123",
        )
        citizen, _ = self._ensure_user(
            username="citizen1",
            email="citizen1@civicresolve.local",
            phone="9800000005",
            role="CITIZEN",
            department=None,
            first_name="Ramesh",
            last_name="Kumar",
            password="Citizen@123",
        )

        if Complaint.objects.exists():
            self.stdout.write(self.style.SUCCESS("Demo users verified; complaints already present."))
            return

        now = timezone.now()

        c1 = Complaint.objects.create(
            citizen=citizen,
            department=dept_roads,
            category=cat_pothole,
            title="Damaged footpath tiles near Central Bus Stand",
            location="Central Bus Stand Gate 2",
            description="Broken concrete slabs along pedestrian walkway causing tripping hazards.",
            priority="MEDIUM",
            status="PENDING",
        )
        ComplaintHistory.objects.create(
            complaint=c1, status="PENDING", changed_by=citizen,
            remarks="Grievance submitted by citizen via portal.",
        )
        Notification.objects.create(
            user=head, complaint=c1,
            message=f"New complaint #{c1.complaint_id} received for {dept_roads.department_name}.",
        )

        c2 = Complaint.objects.create(
            citizen=citizen,
            department=dept_roads,
            category=cat_pothole,
            assigned_officer=officer1,
            assigned_date=now,
            title="Deep pothole on Station Road",
            location="Station Road near Metro Pillar 42",
            description="Water-filled pothole slowing traffic and risking two-wheeler accidents.",
            priority="HIGH",
            status="IN_PROGRESS",
            resolution_remarks="Site inspected; resurfacing material scheduled.",
        )
        for st, actor, msg in [
            ("PENDING", citizen, "Grievance submitted by citizen via portal."),
            ("ASSIGNED", head, f"Assigned to Officer {officer1.get_full_name()}."),
            ("IN_PROGRESS", officer1, "Site inspected; resurfacing material scheduled."),
        ]:
            ComplaintHistory.objects.create(complaint=c2, status=st, changed_by=actor, remarks=msg)
        Notification.objects.create(
            user=officer1, complaint=c2,
            message=f"Complaint #{c2.complaint_id} has been assigned to you.",
        )
        Notification.objects.create(
            user=citizen, complaint=c2,
            message=f"Complaint #{c2.complaint_id} status updated to In Progress.",
        )

        c3 = Complaint.objects.create(
            citizen=citizen,
            department=dept_water,
            category=cat_leak,
            assigned_officer=officer2,
            assigned_date=now,
            title="Main water pipeline leakage at Ward 5 Park",
            location="Ward 5 Park East Corner",
            description="Continuous clean water leakage from underground joint.",
            priority="EMERGENCY",
            status="RESOLVED",
            resolved_at=now,
            resolution_remarks="Replaced damaged valve joint and pressure-tested line.",
            feedback_rating=5,
            feedback_comment="Resolved within 24 hours. Great response!",
        )
        for st, actor, msg in [
            ("PENDING", citizen, "Grievance submitted by citizen via portal."),
            ("ASSIGNED", head, f"Assigned to Officer {officer2.get_full_name()}."),
            ("RESOLVED", officer2, "Replaced damaged valve joint and pressure-tested line."),
        ]:
            ComplaintHistory.objects.create(complaint=c3, status=st, changed_by=actor, remarks=msg)
        Notification.objects.create(
            user=citizen, complaint=c3,
            message=f"Complaint #{c3.complaint_id} status updated to Resolved.",
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded demo users (dept_head, officer1, officer2, citizen1) and 3 sample complaints ({c1.complaint_id}, {c2.complaint_id}, {c3.complaint_id})."
            )
        )

    def _ensure_user(self, username, email, phone, role, department, first_name, last_name, password):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "phone": phone,
                "role": role,
                "department": department,
                "first_name": first_name,
                "last_name": last_name,
            },
        )
        if created:
            user.set_password(password)
            user.save()
        return user, created
