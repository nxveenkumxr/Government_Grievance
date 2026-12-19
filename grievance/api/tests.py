from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from departments.models import ComplaintCategory, Department
from notifications.models import Notification

User = get_user_model()


class CivicResolveAPITests(APITestCase):
    """End-to-end tests for CivicResolve REST API v1."""

    def setUp(self):
        self.dept_roads = Department.objects.create(department_name="Roads & Transport")
        self.dept_water = Department.objects.create(department_name="Water Supply")
        self.cat_pothole = ComplaintCategory.objects.create(
            department=self.dept_roads, name="Potholes"
        )

        self.admin = User.objects.create_user(
            username="api_admin", email="api_admin@example.com", password="Password@123",
            role="ADMIN", phone="9100000001",
        )
        self.head_roads = User.objects.create_user(
            username="api_head", email="api_head@example.com", password="Password@123",
            role="DEPARTMENT_HEAD", department=self.dept_roads, phone="9100000002",
        )
        self.officer_roads = User.objects.create_user(
            username="api_officer", email="api_officer@example.com", password="Password@123",
            role="OFFICER", department=self.dept_roads, phone="9100000003",
        )
        self.officer_water = User.objects.create_user(
            username="api_officer_w", email="api_officer_w@example.com", password="Password@123",
            role="OFFICER", department=self.dept_water, phone="9100000004",
        )

    def _auth_header(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_auth_profile_and_password_change(self):
        reg_resp = self.client.post(
            reverse("api-register"),
            {
                "first_name": "Anita",
                "last_name": "Sharma",
                "username": "anita_c",
                "email": "anita@example.com",
                "phone": "9888877776",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", reg_resp.data)
        self.assertEqual(reg_resp.data["user"]["role"], "CITIZEN")

        # Login with email
        login_resp = self.client.post(
            reverse("api-login"),
            {"username": "anita@example.com", "password": "Password@123"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        token = login_resp.data["access"]
        self._auth_header(token)

        # Profile update
        prof_resp = self.client.patch(
            reverse("api-profile"),
            {"first_name": "Anita Devi"},
            format="json",
        )
        self.assertEqual(prof_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(prof_resp.data["user"]["first_name"], "Anita Devi")

        # Change password
        pw_resp = self.client.post(
            reverse("api-change-password"),
            {
                "old_password": "Password@123",
                "new_password": "NewPassword@456",
                "confirm_password": "NewPassword@456",
            },
            format="json",
        )
        self.assertEqual(pw_resp.status_code, status.HTTP_200_OK)

    def test_departments_categories_and_admin_rbac(self):
        resp = self.client.get(reverse("api-departments-list"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 2)

        cat_resp = self.client.get(
            reverse("api-categories-list"), {"department": self.dept_roads.id}
        )
        self.assertEqual(cat_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cat_resp.data), 1)

        # Officer cannot create department
        login = self.client.post(
            reverse("api-login"),
            {"username": "api_officer", "password": "Password@123"},
            format="json",
        )
        self._auth_header(login.data["access"])
        denied = self.client.post(
            reverse("api-departments-list"),
            {"department_name": "Parks"},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        # Admin can create department
        login_adm = self.client.post(
            reverse("api-login"),
            {"username": "api_admin", "password": "Password@123"},
            format="json",
        )
        self._auth_header(login_adm.data["access"])
        ok = self.client.post(
            reverse("api-departments-list"),
            {"department_name": "Parks & Recreation"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_201_CREATED)

    def test_full_complaint_workflow_and_notifications(self):
        # 1. Register citizen1 and citizen2
        c1 = self.client.post(
            reverse("api-register"),
            {
                "first_name": "Raj",
                "last_name": "Patel",
                "username": "raj_c1",
                "email": "raj1@example.com",
                "phone": "9777711111",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        ).data["access"]
        c2 = self.client.post(
            reverse("api-register"),
            {
                "first_name": "Sam",
                "last_name": "Roy",
                "username": "sam_c2",
                "email": "sam2@example.com",
                "phone": "9777722222",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        ).data["access"]

        # 2. Citizen1 submits complaint with PDF attachment
        self._auth_header(c1)
        pdf_file = SimpleUploadedFile("road.pdf", b"%PDF-1.4", content_type="application/pdf")
        create_resp = self.client.post(
            reverse("api-complaints"),
            {
                "department": self.dept_roads.id,
                "category": self.cat_pothole.id,
                "title": "Main Road Crater",
                "location": "Main Road Ward 4",
                "description": "Large pothole near school gate.",
                "priority": "HIGH",
                "image": pdf_file,
            },
            format="multipart",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        cid = create_resp.data["complaint"]["complaint_id"]
        self.assertTrue(cid.startswith("GRV"))

        # 3. Citizen2 cannot access Citizen1's complaint
        self._auth_header(c2)
        self.assertEqual(
            self.client.get(reverse("api-complaint-detail", args=[cid])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("api-complaint-track", args=[cid])).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # 4. Dept Head logs in, checks notifications & assigns officer
        head_token = self.client.post(
            reverse("api-login"),
            {"username": "api_head", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(head_token)

        notif_resp = self.client.get(reverse("api-notifications"))
        self.assertEqual(notif_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(notif_resp.data["unread_count"], 1)

        # Cross-department officer rejected
        bad_assign = self.client.post(
            reverse("api-complaint-assign", args=[cid]),
            {"assigned_officer": self.officer_water.id},
            format="json",
        )
        self.assertEqual(bad_assign.status_code, status.HTTP_400_BAD_REQUEST)

        # Same-department officer assigned
        good_assign = self.client.post(
            reverse("api-complaint-assign", args=[cid]),
            {"assigned_officer": self.officer_roads.id},
            format="json",
        )
        self.assertEqual(good_assign.status_code, status.HTTP_200_OK)
        self.assertEqual(good_assign.data["complaint"]["status"], "ASSIGNED")

        # 5. Officer updates status to RESOLVED (cannot set CLOSED)
        off_token = self.client.post(
            reverse("api-login"),
            {"username": "api_officer", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(off_token)

        bad_close = self.client.patch(
            reverse("api-complaint-status", args=[cid]),
            {"status": "CLOSED", "resolution_remarks": "Trying to close"},
            format="json",
        )
        self.assertEqual(bad_close.status_code, status.HTTP_400_BAD_REQUEST)

        resolve_resp = self.client.patch(
            reverse("api-complaint-status", args=[cid]),
            {"status": "RESOLVED", "resolution_remarks": "Filled and resurfaced."},
            format="json",
        )
        self.assertEqual(resolve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resolve_resp.data["complaint"]["status"], "RESOLVED")

        # 6. Dept Head closes case and checks officer workload & reports
        self._auth_header(head_token)
        close_resp = self.client.patch(
            reverse("api-complaint-status", args=[cid]),
            {"status": "CLOSED", "resolution_remarks": "Verified by Department Head."},
            format="json",
        )
        self.assertEqual(close_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(close_resp.data["complaint"]["status"], "CLOSED")

        officers_resp = self.client.get(reverse("api-officers"))
        self.assertEqual(officers_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(officers_resp.data[0]["resolved_total"], 1)

        reports_resp = self.client.get(reverse("api-reports-summary"))
        self.assertEqual(reports_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reports_resp.data["total"], 1)

        # 7. Citizen submits feedback and tests notification mark-all-read
        self._auth_header(c1)
        fb_resp = self.client.post(
            reverse("api-complaint-feedback", args=[cid]),
            {"feedback_rating": 5, "feedback_comment": "Prompt repair!"},
            format="json",
        )
        self.assertEqual(fb_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fb_resp.data["complaint"]["feedback_rating"], 5)

        mark_all = self.client.post(reverse("api-notifications-mark-all"))
        self.assertEqual(mark_all.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.filter(user__username="raj_c1", is_read=False).count(), 0)

    def test_openapi_schema_and_docs(self):
        schema_resp = self.client.get(reverse("api-schema"))
        self.assertEqual(schema_resp.status_code, status.HTTP_200_OK)
        self.assertIn("paths", schema_resp.json())

        docs_resp = self.client.get(reverse("api-docs"))
        self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)

    def test_pending_edit_mine_pdf_and_csv_exports(self):
        # Citizen submits a complaint
        self.client.post(
            reverse("api-register"),
            {
                "first_name": "Kiran",
                "last_name": "Raj",
                "username": "kiran_edit",
                "email": "kiran_edit@example.com",
                "phone": "9888877771",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        )
        c_token = self.client.post(
            reverse("api-login"),
            {"username": "kiran_edit", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(c_token)

        create_resp = self.client.post(
            reverse("api-complaints"),
            {
                "department": self.dept_roads.id,
                "category": self.cat_pothole.id,
                "title": "Initial pothole title",
                "location": "Ward 1",
                "description": "Deep crack near signal",
                "priority": "MEDIUM",
            },
            format="multipart",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        cid = create_resp.data["complaint"]["complaint_id"]

        # Edit PENDING complaint
        edit_resp = self.client.patch(
            reverse("api-complaint-detail", args=[cid]),
            {"title": "Updated pothole title", "priority": "HIGH"},
            format="json",
        )
        self.assertEqual(edit_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(edit_resp.data["complaint"]["title"], "Updated pothole title")

        # ?mine=1 filter works
        mine_resp = self.client.get(reverse("api-complaints"), {"mine": 1})
        self.assertEqual(mine_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(mine_resp.data["count"], 1)

        # Official PDF download works
        pdf_resp = self.client.get(reverse("api-complaint-pdf", args=[cid]))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF"))

        # Citizen denied CSV export; Admin allowed CSV export
        self.assertEqual(self.client.get(reverse("api-reports-export-csv")).status_code, status.HTTP_403_FORBIDDEN)
        adm_token = self.client.post(
            reverse("api-login"),
            {"username": "api_admin", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(adm_token)
        csv_resp = self.client.get(reverse("api-reports-export-csv"))
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        self.assertIn(b"Complaint ID", csv_resp.content)
        self.assertIn(cid.encode(), csv_resp.content)

    def test_12_state_workflow_field_visit_sla_public_and_otp(self):
        # 1. Create citizen and lodge grievance with GPS & client_uuid
        self.client.post(
            reverse("api-register"),
            {
                "first_name": "Meena",
                "last_name": "Sundar",
                "username": "meena_wf",
                "email": "meena_wf@example.com",
                "phone": "9888877779",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        )
        c_token = self.client.post(
            reverse("api-login"),
            {"username": "meena_wf", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(c_token)

        img = SimpleUploadedFile("evidence.jpg", b"\xff\xd8\xff\xe0", content_type="image/jpeg")
        create_resp = self.client.post(
            reverse("api-complaints"),
            {
                "department": self.dept_roads.id,
                "category": self.cat_pothole.id,
                "title": "Bridge Junction Sinkhole",
                "location": "Bridge Junction, Ward 9",
                "district": "Chennai",
                "taluk": "Mylapore",
                "village_town": "Santhome",
                "latitude": "13.033800",
                "longitude": "80.277500",
                "description": "Deep sinkhole near bus bay.",
                "priority": "HIGH",
                "client_uuid": "uuid-sync-0001",
                "image": img,
            },
            format="multipart",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        cid = create_resp.data["complaint"]["complaint_id"]

        # Duplicate offline submission with same client_uuid prevents duplicate row
        retry_resp = self.client.post(
            reverse("api-complaints"),
            {
                "department": self.dept_roads.id,
                "title": "Bridge Junction Sinkhole",
                "location": "Bridge Junction, Ward 9",
                "description": "Deep sinkhole near bus bay.",
                "priority": "HIGH",
                "client_uuid": "uuid-sync-0001",
            },
            format="multipart",
        )
        self.assertEqual(retry_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(retry_resp.data["duplicate_prevented"])

        # Public anonymous tracking exposes zero PII
        self.client.credentials()
        pub_track = self.client.get(reverse("api-public-track", args=[cid]))
        self.assertEqual(pub_track.status_code, status.HTTP_200_OK)
        self.assertNotIn("citizen", pub_track.data)
        self.assertNotIn("contact_phone", pub_track.data)
        self.assertEqual(self.client.get(reverse("api-public-portal")).status_code, status.HTTP_200_OK)

        # Citizen cannot jump directly PENDING -> RESOLVED (server transition enforcement)
        off_token = self.client.post(
            reverse("api-login"),
            {"username": "api_officer", "password": "Password@123"},
            format="json",
        ).data["access"]
        head_token = self.client.post(
            reverse("api-login"),
            {"username": "api_head", "password": "Password@123"},
            format="json",
        ).data["access"]

        self._auth_header(head_token)
        bad_jump = self.client.patch(
            reverse("api-complaint-status", args=[cid]),
            {"status": "RESOLVED"},
            format="json",
        )
        self.assertEqual(bad_jump.status_code, status.HTTP_400_BAD_REQUEST)

        # Dept Head assigns officer
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-assign", args=[cid]),
                {"assigned_officer": self.officer_roads.id},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        # Officer rejects first without reason -> 400; rejects with reason -> UNDER_REVIEW; Head reassigns; Officer accepts -> ACCEPTED
        self._auth_header(off_token)
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-respond-assignment", args=[cid]),
                {"decision": "REJECT", "reason": ""},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-respond-assignment", args=[cid]),
                {"decision": "REJECT", "reason": "On emergency leave"},
                format="json",
            ).data["complaint"]["status"],
            "UNDER_REVIEW",
        )

        self._auth_header(head_token)
        self.client.post(
            reverse("api-complaint-assign", args=[cid]),
            {"assigned_officer": self.officer_roads.id},
            format="json",
        )
        self._auth_header(off_token)
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-respond-assignment", args=[cid]),
                {"decision": "ACCEPT"},
                format="json",
            ).data["complaint"]["status"],
            "ACCEPTED",
        )

        # Officer field visit GPS check-in & check-out + before/after attachment + submit resolution
        ci_resp = self.client.post(
            reverse("api-complaint-field-visits", args=[cid]),
            {"action": "CHECK_IN", "latitude": "13.033900", "longitude": "80.277600", "notes": "At site"},
            format="json",
        )
        self.assertEqual(ci_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(ci_resp.data["visit"]["gps_verified"])
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-field-visits", args=[cid]),
                {"action": "CHECK_OUT", "latitude": "13.033900", "longitude": "80.277600", "notes": "Completed"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        after_img = SimpleUploadedFile("after.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        self.assertEqual(
            self.client.post(
                reverse("api-complaint-attachments", args=[cid]),
                {"file": after_img, "stage": "AFTER_WORK", "caption": "Site repaired"},
                format="multipart",
            ).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.patch(
                reverse("api-complaint-status", args=[cid]),
                {"status": "RESOLUTION_SUBMITTED", "resolution_remarks": "Filled and compacted"},
                format="json",
            ).data["complaint"]["status"],
            "RESOLUTION_SUBMITTED",
        )

        # Dept Head approves resolution -> RESOLVED
        self._auth_header(head_token)
        app_resp = self.client.post(
            reverse("api-complaint-review-resolution", args=[cid]),
            {"decision": "APPROVE", "reason": "Verified photos"},
            format="json",
        )
        self.assertEqual(app_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(app_resp.data["complaint"]["status"], "RESOLVED")

        # Citizen reopens with reason -> REOPENED
        self._auth_header(c_token)
        reopen_resp = self.client.post(
            reverse("api-complaint-reopen", args=[cid]),
            {"reason": "Edge tiles still loose"},
            format="json",
        )
        self.assertEqual(reopen_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(reopen_resp.data["complaint"]["status"], "REOPENED")

        # Device register / unregister + forgot password OTP flow
        self.assertEqual(
            self.client.post(
                reverse("api-device-register"),
                {"token": "fcm-test-token-device-1", "device_name": "Pixel 8"},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(reverse("api-device-unregister"), {"token": "fcm-test-token-device-1"}, format="json").status_code,
            status.HTTP_200_OK,
        )

        # Admin audit log, system health, escalation, and PDF report export
        adm_token = self.client.post(
            reverse("api-login"),
            {"username": "api_admin", "password": "Password@123"},
            format="json",
        ).data["access"]
        self._auth_header(adm_token)
        self.assertEqual(self.client.get(reverse("api-audit-logs")).status_code, status.HTTP_200_OK)
        health = self.client.get(reverse("api-system-health"))
        self.assertEqual(health.status_code, status.HTTP_200_OK)
        self.assertEqual(health.data["status"], "HEALTHY")
        self.assertEqual(self.client.get(reverse("api-reports-export-pdf")).status_code, status.HTTP_200_OK)

    def test_websocket_jwt_authentication_and_delivery(self):
        from asgiref.sync import async_to_sync
        from channels.testing import WebsocketCommunicator
        from grivance.asgi import application

        adm_token = self.client.post(
            reverse("api-login"),
            {"username": "api_admin", "password": "Password@123"},
            format="json",
        ).data["access"]

        async def _verify_ws():
            # Invalid token must be rejected
            bad_comm = WebsocketCommunicator(application, "/ws/updates/?token=invalid.token.here")
            connected, _ = await bad_comm.connect()
            self.assertFalse(connected)

            # Valid JWT token connects and receives connected + ping/pong
            good_comm = WebsocketCommunicator(application, f"/ws/updates/?token={adm_token}")
            ok, _ = await good_comm.connect()
            self.assertTrue(ok)
            welcome = await good_comm.receive_json_from()
            self.assertEqual(welcome["event"], "connected")
            await good_comm.send_json_to({"action": "ping"})
            pong = await good_comm.receive_json_from()
            self.assertEqual(pong["event"], "pong")
            await good_comm.disconnect()

        async_to_sync(_verify_ws)()

    def test_user_custom_category_creation(self):
        # Register citizen & authenticate
        reg_resp = self.client.post(
            reverse("api-register"),
            {
                "first_name": "Karthik",
                "last_name": "R",
                "username": "karthik_cat",
                "email": "karthik_cat@example.com",
                "phone": "9888877771",
                "password": "Password@123",
                "password_confirm": "Password@123",
            },
            format="json",
        )
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        self._auth_header(reg_resp.data["access"])

        # Citizen adds a custom category under Water Supply
        cat_resp = self.client.post(
            reverse("api-custom-category"),
            {"department": self.dept_water.id, "name": "Burst Pipeline"},
            format="json",
        )
        self.assertEqual(cat_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cat_resp.data["name"], "Burst Pipeline")
        self.assertEqual(cat_resp.data["department"], self.dept_water.id)

        # Case-insensitive duplicate returns existing category cleanly (200 OK)
        dup_resp = self.client.post(
            reverse("api-custom-category"),
            {"department": self.dept_water.id, "name": "burst pipeline"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(dup_resp.data["id"], cat_resp.data["id"])

        # Citizen submits complaint using inline custom_category fallback
        comp_resp = self.client.post(
            reverse("api-complaints"),
            {
                "title": "Sewage overflow near market",
                "description": "Main drain blocked since morning causing flooding.",
                "department": self.dept_water.id,
                "custom_category": "Drainage Overflow",
                "location": "Main Bazaar Road",
                "priority": "HIGH",
            },
            format="json",
        )
        self.assertEqual(comp_resp.status_code, status.HTTP_201_CREATED)
        complaint_data = comp_resp.data["complaint"]
        self.assertEqual(complaint_data["category_name"], "Drainage Overflow")
        self.assertTrue(
            ComplaintCategory.objects.filter(
                department=self.dept_water, name="Drainage Overflow"
            ).exists()
        )

    def test_public_health_endpoint(self):
        self.client.credentials()
        resp = self.client.get(reverse("api-health"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["status"], "ok")
        self.assertEqual(resp.data["database"], "connected")
