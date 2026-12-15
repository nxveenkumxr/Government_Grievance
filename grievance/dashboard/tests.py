from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from complaints.models import Complaint, ComplaintHistory
from departments.models import ComplaintCategory, Department
from notifications.models import Notification

User = get_user_model()


class AllFourRolesEndToEndWebTests(TestCase):
    """Complete Web Portal E2E verification across Citizen, Dept Head, Officer, and Admin."""

    def setUp(self):
        self.dept = Department.objects.create(department_name="Street Lighting")
        self.other_dept = Department.objects.create(department_name="Drainage")
        self.category = ComplaintCategory.objects.create(
            department=self.dept, name="Broken Streetlight"
        )

        self.admin = User.objects.create_user(
            username="e2e_admin", email="e2e_admin@example.com", password="Password@123",
            role="ADMIN", phone="9300000001",
        )
        self.dept_head = User.objects.create_user(
            username="e2e_head", email="e2e_head@example.com", password="Password@123",
            role="DEPARTMENT_HEAD", department=self.dept, phone="9300000002",
        )
        self.officer = User.objects.create_user(
            username="e2e_officer", email="e2e_officer@example.com", password="Password@123",
            role="OFFICER", department=self.dept, phone="9300000003",
        )
        self.citizen = User.objects.create_user(
            username="e2e_citizen", email="e2e_citizen@example.com", password="Password@123",
            role="CITIZEN", phone="9300000004",
        )

    def test_complete_four_role_web_workflow(self):
        # ------------------------------------------------------------------
        # 1. CITIZEN: Dashboard, Create Complaint, Track, PDF, Role Boundaries
        # ------------------------------------------------------------------
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

        pdf = SimpleUploadedFile("pole.pdf", b"%PDF-1.4", content_type="application/pdf")
        create_resp = self.client.post(
            reverse("complaint_create"),
            {
                "department": self.dept.id,
                "category": self.category.id,
                "title": "Streetlight out near Market",
                "location": "Gandhi Market Road",
                "description": "Three consecutive poles are dark.",
                "priority": "HIGH",
                "image": pdf,
            },
            follow=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        complaint = Complaint.objects.get(title="Streetlight out near Market")
        self.assertEqual(complaint.status, "PENDING")

        self.assertEqual(self.client.get(reverse("my_complaints")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("complaint_detail", args=[complaint.complaint_id])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("track_complaint", args=[complaint.complaint_id])).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("complaint_pdf", args=[complaint.complaint_id])).status_code,
            200,
        )

        # Citizen blocked from staff/admin routes
        self.assertEqual(self.client.get(reverse("manage_users")).status_code, 403)
        self.assertEqual(self.client.get(reverse("manage_departments")).status_code, 403)
        self.assertEqual(self.client.get(reverse("department_complaints")).status_code, 403)
        self.assertEqual(self.client.get(reverse("officer_performance")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_reports")).status_code, 403)

        # ------------------------------------------------------------------
        # 2. DEPARTMENT HEAD: Dashboard, Roster, Officer Perf, Assign, Reports
        # ------------------------------------------------------------------
        self.client.force_login(self.dept_head)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("department_complaints")).status_code, 200)
        self.assertEqual(self.client.get(reverse("officer_performance")).status_code, 200)
        self.assertEqual(self.client.get(reverse("reports")).status_code, 200)
        self.assertEqual(self.client.get(reverse("export_excel")).status_code, 200)

        # Dept Head assigns Officer
        assign_resp = self.client.post(
            reverse("assign_officer", args=[complaint.pk]),
            {"assigned_officer": self.officer.id},
            follow=True,
        )
        self.assertEqual(assign_resp.status_code, 200)
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "ASSIGNED")
        self.assertEqual(complaint.assigned_officer, self.officer)
        self.assertTrue(
            Notification.objects.filter(user=self.officer, complaint=complaint).exists()
        )

        # Dept Head blocked from Admin-only user/dept/admin-report pages
        self.assertEqual(self.client.get(reverse("manage_users")).status_code, 403)
        self.assertEqual(self.client.get(reverse("manage_departments")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_reports")).status_code, 403)

        # ------------------------------------------------------------------
        # 3. OFFICER: Dashboard, Assigned List, Update Status -> RESOLVED
        # ------------------------------------------------------------------
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse("officer_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("officer_complaints")).status_code, 200)
        self.assertEqual(self.client.get(reverse("assign_officer", args=[complaint.pk])).status_code, 403)

        res_resp = self.client.post(
            reverse("update_status", args=[complaint.pk]),
            {
                "status": "RESOLVED",
                "resolution_remarks": "Replaced faulty relay and restored 3 streetlights.",
            },
            follow=True,
        )
        self.assertEqual(res_resp.status_code, 200)
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "RESOLVED")
        self.assertIsNotNone(complaint.resolved_at)

        # ------------------------------------------------------------------
        # 4. CITIZEN: Submit Feedback & Reopen -> Dept Head Closes Case
        # ------------------------------------------------------------------
        self.client.force_login(self.citizen)
        fb_resp = self.client.post(
            reverse("submit_feedback", args=[complaint.complaint_id]),
            {"feedback_rating": 5, "feedback_comment": "Fixed quickly!"},
            follow=True,
        )
        self.assertEqual(fb_resp.status_code, 200)
        complaint.refresh_from_db()
        self.assertEqual(complaint.feedback_rating, 5)

        self.client.post(reverse("reopen_complaint", args=[complaint.pk]))
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "UNDER_REVIEW")

        self.client.force_login(self.dept_head)
        close_resp = self.client.post(
            reverse("update_status", args=[complaint.pk]),
            {"status": "CLOSED", "resolution_remarks": "Verified on site and closed."},
            follow=True,
        )
        self.assertEqual(close_resp.status_code, 200)
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "CLOSED")
        self.assertTrue(ComplaintHistory.objects.filter(complaint=complaint, status="CLOSED").exists())

        # ------------------------------------------------------------------
        # 5. ADMIN: Dashboard, Manage/Edit Users, Depts, Search, Reports CSV/PDF
        # ------------------------------------------------------------------
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("manage_users")).status_code, 200)
        self.assertEqual(self.client.get(reverse("manage_departments")).status_code, 200)
        self.assertEqual(self.client.get(reverse("search_complaints")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin_reports")).status_code, 200)

        csv_resp = self.client.get(reverse("export_complaints_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(complaint.complaint_id, csv_resp.content.decode())

        pdf_resp = self.client.get(reverse("export_complaints_pdf"))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")

        # Admin edits officer's department via edit_user
        edit_resp = self.client.post(
            reverse("edit_user", args=[self.officer.pk]),
            {
                "role": "OFFICER",
                "department": self.other_dept.id,
                "is_active": "on",
            },
            follow=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        self.officer.refresh_from_db()
        self.assertEqual(self.officer.department, self.other_dept)
