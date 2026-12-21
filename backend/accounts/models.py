"""Custom User model (9 RBAC roles) and AuditLog model."""

from datetime import date

from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    APPLICANT = "APPLICANT", "Applicant"
    REGISTRAR = "REGISTRAR", "Registrar (Driving School Front-Desk)"
    SCHOOL_MANAGER = "SCHOOL_MANAGER", "Driving School Manager"
    INSTRUCTOR = "INSTRUCTOR", "Driving Instructor"
    EXAMINER = "EXAMINER", "Examiner"
    LICENSE_OFFICER = "LICENSE_OFFICER", "License Officer"
    ACCOUNTANT = "ACCOUNTANT", "Accountant"
    TRAFFIC_POLICE = "TRAFFIC_POLICE", "Traffic Police Officer"
    ADMIN = "ADMIN", "System Administrator"


class EducationLevel(models.TextChoices):
    GRADE_4 = "GRADE_4", "Grade 4"
    GRADE_8 = "GRADE_8", "Grade 8"
    GRADE_10 = "GRADE_10", "Grade 10"
    GRADE_12 = "GRADE_12", "Grade 12"
    DIPLOMA = "DIPLOMA", "Diploma / TVET"
    DEGREE = "DEGREE", "Bachelor's Degree"
    MASTERS = "MASTERS", "Master's Degree or Higher"


EDUCATION_RANK = {
    EducationLevel.GRADE_4: 1,
    EducationLevel.GRADE_8: 2,
    EducationLevel.GRADE_10: 3,
    EducationLevel.GRADE_12: 4,
    EducationLevel.DIPLOMA: 5,
    EducationLevel.DEGREE: 6,
    EducationLevel.MASTERS: 7,
}


class Gender(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"


class User(AbstractUser):
    """Unified user model supporting all 9 roles of the Transport Office system."""

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=24,
        choices=UserRole.choices,
        default=UserRole.APPLICANT,
        db_index=True,
    )
    phone = models.CharField(max_length=25, blank=True, default="")
    national_id = models.CharField(
        max_length=50, blank=True, null=True, unique=True,
        help_text="Fayda / National ID or Kebele ID number",
    )
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="Debre Tabor, Amhara")
    kebele = models.CharField(max_length=50, blank=True, default="")
    education_level = models.CharField(
        max_length=20,
        choices=EducationLevel.choices,
        blank=True,
        default="",
    )
    photo = models.ImageField(upload_to="profiles/", null=True, blank=True)
    driving_school = models.ForeignKey(
        "licenses.DrivingSchool",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_and_trainees",
        help_text="Assigned driving school for Registrar, School Manager, Instructor, or Trainee",
    )
    license_badge_number = models.CharField(
        max_length=50, blank=True, default="",
        help_text="Staff/Officer/Instructor certification badge ID",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
            models.Index(fields=["phone"]),
        ]

    @property
    def full_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username

    @property
    def age(self) -> int | None:
        if not self.date_of_birth:
            return None
        today = date.today()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )

    def __str__(self) -> str:
        return f"{self.full_name} ({self.get_role_display()})"


class AuditLog(models.Model):
    """Immutable audit trail for security, workflow transitions, and admin actions."""

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor_role = models.CharField(max_length=32, blank=True, default="")
    action = models.CharField(max_length=80, db_index=True)
    resource_type = models.CharField(max_length=80, blank=True, default="")
    resource_id = models.CharField(max_length=80, blank=True, default="")
    description = models.TextField(blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        actor_label = self.actor.username if self.actor else "system"
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {actor_label}: {self.action}"


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit(
    request=None,
    action: str = "",
    resource_type: str = "",
    resource_id: str | int = "",
    description: str = "",
    metadata: dict | None = None,
    actor: User | None = None,
) -> AuditLog:
    user = actor
    if user is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        user = request.user
    return AuditLog.objects.create(
        actor=user,
        actor_role=user.role if user else "SYSTEM",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id != "" else "",
        description=description,
        ip_address=get_client_ip(request),
        metadata=metadata or {},
    )
