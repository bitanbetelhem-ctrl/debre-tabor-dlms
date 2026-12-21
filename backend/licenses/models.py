"""Normalized database schema for Debre Tabor City Transport Office DLMS."""

import uuid
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import EducationLevel


class SystemSetting(models.Model):
    """Singleton system parameters configurable by System Administrator."""

    office_name = models.CharField(max_length=150, default="Debre Tabor City Transport Office")
    office_address = models.CharField(
        max_length=255, default="Debre Tabor, South Gondar Zone, Amhara, Ethiopia"
    )
    contact_phone = models.CharField(max_length=40, default="+251-58-441-0100")
    contact_email = models.EmailField(default="info@debretabor-transport.gov.et")
    late_penalty_grace_days = models.PositiveIntegerField(
        default=30, help_text="Grace period in days after expiry before late penalty applies"
    )
    late_penalty_flat_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("150.00"),
        help_text="Base late renewal penalty fee in ETB",
    )
    late_penalty_per_day = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("10.00"),
        help_text="Additional daily late renewal penalty fee in ETB after grace period",
    )
    passing_theory_score = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("74.00")
    )
    passing_practical_score = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("75.00")
    )
    chapa_sandbox_mode = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System Setting"
        verbose_name_plural = "System Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return f"Settings: {self.office_name}"


class LicenseCategory(models.Model):
    """Configurable license classes, eligibility rules, fees, and validity periods."""

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    min_age = models.PositiveSmallIntegerField(default=18)
    min_education = models.CharField(
        max_length=20, choices=EducationLevel.choices, default=EducationLevel.GRADE_8
    )
    min_training_hours_theory = models.PositiveSmallIntegerField(default=24)
    min_training_hours_practical = models.PositiveSmallIntegerField(default=36)
    base_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1200.00"))
    renewal_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("600.00"))
    validity_years = models.PositiveSmallIntegerField(default=4)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "License Categories"

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class DrivingSchool(models.Model):
    """Accredited driving schools operating under Debre Tabor City Transport Office."""

    name = models.CharField(max_length=160, unique=True)
    accreditation_code = models.CharField(max_length=40, unique=True)
    address = models.CharField(max_length=255, default="Debre Tabor")
    phone = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_schools",
    )
    max_trainee_capacity = models.PositiveIntegerField(default=100)
    is_accredited = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.accreditation_code})"


class ApplicationType(models.TextChoices):
    NEW = "NEW", "New Driving License"
    RENEWAL = "RENEWAL", "License Renewal"


class ApplicationStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    DOC_VERIFIED = "DOC_VERIFIED", "Documents Verified (Registrar)"
    IN_TRAINING = "IN_TRAINING", "In Driving School Training"
    TRAINING_COMPLETED = "TRAINING_COMPLETED", "Training Completed"
    UNDER_REVIEW = "UNDER_REVIEW", "Under License Officer Review"
    PAYMENT_PENDING = "PAYMENT_PENDING", "Approved — Payment Pending"
    PAYMENT_VERIFIED = "PAYMENT_VERIFIED", "Payment Verified"
    EXAM_SCHEDULED = "EXAM_SCHEDULED", "Exam Scheduled"
    EXAM_PASSED = "EXAM_PASSED", "Exam Passed"
    EXAM_FAILED = "EXAM_FAILED", "Exam Failed"
    ALCOHOL_BLOCKED = "ALCOHOL_BLOCKED", "Blocked — Positive Alcohol Test"
    LICENSE_ISSUED = "LICENSE_ISSUED", "License Issued"
    REJECTED = "REJECTED", "Rejected"


def _generate_app_number() -> str:
    year = timezone.now().year
    prefix = f"DT-APP-{year}-"
    last = Application.objects.filter(application_number__startswith=prefix).order_by("-id").first()
    seq = 1
    if last and last.application_number:
        try:
            seq = int(last.application_number.split("-")[-1]) + 1
        except ValueError:
            seq = Application.objects.count() + 1
    return f"{prefix}{seq:05d}"


