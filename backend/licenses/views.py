"""
Phase 2 API views:
- Health, License Categories, Driving Schools, System Settings (Phase 1)
- Applicant portal: New/Renewal Applications, Document Uploads + OpenCV/Tesseract OCR,
  Applicant QR Slip, My Licenses, My Notifications
- Registrar portal: Walk-in Applicant Registration, Document Upload on behalf,
  Initial Completeness Verification, Forward Verified Trainee to Driving School
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import parsers, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import EDUCATION_RANK, UserRole, log_audit
from accounts.permissions import IsRegistrar, IsSystemAdmin

from .models import (
    Application,
    ApplicationDocument,
    ApplicationStatus,
    ApplicationType,
    DocumentType,
    DrivingLicense,
    DrivingSchool,
    LicenseCategory,
    NotificationLog,
    SystemSetting,
    TrainingAssignment,
    TrainingStatus,
)
from .serializers import (
    ApplicationDocumentSerializer,
    ApplicationSerializer,
    DrivingLicenseSerializer,
    DrivingSchoolSerializer,
    LicenseCategorySerializer,
    NotificationLogSerializer,
    SystemSettingSerializer,
)
from .services import (
    compute_late_renewal_penalty,
    ensure_application_slip_qr,
    run_document_ocr,
    send_notification,
)

User = get_user_model()


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:
            db_ok = False
        return Response(
            {
                "status": "ok" if db_ok else "degraded",
                "service": "Debre Tabor City Transport Office DLMS API",
                "phase": 2,
                "database_backend": getattr(settings, "ACTIVE_DB_BACKEND", "unknown"),
                "database_connected": db_ok,
                "chapa_sandbox_mode": SystemSetting.get_solo().chapa_sandbox_mode,
            }
        )


class LicenseCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = LicenseCategorySerializer
    queryset = LicenseCategory.objects.all()

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [IsSystemAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        if not (self.request.user.is_authenticated and self.request.user.role == UserRole.ADMIN):
            qs = qs.filter(is_active=True)
        return qs


class DrivingSchoolViewSet(viewsets.ModelViewSet):
    serializer_class = DrivingSchoolSerializer
    queryset = DrivingSchool.objects.select_related("manager").all()

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [IsSystemAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        if not (self.request.user.is_authenticated and self.request.user.role == UserRole.ADMIN):
            qs = qs.filter(is_accredited=True)
        return qs


class SystemSettingView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [IsSystemAdmin()]

    def get(self, request):
        return Response(SystemSettingSerializer(SystemSetting.get_solo()).data)

    def patch(self, request):
        setting = SystemSetting.get_solo()
        serializer = SystemSettingSerializer(setting, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        return Response(serializer.data)


def _check_eligibility(user, category: LicenseCategory, app_type: str) -> list[str]:
    """Validate minimum age & education requirements for NEW applications."""
    if app_type != ApplicationType.NEW:
        return []
    errors = []
    if user.age is not None and user.age < category.min_age:
        errors.append(
            f"Minimum age for {category.code} is {category.min_age} (applicant is {user.age})."
        )
    if user.education_level:
        user_rank = EDUCATION_RANK.get(user.education_level, 0)
        req_rank = EDUCATION_RANK.get(category.min_education, 0)
        if user_rank < req_rank:
            errors.append(
                f"Minimum education for {category.code} is {category.get_min_education_display()}."
            )
    return errors


class ApplicationViewSet(viewsets.ModelViewSet):
    """
    Role-scoped application listing + Applicant NEW/RENEWAL submission,
    Document upload with automatic OpenCV+Tesseract OCR, and Registrar
    document verification & forwarding to Driving School.
    """

    serializer_class = ApplicationSerializer
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]

    def get_queryset(self):
        user = self.request.user
        qs = Application.objects.select_related(
            "applicant",
            "category",
            "driving_school",
            "existing_license",
            "training_assignment",
            "training_assignment__instructor",
            "issued_license",
        ).prefetch_related(
            "documents",
            "examinations",
            "examinations__video_evidence",
            "payments",
            "training_assignment__schedules",
            "training_assignment__attendance_records",
        )
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(applicant=user)
        elif user.role in (UserRole.REGISTRAR, UserRole.SCHOOL_MANAGER):
            if user.driving_school_id:
                qs = qs.filter(
                    Q(driving_school_id=user.driving_school_id) | Q(registered_by=user)
                )
        elif user.role == UserRole.INSTRUCTOR:
            qs = qs.filter(training_assignment__instructor=user)
        elif user.role == UserRole.TRAFFIC_POLICE:
            return Application.objects.none()

        status_param = self.request.query_params.get("status")
        app_type = self.request.query_params.get("application_type")
        search = self.request.query_params.get("search")
        if status_param:
            qs = qs.filter(status=status_param)
        if app_type:
            qs = qs.filter(application_type=app_type)
        if search:
            qs = qs.filter(
                Q(application_number__icontains=search)
                | Q(applicant__first_name__icontains=search)
                | Q(applicant__last_name__icontains=search)
                | Q(applicant__username__icontains=search)
                | Q(applicant__national_id__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        user = request.user
        if user.role not in (UserRole.APPLICANT, UserRole.REGISTRAR, UserRole.ADMIN):
            return Response(
                {"detail": "Only Applicants or Registrars can create applications."},
                status=status.HTTP_403_FORBIDDEN,
            )

        data = request.data
        app_type = data.get("application_type", ApplicationType.NEW)
        category_id = data.get("category")
        if not category_id:
            return Response({"category": "License category is required."}, status=400)
        category = LicenseCategory.objects.filter(pk=category_id, is_active=True).first()
        if not category:
            return Response({"category": "Invalid or inactive license category."}, status=400)

        target_applicant = user
        is_walk_in = False
        if user.role in (UserRole.REGISTRAR, UserRole.ADMIN) and data.get("applicant"):
            found = User.objects.filter(pk=data.get("applicant")).first()
            if not found:
                return Response({"applicant": "Applicant account not found."}, status=404)
            target_applicant = found
            is_walk_in = True

        # Eligibility check for NEW applications
        elig_errors = _check_eligibility(target_applicant, category, app_type)
        if elig_errors:
            return Response({"eligibility": elig_errors}, status=status.HTTP_400_BAD_REQUEST)

        # Driving school handling
        driving_school = None
        school_id = data.get("driving_school")
        if app_type == ApplicationType.NEW:
            if school_id:
                driving_school = DrivingSchool.objects.filter(pk=school_id, is_accredited=True).first()
            elif user.driving_school:
                driving_school = user.driving_school
            if not driving_school:
                return Response(
                    {"driving_school": "Please select an accredited driving school."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Existing license handling for RENEWAL
        existing_license = None
        penalty_info = None
        if app_type == ApplicationType.RENEWAL:
            lic_id = data.get("existing_license")
            lic_number = data.get("existing_license_number", "").strip()
            if lic_id:
                existing_license = DrivingLicense.objects.filter(pk=lic_id).first()
            elif lic_number:
                existing_license = DrivingLicense.objects.filter(
                    license_number__iexact=lic_number
                ).first()
            if not existing_license:
                return Response(
                    {"existing_license": "Existing driving license not found for renewal."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if user.role == UserRole.APPLICANT and existing_license.holder_id != user.id:
                return Response(
                    {"existing_license": "You can only renew a license issued to your account."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            penalty_info = compute_late_renewal_penalty(existing_license)

        with transaction.atomic():
            application = Application.objects.create(
                applicant=target_applicant,
                registered_by=user if is_walk_in else None,
                application_type=app_type,
                category=category,
                driving_school=driving_school,
                existing_license=existing_license,
                status=ApplicationStatus.SUBMITTED,
                is_walk_in=is_walk_in,
            )
            ensure_application_slip_qr(application)

            # Inline document uploads supported via multipart form
            doc_field_map = {
                "id_card": DocumentType.ID_CARD,
                "education_cert": DocumentType.EDUCATION_CERT,
                "medical_clearance": DocumentType.MEDICAL_CLEARANCE,
                "photo": DocumentType.PHOTO,
                "old_license": DocumentType.OLD_LICENSE,
            }
            for field_name, doc_type in doc_field_map.items():
                uploaded_file = request.FILES.get(field_name)
                if uploaded_file:
                    doc = ApplicationDocument.objects.create(
                        application=application,
                        document_type=doc_type,
                        file=uploaded_file,
                        original_filename=uploaded_file.name,
                        uploaded_by=user,
                    )
                    if doc_type != DocumentType.PHOTO:
                        run_document_ocr(doc)

        msg = (
            f"Your {application.get_application_type_display()} application "
            f"({application.application_number}) for category {category.code} has been submitted."
        )
        if penalty_info and penalty_info["late_penalty_fee"] > 0:
            msg += f" Estimated late renewal penalty: {penalty_info['late_penalty_fee']} ETB."
        send_notification(
            recipient=target_applicant,
            event_type="APPLICATION_SUBMITTED",
            subject=f"Application Submitted: {application.application_number}",
            message=msg,
            application=application,
        )
        log_audit(
            request=request,
            action="APPLICATION_CREATED",
            resource_type="Application",
            resource_id=application.id,
            description=f"{app_type} application {application.application_number} created for {target_applicant.username}.",
        )

        response_data = ApplicationSerializer(application, context={"request": request}).data
        if penalty_info:
            response_data["estimated_penalty"] = {
                "days_overdue": penalty_info["days_overdue"],
                "grace_days": penalty_info["grace_days"],
                "billable_days": penalty_info["billable_days"],
                "late_penalty_fee": str(penalty_info["late_penalty_fee"]),
                "breakdown": penalty_info["breakdown"],
            }
        return Response(response_data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["post"],
        url_path="upload-document",
        parser_classes=[parsers.MultiPartParser, parsers.FormParser],
    )
    def upload_document(self, request, pk=None):
        """Upload a supporting document and automatically run OpenCV + Tesseract OCR."""
        application = self.get_object()
        if request.user.role not in (UserRole.APPLICANT, UserRole.REGISTRAR, UserRole.ADMIN):
            return Response({"detail": "Not permitted to upload documents."}, status=403)
        uploaded_file = request.FILES.get("file")
        doc_type = request.data.get("document_type", DocumentType.OTHER)
        if not uploaded_file:
            return Response({"file": "No file uploaded."}, status=400)
        if doc_type not in dict(DocumentType.choices):
            return Response({"document_type": "Invalid document type."}, status=400)

        doc = ApplicationDocument.objects.create(
            application=application,
            document_type=doc_type,
            file=uploaded_file,
            original_filename=uploaded_file.name,
            uploaded_by=request.user,
        )
        ocr_result = None
        if doc_type != DocumentType.PHOTO:
            ocr_result = run_document_ocr(doc)

        log_audit(
            request=request,
            action="DOCUMENT_UPLOADED",
            resource_type="ApplicationDocument",
            resource_id=doc.id,
            description=f"Uploaded {doc_type} for {application.application_number} (OCR: {doc.ocr_engine}).",
        )
        return Response(
            {
                "document": ApplicationDocumentSerializer(doc, context={"request": request}).data,
                "ocr": ocr_result,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="registrar-verify")
    def registrar_verify(self, request, pk=None):
        """
        Registrar verifies initial document completeness and forwards
        NEW trainees to the Driving School (creating TrainingAssignment),
        or forwards RENEWAL applications directly to License Officer review.
        """
        if request.user.role not in (UserRole.REGISTRAR, UserRole.ADMIN):
            return Response(
                {"detail": "Only Registrars can perform initial document verification."},
                status=status.HTTP_403_FORBIDDEN,
            )
        application = self.get_object()
        if application.status not in (ApplicationStatus.SUBMITTED, ApplicationStatus.DOC_VERIFIED):
            return Response(
                {"detail": f"Cannot verify application in status {application.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        notes = request.data.get("notes", "")
        mark_docs_verified = request.data.get("verify_all_documents", True)

        with transaction.atomic():
            if mark_docs_verified:
                application.documents.update(is_verified=True)
            application.registrar_verified_by = request.user
            application.registrar_verified_at = timezone.now()
            application.registrar_notes = notes

            if application.application_type == ApplicationType.NEW:
                school = application.driving_school or request.user.driving_school
                if not school:
                    return Response(
                        {"detail": "Assign a driving school before forwarding trainee."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                application.driving_school = school
                application.status = ApplicationStatus.DOC_VERIFIED
                application.save()
                TrainingAssignment.objects.get_or_create(
                    application=application,
                    defaults={
                        "driving_school": school,
                        "status": TrainingStatus.PENDING_INSTRUCTOR,
                    },
                )
                msg = (
                    f"Documents for {application.application_number} have been verified by the Registrar "
                    f"and forwarded to {school.name}. A Driving School Manager will assign your instructor."
                )
            else:
                application.status = ApplicationStatus.UNDER_REVIEW
                application.save()
                msg = (
                    f"Renewal documents for {application.application_number} have been verified by the "
                    f"Registrar and forwarded to the License Officer for review."
                )

        send_notification(
            recipient=application.applicant,
            event_type="REGISTRAR_VERIFIED",
            subject=f"Documents Verified: {application.application_number}",
            message=msg,
            application=application,
        )
        log_audit(
            request=request,
            action="REGISTRAR_VERIFIED_AND_FORWARDED",
            resource_type="Application",
            resource_id=application.id,
            description=f"Registrar verified {application.application_number} -> {application.status}.",
        )
        return Response(ApplicationSerializer(application, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="slip")
    def slip(self, request, pk=None):
        """Return QR-coded applicant slip metadata for printing/downloading."""
        application = self.get_object()
        ensure_application_slip_qr(application)
        penalty = (
            compute_late_renewal_penalty(application.existing_license)
            if application.application_type == ApplicationType.RENEWAL
            else None
        )
        cfg = SystemSetting.get_solo()
        return Response(
            {
                "office_name": cfg.office_name,
                "office_address": cfg.office_address,
                "contact_phone": cfg.contact_phone,
                "application_number": application.application_number,
                "application_type": application.application_type,
                "application_type_display": application.get_application_type_display(),
                "status": application.status,
                "status_display": application.get_status_display(),
                "applicant_name": application.applicant.full_name,
                "applicant_phone": application.applicant.phone,
                "applicant_national_id": application.applicant.national_id,
                "category_code": application.category.code,
                "category_name": application.category.name,
                "driving_school_name": application.driving_school.name if application.driving_school else None,
                "slip_token": str(application.applicant_slip_token),
                "slip_qr_url": (
                    request.build_absolute_uri(application.applicant_slip_qr.url)
                    if application.applicant_slip_qr
                    else None
                ),
                "qr_payload": f"DTSLIP|{application.application_number}|{application.applicant_slip_token}|{application.category.code}",
                "submitted_at": application.submitted_at,
                "base_fee": str(
                    application.category.renewal_fee
                    if application.application_type == ApplicationType.RENEWAL
                    else application.category.base_fee
                ),
                "penalty": {
                    "days_overdue": penalty["days_overdue"],
                    "late_penalty_fee": str(penalty["late_penalty_fee"]),
                    "breakdown": penalty["breakdown"],
                }
                if penalty
                else None,
            }
        )


class DocumentOCRView(APIView):
    """Manually trigger or re-run OpenCV + Tesseract OCR on an uploaded document."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, doc_id):
        doc = ApplicationDocument.objects.select_related("application", "application__applicant").filter(
            pk=doc_id
        ).first()
        if not doc:
            return Response({"detail": "Document not found."}, status=404)
        if request.user.role == UserRole.APPLICANT and doc.application.applicant_id != request.user.id:
            return Response({"detail": "Access denied."}, status=403)
        result = run_document_ocr(doc)
        return Response(
            {
                "document": ApplicationDocumentSerializer(doc, context={"request": request}).data,
                "ocr": result,
            }
        )


