from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from departments.models import ComplaintCategory, Department
from .forms import ComplaintForm
from .models import Complaint, ComplaintHistory

User = get_user_model()


class Phase2BackendAuditTests(TestCase):
    """Tests covering Phase 2 RBAC, workflow, category, and validation fixes."""

    def setUp(self):
        self.dept_roads = Department.objects.create(department_name="Roads & Transport")
        self.dept_water = Department.objects.create(department_name="Water Supply")
        self.cat_roads = ComplaintCategory.objects.create(
            department=self.dept_roads, name="Potholes"
        )
        self.cat_water = ComplaintCategory.objects.create(
            department=self.dept_water, name="Pipe Leak"
        )

        self.citizen1 = User.objects.create_user(
            username="cit1", email="cit1@example.com", password="Password@123",
            role="CITIZEN", phone="9000000001",
        )
        self.citizen2 = User.objects.create_user(
            username="cit2", email="cit2@example.com", password="Password@123",
            role="CITIZEN", phone="9000000002",
        )
        self.officer_roads = User.objects.create_user(
            username="off1", email="off1@example.com", password="Password@123",
            role="OFFICER", department=self.dept_roads, phone="9000000003",
        )
        self.head_water = User.objects.create_user(
            username="head_w", email="headw@example.com", password="Password@123",
            role="DEPARTMENT_HEAD", department=self.dept_water, phone="9000000004",
        )
        self.admin = User.objects.create_user(
            username="adm1", email="adm1@example.com", password="Password@123",
            role="ADMIN", phone="9000000005",
        )

        self.complaint = Complaint.objects.create(
            citizen=self.citizen1,
            department=self.dept_roads,
            category=self.cat_roads,
            title="=cmd|' /C calc'!A0 Pothole",
            description="Deep pothole on main avenue.",
            location="Main Avenue",
            status="RESOLVED",
        )
        self.history = ComplaintHistory.objects.create(
            complaint=self.complaint,
            status="IN_PROGRESS",
            changed_by=self.officer_roads,
            remarks="Repair crew assigned.",
        )

    def test_complaint_id_and_history_display(self):
        self.assertTrue(self.complaint.complaint_id.startswith("GRV"))
        self.assertEqual(self.history.get_status_display(), "In Progress")

    def test_pdf_and_track_rbac_enforced(self):
        self.client.force_login(self.citizen2)
        self.assertEqual(
            self.client.get(reverse("complaint_pdf", args=[self.complaint.complaint_id])).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("track_complaint", args=[self.complaint.complaint_id])).status_code,
            403,
        )

        self.client.force_login(self.head_water)
        self.assertEqual(
            self.client.get(reverse("complaint_pdf", args=[self.complaint.complaint_id])).status_code,
            403,
        )

        self.client.force_login(self.citizen1)
        resp = self.client.get(reverse("complaint_pdf", args=[self.complaint.complaint_id]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")

    def test_dashboard_reports_and_csv_rbac_and_sanitization(self):
        self.client.force_login(self.citizen1)
        self.assertEqual(self.client.get(reverse("reports")).status_code, 403)
        self.assertEqual(self.client.get(reverse("export_excel")).status_code, 403)

        self.client.force_login(self.admin)
        csv_resp = self.client.get(reverse("export_excel"))
        self.assertEqual(csv_resp.status_code, 200)
        body = csv_resp.content.decode()
        self.assertIn("'=cmd|", body)

    def test_reopen_requires_post(self):
        self.client.force_login(self.citizen1)
        self.client.get(reverse("reopen_complaint", args=[self.complaint.pk]))
        self.complaint.refresh_from_db()
        self.assertEqual(self.complaint.status, "RESOLVED")

        self.client.post(reverse("reopen_complaint", args=[self.complaint.pk]))
        self.complaint.refresh_from_db()
        self.assertEqual(self.complaint.status, "UNDER_REVIEW")

    def test_category_department_mismatch_and_attachment_validation(self):
        bad_pdf = SimpleUploadedFile("script.exe", b"MZ", content_type="application/octet-stream")
        form = ComplaintForm(
            data={
                "department": self.dept_roads.id,
                "category": self.cat_water.id,
                "title": "Mismatch",
                "location": "Street 1",
                "description": "Test",
                "priority": "MEDIUM",
            },
            files={"image": bad_pdf},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("category", form.errors)
        self.assertIn("image", form.errors)

        valid_pdf = SimpleUploadedFile("evidence.pdf", b"%PDF-1.4", content_type="application/pdf")
        form_ok = ComplaintForm(
            data={
                "department": self.dept_roads.id,
                "category": self.cat_roads.id,
                "title": "Valid PDF Complaint",
                "location": "Street 2",
                "description": "Test with PDF",
                "priority": "HIGH",
            },
            files={"image": valid_pdf},
        )
        self.assertTrue(form_ok.is_valid(), form_ok.errors)
