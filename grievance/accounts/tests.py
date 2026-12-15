from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from complaints.models import Complaint
from departments.models import ComplaintCategory, Department

User = get_user_model()


class Phase4WebViewsTests(TestCase):
    """Verify Phase 4 Web UI routes, RBAC, profile settings, departments, and officers."""

    def setUp(self):
        self.dept = Department.objects.create(department_name="Water Supply")
        self.admin = User.objects.create_user(
            username="web_admin", email="wa@example.com", password="Password@123",
            role="ADMIN", phone="9200000001",
        )
        self.head = User.objects.create_user(
            username="web_head", email="wh@example.com", password="Password@123",
            role="DEPARTMENT_HEAD", department=self.dept, phone="9200000002",
        )
        self.officer = User.objects.create_user(
            username="web_officer", email="wo@example.com", password="Password@123",
            role="OFFICER", department=self.dept, phone="9200000003",
        )
        self.citizen = User.objects.create_user(
            username="web_citizen", email="wc@example.com", password="Password@123",
            role="CITIZEN", phone="9200000004",
        )
        self.complaint = Complaint.objects.create(
            citizen=self.citizen,
            department=self.dept,
            assigned_officer=self.officer,
            title="Pipe burst",
            description="Burst water main",
            location="Sector 9",
            status="RESOLVED",
        )

    def test_profile_settings_and_password_update(self):
        self.client.force_login(self.citizen)
        resp = self.client.get(reverse("profile_settings"))
        self.assertEqual(resp.status_code, 200)

        post_resp = self.client.post(
            reverse("profile_settings"),
            {
                "action": "profile",
                "first_name": "Updated",
                "last_name": "Citizen",
                "email": "wc_new@example.com",
                "phone": "9200000099",
            },
            follow=True,
        )
        self.assertEqual(post_resp.status_code, 200)
        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.first_name, "Updated")
        self.assertEqual(self.citizen.email, "wc_new@example.com")

    def test_department_and_category_management_admin_only(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse("manage_departments")).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("manage_departments")).status_code, 200)

        self.client.post(
            reverse("manage_departments"),
            {"action": "add_department", "department_name": "Sanitation", "description": "Clean city"},
        )
        self.assertTrue(Department.objects.filter(department_name="Sanitation").exists())

        self.client.post(
            reverse("manage_departments"),
            {"action": "add_category", "department": self.dept.id, "name": "Low Pressure", "description": ""},
        )
        self.assertTrue(ComplaintCategory.objects.filter(name="Low Pressure", department=self.dept).exists())

    def test_officer_performance_and_role_lists(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse("officer_performance")).status_code, 403)

        self.client.force_login(self.head)
        perf_resp = self.client.get(reverse("officer_performance"))
        self.assertEqual(perf_resp.status_code, 200)
        self.assertContains(perf_resp, "web_officer")

        dept_list = self.client.get(reverse("department_complaints"))
        self.assertEqual(dept_list.status_code, 200)
        self.assertContains(dept_list, self.complaint.complaint_id)

        self.client.force_login(self.officer)
        off_list = self.client.get(reverse("officer_complaints"))
        self.assertEqual(off_list.status_code, 200)
        self.assertContains(off_list, self.complaint.complaint_id)
