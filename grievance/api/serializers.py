import re
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from complaints.models import Complaint, ComplaintAttachment, ComplaintHistory, OfficerAssignment
from complaints.views import compute_complaint_timeline
from complaints.workflow import validate_status_transition
from citizens.models import CitizenProfile
from departments.models import ComplaintCategory, ComplaintSubcategory, Department, SLAPolicy
from notifications.models import DeviceToken, Notification
from officers.models import FieldVisit, OfficerProfile
from reports.models import Announcement, HelpFAQ, SystemAuditLog

User = get_user_model()


def _abs_file_url(request, file_field):
    if not file_field:
        return None
    url = file_field.url
    return request.build_absolute_uri(url) if request else url


class DepartmentSerializer(serializers.ModelSerializer):
    category_count = serializers.IntegerField(source="categories.count", read_only=True)

    class Meta:
        model = Department
        fields = ["id", "department_name", "description", "is_active", "created_at", "category_count"]
        read_only_fields = ["id", "created_at", "category_count"]


class ComplaintCategorySerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.department_name", read_only=True)

    class Meta:
        model = ComplaintCategory
        fields = ["id", "department", "department_name", "name", "description", "is_active", "created_at"]
        read_only_fields = ["id", "created_at", "department_name"]


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    department_name = serializers.CharField(source="department.department_name", read_only=True, default=None)
    photo_url = serializers.SerializerMethodField()
    address_line = serializers.SerializerMethodField()
    district = serializers.SerializerMethodField()
    taluk = serializers.SerializerMethodField()
    village_town = serializers.SerializerMethodField()
    pincode = serializers.SerializerMethodField()
    preferred_language = serializers.SerializerMethodField()
    badge_number = serializers.SerializerMethodField()
    designation = serializers.SerializerMethodField()
    is_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone",
            "role",
            "role_display",
            "department",
            "department_name",
            "is_active",
            "date_joined",
            "photo_url",
            "address_line",
            "district",
            "taluk",
            "village_town",
            "pincode",
            "preferred_language",
            "badge_number",
            "designation",
            "is_verified",
        ]

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

    def _citizen_prof(self, obj):
        try:
            return obj.citizen_profile
        except CitizenProfile.DoesNotExist:
            return None

    def _officer_prof(self, obj):
        try:
            return obj.officer_profile
        except OfficerProfile.DoesNotExist:
            return None

    def get_photo_url(self, obj):
        cp = self._citizen_prof(obj)
        op = self._officer_prof(obj)
        photo = (cp.profile_photo if cp and cp.profile_photo else None) or (
            op.profile_photo if op and op.profile_photo else None
        )
        return _abs_file_url(self.context.get("request"), photo)

    def get_address_line(self, obj):
        cp = self._citizen_prof(obj)
        return cp.address_line if cp else ""

    def get_district(self, obj):
        cp = self._citizen_prof(obj)
        op = self._officer_prof(obj)
        return (cp.district if cp and cp.district else None) or (op.district if op else "")

    def get_taluk(self, obj):
        cp = self._citizen_prof(obj)
        return cp.taluk if cp else ""

    def get_village_town(self, obj):
        cp = self._citizen_prof(obj)
        return cp.village_town if cp else ""

    def get_pincode(self, obj):
        cp = self._citizen_prof(obj)
        return cp.pincode if cp else ""

    def get_preferred_language(self, obj):
        cp = self._citizen_prof(obj)
        return cp.preferred_language if cp else "en"

    def get_badge_number(self, obj):
        op = self._officer_prof(obj)
        return op.badge_number if op else ""

    def get_designation(self, obj):
        op = self._officer_prof(obj)
        return op.designation if op else ""

    def get_is_verified(self, obj):
        cp = self._citizen_prof(obj)
        return bool(cp.is_verified) if cp else False


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "phone",
            "password",
            "password_confirm",
        ]

    def validate_username(self, value):
        username = value.strip()
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError("This username is already taken.")
        return username

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_phone(self, value):
        digits = re.sub(r"\D", "", value.strip())
        if len(digits) < 10 or len(digits) > 15:
            raise serializers.ValidationError("Phone number must contain 10 to 15 digits.")
        if User.objects.filter(phone=digits).exists() or User.objects.filter(phone=value.strip()).exists():
            raise serializers.ValidationError("An account with this phone number already exists.")
        return digits

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.role = "CITIZEN"
        user.department = None
        user.set_password(password)
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(help_text="Username or email address")
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs.get("username", "").strip()
        password = attrs.get("password", "")

        username_to_auth = identifier
        if "@" in identifier:
            user_by_email = User.objects.filter(email__iexact=identifier).first()
            if user_by_email:
                username_to_auth = user_by_email.username

        user = authenticate(
            request=self.context.get("request"),
            username=username_to_auth,
            password=password,
        )
        if user is None:
            raise serializers.ValidationError("Invalid username/email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account has been deactivated.")

        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": user,
        }


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone"]

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_phone(self, value):
        digits = re.sub(r"\D", "", value.strip())
        if len(digits) < 10 or len(digits) > 15:
            raise serializers.ValidationError("Phone number must contain 10 to 15 digits.")
        if (
            User.objects.filter(phone=digits).exclude(pk=self.instance.pk).exists()
            or User.objects.filter(phone=value.strip()).exclude(pk=self.instance.pk).exists()
        ):
            raise serializers.ValidationError("An account with this phone number already exists.")
        return digits


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})
        validate_password(attrs["new_password"], user=self.context["request"].user)
        return attrs


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["role", "department", "is_active"]

    def validate(self, attrs):
        role = attrs.get("role", self.instance.role)
        department = attrs.get("department", self.instance.department)
        request_user = self.context["request"].user

        if role in ("OFFICER", "DEPARTMENT_HEAD") and not department:
            raise serializers.ValidationError(
                {"department": "Department is required for Officer and Department Head."}
            )
        if self.instance.pk == request_user.pk:
            if role != "ADMIN":
                raise serializers.ValidationError({"role": "Administrator cannot downgrade own role."})
            if attrs.get("is_active") is False:
                raise serializers.ValidationError({"is_active": "Administrator cannot deactivate own account."})
        return attrs

    def update(self, instance, validated_data):
        instance.role = validated_data.get("role", instance.role)
        instance.is_active = validated_data.get("is_active", instance.is_active)
        if instance.role in ("CITIZEN", "ADMIN"):
            instance.department = None
        else:
            instance.department = validated_data.get("department", instance.department)
        instance.save()
        return instance


class AdminCreateUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone", "role", "department", "is_active", "password"]

    def validate_username(self, value):
        u = value.strip()
        if User.objects.filter(username__iexact=u).exists():
            raise serializers.ValidationError("Username already exists.")
        return u

    def validate_email(self, value):
        e = value.strip().lower()
        if User.objects.filter(email__iexact=e).exists():
            raise serializers.ValidationError("Email already exists.")
        return e

    def validate_phone(self, value):
        digits = re.sub(r"\D", "", value.strip())
        if len(digits) < 10 or len(digits) > 15:
            raise serializers.ValidationError("Phone number must contain 10 to 15 digits.")
        if User.objects.filter(phone=digits).exists():
            raise serializers.ValidationError("Phone number already exists.")
        return digits

    def validate(self, attrs):
        role = attrs.get("role", "OFFICER")
        department = attrs.get("department")
        if role in ("OFFICER", "DEPARTMENT_HEAD") and not department:
            raise serializers.ValidationError({"department": "Department is required for Officer and Department Head."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        if validated_data.get("role") in ("CITIZEN", "ADMIN"):
            validated_data["department"] = None
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ForgotPasswordRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(help_text="Username or registered email")


class ResetPasswordConfirmSerializer(serializers.Serializer):
    identifier = serializers.CharField()
    otp = serializers.CharField(max_length=8)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        validate_password(attrs["new_password"])
        return attrs


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["id", "title", "body", "target_role", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class HelpFAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelpFAQ
        fields = ["id", "question", "answer", "question_ta", "answer_ta", "display_order", "is_active"]
        read_only_fields = ["id"]


class SystemAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = SystemAuditLog
        fields = ["id", "actor", "actor_name", "action", "target_type", "target_id", "detail", "ip_address", "created_at"]

    def get_actor_name(self, obj):
        return (obj.actor.get_full_name() or obj.actor.username) if obj.actor else "System"


class ComplaintSubcategorySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    routed_department_name = serializers.CharField(source="routed_department.department_name", read_only=True, default=None)

    class Meta:
        model = ComplaintSubcategory
        fields = [
            "id", "category", "category_name", "name", "description",
            "routed_department", "routed_department_name", "is_active", "created_at",
        ]
        read_only_fields = ["id", "created_at", "category_name", "routed_department_name"]


class SLAPolicySerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.department_name", read_only=True)

    class Meta:
        model = SLAPolicy
        fields = ["id", "department", "department_name", "priority", "resolution_hours", "escalation_hours", "is_active"]
        read_only_fields = ["id", "department_name"]


class ComplaintAttachmentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ComplaintAttachment
        fields = [
            "id", "file_url", "media_type", "stage", "uploaded_by_name",
            "latitude", "longitude", "caption", "created_at",
        ]

    def get_file_url(self, obj):
        return _abs_file_url(self.context.get("request"), obj.file)

    def get_uploaded_by_name(self, obj):
        if not obj.uploaded_by:
            return None
        return obj.uploaded_by.get_full_name() or obj.uploaded_by.username


class OfficerAssignmentSerializer(serializers.ModelSerializer):
    officer_name = serializers.SerializerMethodField()

    class Meta:
        model = OfficerAssignment
        fields = ["id", "officer", "officer_name", "status", "reason", "responded_at", "created_at"]

    def get_officer_name(self, obj):
        return obj.officer.get_full_name() or obj.officer.username


class FieldVisitSerializer(serializers.ModelSerializer):
    officer_name = serializers.SerializerMethodField()
    complaint_code = serializers.CharField(source="complaint.complaint_id", read_only=True)

    class Meta:
        model = FieldVisit
        fields = [
            "id", "complaint", "complaint_code", "officer", "officer_name",
            "check_in_at", "check_in_lat", "check_in_lng",
            "check_out_at", "check_out_lat", "check_out_lng",
            "gps_verified", "notes",
        ]
        read_only_fields = ["id", "complaint_code", "officer", "officer_name", "check_in_at"]

    def get_officer_name(self, obj):
        return obj.officer.get_full_name() or obj.officer.username


class DeviceTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceToken
        fields = ["id", "token", "platform", "device_name", "is_active", "last_seen_at"]
        read_only_fields = ["id", "last_seen_at"]


class ComplaintHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ComplaintHistory
        fields = ["id", "status", "status_display", "changed_by_name", "changed_at", "remarks"]

    def get_changed_by_name(self, obj):
        if not obj.changed_by:
            return "System"
        return obj.changed_by.get_full_name() or obj.changed_by.username


class ComplaintListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    department_name = serializers.CharField(source="department.department_name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    subcategory_name = serializers.CharField(source="subcategory.name", read_only=True, default=None)
    citizen_name = serializers.SerializerMethodField()
    assigned_officer_name = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id",
            "complaint_id",
            "title",
            "location",
            "district",
            "taluk",
            "village_town",
            "latitude",
            "longitude",
            "contact_phone",
            "priority",
            "priority_display",
            "status",
            "status_display",
            "department",
            "department_name",
            "category",
            "category_name",
            "subcategory",
            "subcategory_name",
            "citizen_name",
            "assigned_officer",
            "assigned_officer_name",
            "image_url",
            "due_at",
            "is_overdue",
            "created_at",
            "updated_at",
        ]

    def get_citizen_name(self, obj):
        return obj.citizen.get_full_name() or obj.citizen.username

    def get_assigned_officer_name(self, obj):
        if not obj.assigned_officer:
            return None
        return obj.assigned_officer.get_full_name() or obj.assigned_officer.username

    def get_image_url(self, obj):
        return _abs_file_url(self.context.get("request"), obj.image)


class ComplaintDetailSerializer(ComplaintListSerializer):
    citizen = UserSummarySerializer(read_only=True)
    assigned_officer_detail = UserSummarySerializer(source="assigned_officer", read_only=True)
    resolved_image_url = serializers.SerializerMethodField()
    history = ComplaintHistorySerializer(many=True, read_only=True)
    attachments = ComplaintAttachmentSerializer(many=True, read_only=True)
    field_visits = FieldVisitSerializer(many=True, read_only=True)
    assignments = OfficerAssignmentSerializer(many=True, read_only=True)
    duplicate_of_code = serializers.CharField(source="duplicate_of.complaint_id", read_only=True, default=None)
    timeline = serializers.SerializerMethodField()

    class Meta(ComplaintListSerializer.Meta):
        fields = ComplaintListSerializer.Meta.fields + [
            "description",
            "citizen",
            "assigned_officer_detail",
            "assigned_date",
            "accepted_at",
            "escalated_at",
            "duplicate_of",
            "duplicate_of_code",
            "resolution_remarks",
            "resolved_image_url",
            "resolved_at",
            "feedback_rating",
            "feedback_comment",
            "attachments",
            "field_visits",
            "assignments",
            "history",
            "timeline",
        ]

    def get_resolved_image_url(self, obj):
        return _abs_file_url(self.context.get("request"), obj.resolved_image)

    def get_timeline(self, obj):
        timeline, _, _ = compute_complaint_timeline(obj)
        return timeline


class ComplaintCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = [
            "department", "category", "subcategory", "title", "location",
            "district", "taluk", "village_town", "latitude", "longitude",
            "contact_phone", "description", "priority", "image", "client_uuid",
        ]

    def validate_contact_phone(self, value):
        phone = (value or "").strip()
        if not phone:
            return ""
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 10 or len(digits) > 15:
            raise serializers.ValidationError("Phone number must contain 10 to 15 digits.")
        return digits

    def validate_department(self, value):
        if not value.is_active:
            raise serializers.ValidationError("Selected department is currently inactive.")
        return value

    def validate(self, attrs):
        department = attrs.get("department")
        category = attrs.get("category")
        subcategory = attrs.get("subcategory")
        if category and department and category.department_id != department.id:
            raise serializers.ValidationError(
                {"category": "Selected category does not belong to the chosen department."}
            )
        if subcategory and category and subcategory.category_id != category.id:
            raise serializers.ValidationError(
                {"subcategory": "Selected subcategory does not belong to the chosen category."}
            )
        return attrs


class AssignOfficerSerializer(serializers.Serializer):
    assigned_officer = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="OFFICER", is_active=True)
    )
    priority = serializers.ChoiceField(choices=Complaint.PRIORITY_CHOICES, required=False)
    due_hours = serializers.IntegerField(min_value=1, max_value=720, required=False)

    def validate_assigned_officer(self, officer):
        complaint = self.context["complaint"]
        if officer.department_id != complaint.department_id:
            raise serializers.ValidationError(
                "Officer must belong to the complaint's assigned department."
            )
        return officer


class ComplaintStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["status", "resolution_remarks", "resolved_image"]

    def validate_status(self, value):
        user = self.context["request"].user
        ok, err_msg = validate_status_transition(self.instance.status, value, user.role)
        if not ok:
            raise serializers.ValidationError(err_msg)
        return value


class ComplaintFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["feedback_rating", "feedback_comment"]

    def validate_feedback_rating(self, value):
        if value is None or not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value


class NotificationSerializer(serializers.ModelSerializer):
    complaint_code = serializers.CharField(source="complaint.complaint_id", read_only=True, default=None)

    class Meta:
        model = Notification
        fields = ["id", "complaint", "complaint_code", "message", "is_read", "created_at"]
        read_only_fields = ["id", "complaint", "complaint_code", "message", "created_at"]
