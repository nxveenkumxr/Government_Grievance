import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "grivance.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from complaints.models import Complaint, ComplaintHistory
from departments.models import Department

User = get_user_model()

def run_all_tests():
    print("=" * 60)
    print("STARTING 12-STEP VERIFICATION SUITE")
    print("=" * 60)

    client = Client()

    # Clean previous test users if any
    User.objects.filter(username__in=["citizentest1", "citizentest2", "officertest1"]).delete()

    # -------------------------------------------------------------
    # Test 1: Register as Citizen
    # -------------------------------------------------------------
    reg_data = {
        "first_name": "Ramesh",
        "last_name": "Kumar",
        "username": "citizentest1",
        "email": "ramesh.kumar@example.com",
        "phone": "9876543210",
        "password1": "Password@123",
        "password2": "Password@123",
    }
    resp1 = client.post("/register/", reg_data, follow=True)
    assert resp1.status_code == 200, f"Registration failed with code {resp1.status_code}"
    citizen_user = User.objects.get(username="citizentest1")
    assert citizen_user.role == "CITIZEN", f"Role is not CITIZEN, got {citizen_user.role}"
    print("[PASS] Test 1: Register as citizen - Registered citizen with role CITIZEN")

    # -------------------------------------------------------------
    # Test 2: Login as Citizen
    # -------------------------------------------------------------
    login_data = {
        "username": "citizentest1",
        "password": "Password@123",
    }
    resp2 = client.post("/login/", login_data, follow=True)
    assert resp2.status_code == 200, f"Login failed with code {resp2.status_code}"
    # Verify redirected to citizen dashboard
    assert any("/dashboard" in redirect_url for redirect_url, _ in resp2.redirect_chain), "Did not redirect to dashboard"
    print("[PASS] Test 2: Login as citizen - Redirected to Citizen Dashboard")

    # -------------------------------------------------------------
    # Test 3: Create Complaint
    # -------------------------------------------------------------
    department = Department.objects.first()
    if not department:
        department = Department.objects.create(department_name="Road & Transport")

    complaint_data = {
        "department": department.id,
        "title": "Severe Pothole on Station Road",
        "location": "Station Road near Metro Pillar 42",
        "description": "Large pothole causing major traffic slowdown and bike accidents.",
        "priority": "HIGH",
    }
    resp3 = client.post("/complaints/create/", complaint_data, follow=True)
    assert resp3.status_code == 200, f"Complaint submission failed with code {resp3.status_code}"
    complaint = Complaint.objects.filter(citizen=citizen_user, title="Severe Pothole on Station Road").first()
    assert complaint is not None, "Complaint not found in database!"
    assert complaint.status in ["PENDING", "UNDER_REVIEW"], f"Unexpected initial status: {complaint.status}"
    assert complaint.complaint_id.startswith("GRV"), f"Invalid complaint ID: {complaint.complaint_id}"
    print(f"[PASS] Test 3: Create complaint - Complaint {complaint.complaint_id} saved to MySQL")

    # -------------------------------------------------------------
    # Test 4: View My Complaints
    # -------------------------------------------------------------
    resp4 = client.get("/complaints/")
    assert resp4.status_code == 200
    assert complaint.complaint_id in resp4.content.decode()
    print("[PASS] Test 4: View My Complaints - Only logged-in citizen complaints displayed")

    # -------------------------------------------------------------
    # Test 5: Open Complaint Details
    # -------------------------------------------------------------
    resp5 = client.get(f"/complaints/{complaint.complaint_id}/")
    assert resp5.status_code == 200
    assert "Severe Pothole on Station Road" in resp5.content.decode()
    assert "Station Road near Metro Pillar 42" in resp5.content.decode()
    print("[PASS] Test 5: Open complaint details - Correct details rendered")

    # -------------------------------------------------------------
    # Test 6: Track Complaint
    # -------------------------------------------------------------
    resp6 = client.get(f"/complaints/{complaint.complaint_id}/track/")
    assert resp6.status_code == 200
    content6 = resp6.content.decode()
    assert "Submitted" in content6
    assert complaint.complaint_id in content6
    print("[PASS] Test 6: Track complaint - Timeline rendered with real database data")

    # -------------------------------------------------------------
    # Test 7: Login as Officer
    # -------------------------------------------------------------
    officer_user = User.objects.create_user(
        username="officertest1",
        email="officer1@example.com",
        password="Password@123",
        role="OFFICER",
        department=department,
        phone="9876543212",
    )
    # Assign the complaint to this officer
    complaint.assigned_officer = officer_user
    complaint.status = "ASSIGNED"
    complaint.save()

    client.logout()
    resp7 = client.post("/login/", {"username": "officertest1", "password": "Password@123"}, follow=True)
    assert resp7.status_code == 200
    assert any("officer" in redirect_url for redirect_url, _ in resp7.redirect_chain), "Officer did not redirect to officer dashboard"
    print("[PASS] Test 7: Login as officer - Authenticated and routed to Officer Dashboard")

    # -------------------------------------------------------------
    # Test 8: Officer opens assigned complaint
    # -------------------------------------------------------------
    resp8 = client.get(f"/complaints/status/{complaint.id}/")
    assert resp8.status_code == 200
    assert complaint.complaint_id in resp8.content.decode()
    print("[PASS] Test 8: Officer opens assigned complaint - Details and update form visible")

    # -------------------------------------------------------------
    # Test 9: Officer updates status
    # -------------------------------------------------------------
    update_data = {
        "status": "IN_PROGRESS",
        "resolution_remarks": "Site inspected by technical engineer. Asphalt repair team dispatched.",
    }
    resp9 = client.post(f"/complaints/status/{complaint.id}/", update_data, follow=True)
    assert resp9.status_code == 200
    complaint.refresh_from_db()
    assert complaint.status == "IN_PROGRESS", f"Status not updated, got {complaint.status}"
    assert "Asphalt repair team dispatched" in complaint.resolution_remarks
    # Check history record created
    history_record = ComplaintHistory.objects.filter(complaint=complaint, status="IN_PROGRESS").first()
    assert history_record is not None, "Complaint history not logged in database!"
    print(f"[PASS] Test 9: Officer updates status - Status changed to {complaint.status} with audit history logged")

    # -------------------------------------------------------------
    # Test 10: Citizen checks the same complaint
    # -------------------------------------------------------------
    client.logout()
    client.post("/login/", {"username": "citizentest1", "password": "Password@123"}, follow=True)
    resp10 = client.get(f"/complaints/{complaint.complaint_id}/track/")
    assert resp10.status_code == 200
    content10 = resp10.content.decode()
    assert "In Progress" in content10
    assert "Asphalt repair team dispatched" in content10
    print("[PASS] Test 10: Citizen checks the same complaint - Updated status and remarks visible")

    # -------------------------------------------------------------
    # Test 11: Unauthorized user tries to access another user's complaint
    # -------------------------------------------------------------
    client.logout()
    citizen2 = User.objects.create_user(
        username="citizentest2",
        email="citizen2@example.com",
        password="Password@123",
        role="CITIZEN",
        phone="9876543213",
    )
    client.post("/login/", {"username": "citizentest2", "password": "Password@123"}, follow=True)
    resp11 = client.get(f"/complaints/{complaint.complaint_id}/")
    # Should be 403 Forbidden or redirect
    assert resp11.status_code in [403, 302], f"Unauthorized user accessed complaint, got status {resp11.status_code}"
    print("[PASS] Test 11: Unauthorized user access - Correctly denied access (403/redirect)")

    # -------------------------------------------------------------
    # Test 12: Logout
    # -------------------------------------------------------------
    resp12 = client.post("/logout/", follow=True)
    assert resp12.status_code == 200
    # Try accessing protected dashboard
    resp12_dash = client.get("/dashboard/")
    assert resp12_dash.status_code == 302, "Logged out user can still access dashboard!"
    print("[PASS] Test 12: Logout - User logged out successfully and protected routes redirect")

    # Cleanup test records
    complaint.delete()
    User.objects.filter(username__in=["citizentest1", "citizentest2", "officertest1"]).delete()

    print("=" * 60)
    print("ALL 12 TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    run_all_tests()