class Application(models.Model):
    """Core driving license application supporting NEW and RENEWAL workflows."""

    application_number = models.CharField(max_length=40, unique=True, blank=True, db_index=True)
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications"
    )
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registered_applications",
    )
    application_type = models.CharField(
        max_length=12, choices=ApplicationType.choices, default=ApplicationType.NEW
    )
    category = models.ForeignKey(
        LicenseCategory, on_delete=models.PROTECT, related_name="applications"
    )
    driving_school = models.ForeignKey(
        DrivingSchool,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applications",
    )
    existing_license = models.ForeignKey(
        "DrivingLicense",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="renewal_applications",
    )
    status = models.CharField(
        max_length=24,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.SUBMITTED,
        db_index=True,
    )
    is_walk_in = models.BooleanField(default=False)
    applicant_slip_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    applicant_slip_qr = models.ImageField(upload_to="qr/slips/", null=True, blank=True)

    # Registrar verification
    registrar_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registrar_verifications",
    )
    registrar_verified_at = models.DateTimeField(null=True, blank=True)
    registrar_notes = models.TextField(blank=True, default="")

    # License Officer review
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_applications",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    officer_notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    submitted_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "application_type"]),
            models.Index(fields=["applicant", "status"]),
        ]

    def save(self, *args, **kwargs):
        if not self.application_number:
            self.application_number = _generate_app_number()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.application_number} ({self.applicant.full_name} — {self.get_status_display()})"


class DocumentType(models.TextChoices):
    ID_CARD = "ID_CARD", "National / Kebele ID Card"
    EDUCATION_CERT = "EDUCATION_CERT", "Educational Certificate"
    MEDICAL_CLEARANCE = "MEDICAL_CLEARANCE", "Medical Clearance Certificate"
    PHOTO = "PHOTO", "Passport-Size Applicant Photo"
    OLD_LICENSE = "OLD_LICENSE", "Existing Driving License Copy"
    OTHER = "OTHER", "Supporting Document"