class RegistrarWalkInView(APIView):
    """Registrar creates a walk-in applicant account and submits their application in one step."""

    permission_classes = [IsRegistrar]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]

    def post(self, request):
        data = request.data
        required = ["first_name", "last_name", "phone", "category"]
        missing = [f for f in required if not data.get(f)]
        if missing:
            return Response({"missing_fields": missing}, status=400)

        category = LicenseCategory.objects.filter(pk=data.get("category"), is_active=True).first()
        if not category:
            return Response({"category": "Invalid category."}, status=400)

        app_type = data.get("application_type", ApplicationType.NEW)
        school_id = data.get("driving_school")
        school = (
            DrivingSchool.objects.filter(pk=school_id, is_accredited=True).first()
            if school_id
            else request.user.driving_school
        )
        if app_type == ApplicationType.NEW and not school:
            return Response({"driving_school": "Please select an accredited driving school."}, status=400)

        existing_license = None
        if app_type == ApplicationType.RENEWAL:
            lic_num = data.get("existing_license_number", "").strip()
            existing_license = DrivingLicense.objects.filter(license_number__iexact=lic_num).first()
            if not existing_license:
                return Response({"existing_license_number": "Existing license not found."}, status=400)

        # Build unique username/email if omitted
        base_user = (
            data.get("username")
            or f"walkin_{data['phone'].replace('+', '').replace(' ', '').replace('-', '')[-8:]}"
        ).lower()
        username = base_user
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_user}_{counter}"
            counter += 1
        email = data.get("email") or f"{username}@walkin.dt.gov.et"
        if User.objects.filter(email__iexact=email).exists():
            email = f"{username}_{counter}@walkin.dt.gov.et"

        national_id = data.get("national_id") or None
        if national_id and User.objects.filter(national_id=national_id).exists():
            return Response({"national_id": "A user with this National ID already exists."}, status=400)

        temp_password = data.get("password") or "Password123!"

        with transaction.atomic():
            applicant = User.objects.create_user(
                username=username,
                email=email,
                password=temp_password,
                first_name=data["first_name"].strip(),
                last_name=data["last_name"].strip(),
                role=UserRole.APPLICANT,
                phone=data["phone"].strip(),
                national_id=national_id,
                date_of_birth=data.get("date_of_birth") or None,
                gender=data.get("gender", ""),
                address=data.get("address", "Debre Tabor, Amhara"),
                kebele=data.get("kebele", ""),
                education_level=data.get("education_level", ""),
                driving_school=school,
            )
            application = Application.objects.create(
                applicant=applicant,
                registered_by=request.user,
                application_type=app_type,
                category=category,
                driving_school=school,
                existing_license=existing_license,
                status=ApplicationStatus.SUBMITTED,
                is_walk_in=True,
                registrar_notes=data.get("notes", "Registered at Driving School front desk."),
            )
            ensure_application_slip_qr(application)

            for field_name, doc_type in {
                "id_card": DocumentType.ID_CARD,
                "education_cert": DocumentType.EDUCATION_CERT,
                "medical_clearance": DocumentType.MEDICAL_CLEARANCE,
                "photo": DocumentType.PHOTO,
                "old_license": DocumentType.OLD_LICENSE,
            }.items():
                uploaded_file = request.FILES.get(field_name)
                if uploaded_file:
                    doc = ApplicationDocument.objects.create(
                        application=application,
                        document_type=doc_type,
                        file=uploaded_file,
                        original_filename=uploaded_file.name,
                        uploaded_by=request.user,
                    )
                    if doc_type != DocumentType.PHOTO:
                        run_document_ocr(doc)

        send_notification(
            recipient=applicant,
            event_type="WALKIN_REGISTERED",
            subject=f"Walk-In Application Registered: {application.application_number}",
            message=(
                f"Dear {applicant.full_name}, you were registered at {school.name if school else 'Transport Office'}. "
                f"Portal Username: {applicant.username} | Temporary Password: {temp_password} | "
                f"Application #: {application.application_number}."
            ),
            application=application,
        )
        log_audit(
            request=request,
            action="WALKIN_APPLICANT_REGISTERED",
            resource_type="Application",
            resource_id=application.id,
            description=f"Registrar {request.user.username} registered walk-in {applicant.username} ({application.application_number}).",
        )
        return Response(
            {
                "application": ApplicationSerializer(application, context={"request": request}).data,
                "credentials": {
                    "username": applicant.username,
                    "email": applicant.email,
                    "temporary_password": temp_password,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class MyLicensesView(APIView):
    """Returns driving licenses owned by the authenticated user (or all for staff)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role in (UserRole.LICENSE_OFFICER, UserRole.ADMIN, UserRole.ACCOUNTANT):
            qs = DrivingLicense.objects.select_related("holder", "category").all()
        else:
            qs = DrivingLicense.objects.select_related("holder", "category").filter(holder=user)
        return Response(DrivingLicenseSerializer(qs, many=True, context={"request": request}).data)


class RenewalPenaltyPreviewView(APIView):
    """Preview automatic late renewal penalty fee by license number."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        lic_number = request.query_params.get("license_number", "").strip()
        if not lic_number:
            return Response({"detail": "license_number query param is required."}, status=400)
        lic = DrivingLicense.objects.select_related("category", "holder").filter(
            license_number__iexact=lic_number
        ).first()
        if not lic:
            return Response({"detail": "License not found."}, status=404)
        if request.user.role == UserRole.APPLICANT and lic.holder_id != request.user.id:
            return Response({"detail": "This license does not belong to your account."}, status=403)
        penalty = compute_late_renewal_penalty(lic)
        return Response(
            {
                "license": DrivingLicenseSerializer(lic, context={"request": request}).data,
                "renewal_fee": str(lic.category.renewal_fee),
                "days_overdue": penalty["days_overdue"],
                "grace_days": penalty["grace_days"],
                "billable_days": penalty["billable_days"],
                "late_penalty_fee": str(penalty["late_penalty_fee"]),
                "estimated_total": str(lic.category.renewal_fee + penalty["late_penalty_fee"]),
                "breakdown": penalty["breakdown"],
            }
        )


class NotificationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Users view their own email/SMS notification log; Admin sees all."""

    serializer_class = NotificationLogSerializer

    def get_queryset(self):
        user = self.request.user
        qs = NotificationLog.objects.select_related("recipient", "application")
        if user.role != UserRole.ADMIN:
            qs = qs.filter(recipient=user)
        return qs

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response(NotificationLogSerializer(notif).data)
