"""DRF serializers for all driving license, training, exam, payment, and verification models."""

from rest_framework import serializers

from accounts.serializers import UserSummarySerializer

from .models import (
    Application,
    ApplicationDocument,
    AttendanceRecord,
    DrivingLicense,
    DrivingSchool,
    Examination,
    ExamVideoEvidence,
    InspectionLog,
    LicenseCategory,
    NotificationLog,
    Payment,
    SystemSetting,
    TrainingAssignment,
    TrainingSchedule,
)


class SystemSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSetting
        fields = "__all__"
        read_only_fields = ["id", "updated_at", "updated_by"]


class LicenseCategorySerializer(serializers.ModelSerializer):
    min_education_display = serializers.CharField(source="get_min_education_display", read_only=True)

    class Meta:
        model = LicenseCategory
        fields = "__all__"


class DrivingSchoolSerializer(serializers.ModelSerializer):
    manager_detail = UserSummarySerializer(source="manager", read_only=True)

    class Meta:
        model = DrivingSchool
        fields = [
            "id",
            "name",
            "accreditation_code",
            "address",
            "phone",
            "email",
            "manager",
            "manager_detail",
            "max_trainee_capacity",
            "is_accredited",
            "created_at",
            "updated_at",
        ]


class ApplicationDocumentSerializer(serializers.ModelSerializer):
    document_type_display = serializers.CharField(
        source="get_document_type_display", read_only=True
    )

    class Meta:
        model = ApplicationDocument
        fields = [
            "id",
            "application",
            "document_type",
            "document_type_display",
            "file",
            "original_filename",
            "ocr_extracted_text",
            "ocr_structured_data",
            "ocr_confidence",
            "ocr_engine",
            "ocr_processed_at",
            "is_verified",
            "uploaded_by",
            "uploaded_at",
        ]
        read_only_fields = [
            "id",
            "original_filename",
            "ocr_extracted_text",
            "ocr_structured_data",
            "ocr_confidence",
            "ocr_engine",
            "ocr_processed_at",
            "uploaded_by",
            "uploaded_at",
        ]


class TrainingScheduleSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source="instructor.full_name", read_only=True, default=None)

    class Meta:
        model = TrainingSchedule
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class AttendanceRecordSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(
        source="recorded_by.full_name", read_only=True, default=None
    )

    class Meta:
        model = AttendanceRecord
        fields = "__all__"
        read_only_fields = ["id", "recorded_by", "created_at"]