class ApplicationDocument(models.Model):
    """Uploaded application documents paired with OpenCV + Tesseract OCR extraction data."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="documents"
    )
    document_type = models.CharField(max_length=24, choices=DocumentType.choices)
    file = models.FileField(upload_to="documents/%Y/%m/")
    original_filename = models.CharField(max_length=255, blank=True, default="")
    ocr_extracted_text = models.TextField(blank=True, default="")
    ocr_structured_data = models.JSONField(default=dict, blank=True)
    ocr_confidence = models.FloatField(null=True, blank=True)
    ocr_engine = models.CharField(max_length=40, blank=True, default="")
    ocr_processed_at = models.DateTimeField(null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.application.application_number} — {self.get_document_type_display()}"


class TrainingStatus(models.TextChoices):
    PENDING_INSTRUCTOR = "PENDING_INSTRUCTOR", "Awaiting Instructor Assignment"
    ASSIGNED = "ASSIGNED", "Instructor Assigned"
    IN_PROGRESS = "IN_PROGRESS", "Training In Progress"
    FORWARDED_TO_OFFICE = "FORWARDED_TO_OFFICE", "Forwarded to Transport Office"
    APPROVED_COMPLETED = "APPROVED_COMPLETED", "Completion Approved by Manager"


class TrainingAssignment(models.Model):
    """Links a verified trainee application to a Driving School and Instructor."""

    application = models.OneToOneField(
        Application, on_delete=models.CASCADE, related_name="training_assignment"
    )
    driving_school = models.ForeignKey(
        DrivingSchool, on_delete=models.PROTECT, related_name="training_assignments"
    )
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_trainees",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trainee_assignments_made",
    )
    status = models.CharField(
        max_length=24, choices=TrainingStatus.choices, default=TrainingStatus.PENDING_INSTRUCTOR
    )
    theory_hours_completed = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    practical_hours_completed = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    instructor_notes = models.TextField(blank=True, default="")
    instructor_forwarded_at = models.DateTimeField(null=True, blank=True)
    manager_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_completions",
    )
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    manager_approval_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Training: {self.application.application_number} ({self.get_status_display()})"


class SessionType(models.TextChoices):
    THEORY = "THEORY", "Theoretical Lesson"
    PRACTICAL = "PRACTICAL", "Practical Road Lesson"


class ScheduleStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class TrainingSchedule(models.Model):
    """Theoretical & practical lessons scheduled by a Driving Instructor."""

    assignment = models.ForeignKey(
        TrainingAssignment, on_delete=models.CASCADE, related_name="schedules"
    )
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="training_schedules"
    )
    session_type = models.CharField(max_length=12, choices=SessionType.choices)
    title = models.CharField(max_length=160)
    scheduled_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=180, default="Driving School Track")
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16, choices=ScheduleStatus.choices, default=ScheduleStatus.SCHEDULED
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_date", "start_time"]

    def __str__(self) -> str:
        return f"{self.title} — {self.scheduled_date} ({self.session_type})"


class AttendanceStatus(models.TextChoices):
    PRESENT = "PRESENT", "Present"
    ABSENT = "ABSENT", "Absent"
    EXCUSED = "EXCUSED", "Excused"


class AttendanceRecord(models.Model):
    """Daily training attendance and practical skill evaluation."""

    assignment = models.ForeignKey(
        TrainingAssignment, on_delete=models.CASCADE, related_name="attendance_records"
    )
    schedule = models.ForeignKey(
        TrainingSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records",
    )
    session_type = models.CharField(max_length=12, choices=SessionType.choices)
    session_date = models.DateField(default=date.today)
    status = models.CharField(
        max_length=12, choices=AttendanceStatus.choices, default=AttendanceStatus.PRESENT
    )
    hours_logged = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("2.00"))
    practical_skill_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    remarks = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-session_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.assignment.application.application_number} — {self.session_date} ({self.status})"


class AlcoholTestResult(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PASS = "PASS", "Pass (Negative)"
    FAIL = "FAIL", "Fail (Positive — Blocked)"


class ExamOverallResult(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PASSED = "PASSED", "Passed"
    FAILED = "FAILED", "Failed"
    BLOCKED_ALCOHOL = "BLOCKED_ALCOHOL", "Blocked — Positive Alcohol Test"


class Examination(models.Model):
    """Official theory & practical exam with strict mandatory Pre-Exam Alcohol Test gate."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="examinations"
    )
    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_exams",
    )
    examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_exams",
    )
    theory_exam_date = models.DateTimeField(null=True, blank=True)
    theory_venue = models.CharField(
        max_length=180, default="Debre Tabor Transport Office Exam Hall"
    )
    practical_exam_date = models.DateTimeField(null=True, blank=True)
    practical_venue = models.CharField(
        max_length=180, default="Debre Tabor Practical Testing Ground"
    )

    # Mandatory Pre-Exam Physical Alcohol Test
    alcohol_test_result = models.CharField(
        max_length=12,
        choices=AlcoholTestResult.choices,
        default=AlcoholTestResult.PENDING,
    )
    alcohol_bac_level = models.DecimalField(
        max_digits=5, decimal_places=3, null=True, blank=True,
        help_text="Blood Alcohol Content reading (e.g., 0.000)",
    )
    alcohol_tested_at = models.DateTimeField(null=True, blank=True)
    alcohol_tested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alcohol_tests_conducted",
    )
    alcohol_notes = models.TextField(blank=True, default="")
    is_blocked_by_alcohol = models.BooleanField(default=False)

    # Exam scores
    theory_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    practical_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    overall_result = models.CharField(
        max_length=20,
        choices=ExamOverallResult.choices,
        default=ExamOverallResult.PENDING,
    )
    examiner_remarks = models.TextField(blank=True, default="")
    scored_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        # STRICT BUSINESS RULE: Block practical road test scoring if alcohol test is FAIL/POSITIVE or PENDING
        if self.practical_score is not None:
            if self.alcohol_test_result == AlcoholTestResult.FAIL:
                raise ValidationError(
                    "STRICT RULE VIOLATION: Candidate FAILED the Pre-Exam Alcohol Test "
                    "and is strictly blocked from taking or being scored on the practical road test."
                )
            if self.alcohol_test_result != AlcoholTestResult.PASS:
                raise ValidationError(
                    "A passing (Negative) Pre-Exam Alcohol Test must be recorded before "
                    "entering a practical road test score."
                )

    def save(self, *args, **kwargs):
        if self.alcohol_test_result == AlcoholTestResult.FAIL:
            self.is_blocked_by_alcohol = True
            self.overall_result = ExamOverallResult.BLOCKED_ALCOHOL
            if self.practical_score is not None:
                raise ValidationError(
                    "Cannot store practical exam score when alcohol test is FAILED/POSITIVE."
                )
        elif self.alcohol_test_result == AlcoholTestResult.PASS:
            self.is_blocked_by_alcohol = False
            if self.theory_score is not None and self.practical_score is not None:
                cfg = SystemSetting.get_solo()
                if (
                    self.theory_score >= cfg.passing_theory_score
                    and self.practical_score >= cfg.passing_practical_score
                ):
                    self.overall_result = ExamOverallResult.PASSED
                else:
                    self.overall_result = ExamOverallResult.FAILED
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Exam: {self.application.application_number} ({self.get_overall_result_display()})"