class TrainingAssignmentSerializer(serializers.ModelSerializer):
    driving_school_name = serializers.CharField(source="driving_school.name", read_only=True)
    instructor_detail = UserSummarySerializer(source="instructor", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    schedules = TrainingScheduleSerializer(many=True, read_only=True)
    attendance_records = AttendanceRecordSerializer(many=True, read_only=True)

    class Meta:
        model = TrainingAssignment
        fields = [
            "id",
            "application",
            "driving_school",
            "driving_school_name",
            "instructor",
            "instructor_detail",
            "assigned_by",
            "status",
            "status_display",
            "theory_hours_completed",
            "practical_hours_completed",
            "instructor_notes",
            "instructor_forwarded_at",
            "manager_approved_by",
            "manager_approved_at",
            "manager_approval_notes",
            "schedules",
            "attendance_records",
            "created_at",
            "updated_at",
        ]


class ExamVideoEvidenceSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(
        source="recorded_by.full_name", read_only=True, default=None
    )
    capture_session_token = serializers.UUIDField(
        source="capture_session.token", read_only=True, default=None
    )

    class Meta:
        model = ExamVideoEvidence
        fields = "__all__"
        read_only_fields = [
            "id",
            "capture_session",
            "capture_session_token",
            "server_started_at",
            "elapsed_seconds",
            "uploaded_at",
            "recorded_by",
            "sha256_hash",
        ]


class ExaminationSerializer(serializers.ModelSerializer):
    examiner_detail = UserSummarySerializer(source="examiner", read_only=True)
    alcohol_test_result_display = serializers.CharField(
        source="get_alcohol_test_result_display", read_only=True
    )
    overall_result_display = serializers.CharField(
        source="get_overall_result_display", read_only=True
    )
    video_evidence = ExamVideoEvidenceSerializer(many=True, read_only=True)

    class Meta:
        model = Examination
        fields = [
            "id",
            "application",
            "scheduled_by",
            "examiner",
            "examiner_detail",
            "theory_exam_date",
            "theory_venue",
            "practical_exam_date",
            "practical_venue",
            "alcohol_test_result",
            "alcohol_test_result_display",
            "alcohol_bac_level",
            "alcohol_tested_at",
            "alcohol_tested_by",
            "alcohol_notes",
            "is_blocked_by_alcohol",
            "theory_score",
            "practical_score",
            "overall_result",
            "overall_result_display",
            "examiner_remarks",
            "scored_at",
            "video_evidence",
            "created_at",
            "updated_at",
        ]


class PaymentSerializer(serializers.ModelSerializer):
    applicant_detail = UserSummarySerializer(source="applicant", read_only=True)
    application_number = serializers.CharField(
        source="application.application_number", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    payment_method_display = serializers.CharField(
        source="get_payment_method_display", read_only=True
    )

    class Meta:
        model = Payment
        fields = "__all__"
        read_only_fields = [
            "id",
            "tx_ref",
            "total_amount",
            "verified_by",
            "verified_at",
            "created_at",
            "updated_at",
        ]


class DrivingLicenseSerializer(serializers.ModelSerializer):
    holder_detail = UserSummarySerializer(source="holder", read_only=True)
    category_detail = LicenseCategorySerializer(source="category", read_only=True)
    effective_status = serializers.ReadOnlyField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = DrivingLicense
        fields = [
            "id",
            "license_number",
            "holder",
            "holder_detail",
            "application",
            "category",
            "category_detail",
            "issue_date",
            "expiry_date",
            "status",
            "effective_status",
            "status_display",
            "status_reason",
            "issued_by",
            "verification_token",
            "qr_code_image",
            "renewal_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "license_number",
            "verification_token",
            "qr_code_image",
            "created_at",
            "updated_at",
        ]


class ApplicationSerializer(serializers.ModelSerializer):
    applicant_detail = UserSummarySerializer(source="applicant", read_only=True)
    category_detail = LicenseCategorySerializer(source="category", read_only=True)
    driving_school_detail = DrivingSchoolSerializer(source="driving_school", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    application_type_display = serializers.CharField(
        source="get_application_type_display", read_only=True
    )
    documents = ApplicationDocumentSerializer(many=True, read_only=True)
    training_assignment = TrainingAssignmentSerializer(read_only=True)
    examinations = ExaminationSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    issued_license = DrivingLicenseSerializer(read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "application_number",
            "applicant",
            "applicant_detail",
            "registered_by",
            "application_type",
            "application_type_display",
            "category",
            "category_detail",
            "driving_school",
            "driving_school_detail",
            "existing_license",
            "status",
            "status_display",
            "is_walk_in",
            "applicant_slip_token",
            "applicant_slip_qr",
            "registrar_verified_by",
            "registrar_verified_at",
            "registrar_notes",
            "reviewed_by",
            "reviewed_at",
            "officer_notes",
            "rejection_reason",
            "documents",
            "training_assignment",
            "examinations",
            "payments",
            "issued_license",
            "submitted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "application_number",
            "applicant_slip_token",
            "applicant_slip_qr",
            "submitted_at",
            "created_at",
            "updated_at",
        ]


class InspectionLogSerializer(serializers.ModelSerializer):
    officer_detail = UserSummarySerializer(source="officer", read_only=True)
    license_detail = DrivingLicenseSerializer(source="license", read_only=True)

    class Meta:
        model = InspectionLog
        fields = "__all__"
        read_only_fields = ["id", "officer", "inspected_at"]


class NotificationLogSerializer(serializers.ModelSerializer):
    recipient_username = serializers.CharField(source="recipient.username", read_only=True)

    class Meta:
        model = NotificationLog
        fields = "__all__"
        read_only_fields = ["id", "created_at"]