class ExamVideoCaptureSession(models.Model):
    """
    Single-use server-issued capture session token for anti-fraud live-only
    practical exam video recording. Prevents pre-recorded or replayed uploads.
    """

    examination = models.ForeignKey(
        Examination, on_delete=models.CASCADE, related_name="capture_sessions"
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="video_capture_sessions",
    )
    server_started_at = models.DateTimeField(auto_now_add=True)
    initial_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    initial_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_used = models.BooleanField(default=False, db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-server_started_at"]

    def __str__(self) -> str:
        state = "USED" if self.is_used else "ACTIVE"
        return f"CaptureSession {self.token} ({state}) for {self.examination.application.application_number}"


class ExamVideoEvidence(models.Model):
    """Live MediaRecorder practical exam video tagged with GPS coordinates & server timestamp."""

    examination = models.ForeignKey(
        Examination, on_delete=models.CASCADE, related_name="video_evidence"
    )
    capture_session = models.OneToOneField(
        ExamVideoCaptureSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="video_evidence",
    )
    video_file = models.FileField(upload_to="exam_videos/%Y/%m/")
    duration_seconds = models.PositiveIntegerField(default=0)
    elapsed_seconds = models.FloatField(null=True, blank=True)
    server_started_at = models.DateTimeField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_accuracy_meters = models.FloatField(null=True, blank=True)
    captured_at = models.DateTimeField(null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)  # immutable server timestamp
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    sha256_hash = models.CharField(max_length=64, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"Video Evidence #{self.pk} for {self.examination.application.application_number}"


class PaymentMethod(models.TextChoices):
    CHAPA = "CHAPA", "Chapa Online Payment (Sandbox)"
    BANK_RECEIPT = "BANK_RECEIPT", "Bank Deposit Receipt"


class PaymentPurpose(models.TextChoices):
    NEW_LICENSE = "NEW_LICENSE", "New License Fee"
    RENEWAL = "RENEWAL", "License Renewal Fee"
    REEXAM = "REEXAM", "Re-Examination Fee"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    AWAITING_VERIFICATION = "AWAITING_VERIFICATION", "Awaiting Accountant Verification"
    VERIFIED = "VERIFIED", "Verified / Paid"
    REJECTED = "REJECTED", "Rejected"
    FAILED = "FAILED", "Failed"


class Payment(models.Model):
    """Tracks Chapa sandbox online payments and bank deposit receipts with late fee calculation."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="payments"
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments"
    )
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    purpose = models.CharField(
        max_length=20, choices=PaymentPurpose.choices, default=PaymentPurpose.NEW_LICENSE
    )
    base_fee = models.DecimalField(max_digits=10, decimal_places=2)
    late_penalty_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    days_overdue = models.PositiveIntegerField(default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="ETB")
    tx_ref = models.CharField(max_length=100, unique=True, blank=True, db_index=True)

    # Chapa fields
    chapa_checkout_url = models.URLField(max_length=500, blank=True, default="")
    chapa_transaction_id = models.CharField(max_length=120, blank=True, default="")

    # Bank deposit receipt fields
    bank_name = models.CharField(max_length=120, blank=True, default="")
    bank_reference_number = models.CharField(max_length=120, blank=True, default="")
    deposit_date = models.DateField(null=True, blank=True)
    receipt_file = models.FileField(upload_to="receipts/%Y/%m/", null=True, blank=True)

    status = models.CharField(
        max_length=24, choices=PaymentStatus.choices, default=PaymentStatus.PENDING, db_index=True
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_payments",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    raw_gateway_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.tx_ref:
            self.tx_ref = f"DT-TX-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.total_amount = (self.base_fee or Decimal("0.00")) + (
            self.late_penalty_fee or Decimal("0.00")
        )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.tx_ref} — {self.total_amount} {self.currency} ({self.status})"


class LicenseStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    EXPIRED = "EXPIRED", "Expired"
    SUSPENDED = "SUSPENDED", "Suspended"
    REVOKED = "REVOKED", "Revoked"


def _generate_license_number() -> str:
    year = timezone.now().year
    prefix = f"DT-DL-{year}-"
    last = DrivingLicense.objects.filter(license_number__startswith=prefix).order_by("-id").first()
    seq = 1
    if last and last.license_number:
        try:
            seq = int(last.license_number.split("-")[-1]) + 1
        except ValueError:
            seq = DrivingLicense.objects.count() + 1
    return f"{prefix}{seq:05d}"


class DrivingLicense(models.Model):
    """Issued verifiable digital driving license with unique number and QR code."""

    license_number = models.CharField(max_length=40, unique=True, blank=True, db_index=True)
    holder = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="driving_licenses"
    )
    application = models.OneToOneField(
        Application,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_license",
    )
    category = models.ForeignKey(
        LicenseCategory, on_delete=models.PROTECT, related_name="licenses"
    )
    issue_date = models.DateField(default=date.today)
    expiry_date = models.DateField()
    status = models.CharField(
        max_length=16, choices=LicenseStatus.choices, default=LicenseStatus.ACTIVE, db_index=True
    )
    status_reason = models.TextField(blank=True, default="")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_licenses",
    )
    verification_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    qr_code_image = models.ImageField(upload_to="qr/licenses/", null=True, blank=True)
    renewal_count = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issue_date", "-created_at"]

    @property
    def effective_status(self) -> str:
        if self.status == LicenseStatus.ACTIVE and self.expiry_date and self.expiry_date < date.today():
            return LicenseStatus.EXPIRED
        return self.status

    def save(self, *args, **kwargs):
        if not self.license_number:
            self.license_number = _generate_license_number()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.license_number} — {self.holder.full_name} ({self.effective_status})"


class InspectionMethod(models.TextChoices):
    QR_SCAN = "QR_SCAN", "QR Code Camera Scan"
    MANUAL_SEARCH = "MANUAL_SEARCH", "Manual License Number Search"


class InspectionResult(models.TextChoices):
    ACTIVE = "ACTIVE", "Active / Valid"
    EXPIRED = "EXPIRED", "Expired"
    SUSPENDED = "SUSPENDED", "Suspended"
    REVOKED = "REVOKED", "Revoked"
    NOT_FOUND = "NOT_FOUND", "License Not Found"


class InspectionLog(models.Model):
    """Roadside inspection logs captured by Traffic Police (Web & Flutter Mobile)."""

    license = models.ForeignKey(
        DrivingLicense,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
    )
    searched_query = models.CharField(max_length=120)
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inspections_conducted"
    )
    inspection_method = models.CharField(
        max_length=20, choices=InspectionMethod.choices, default=InspectionMethod.MANUAL_SEARCH
    )
    result_status = models.CharField(max_length=16, choices=InspectionResult.choices)
    location_name = models.CharField(max_length=180, blank=True, default="Debre Tabor")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    inspected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-inspected_at"]

    def __str__(self) -> str:
        return f"Inspection {self.searched_query} -> {self.result_status}"


class NotificationChannel(models.TextChoices):
    EMAIL = "EMAIL", "Email"
    SMS = "SMS", "Simulated SMS"
    BOTH = "BOTH", "Email & SMS"


class NotificationLog(models.Model):
    """Email dispatch + simulated SMS notification history stored in DB."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    channel = models.CharField(
        max_length=10, choices=NotificationChannel.choices, default=NotificationChannel.BOTH
    )
    event_type = models.CharField(max_length=60, db_index=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    email_sent = models.BooleanField(default=False)
    sms_simulated = models.BooleanField(default=True)
    sms_phone = models.CharField(max_length=30, blank=True, default="")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.event_type}] -> {self.recipient.username}: {self.subject}"
