"""
Phase 4 API views:
- Accountant & Payments: Chapa Sandbox init/verify/callback + bank deposit receipt upload
  + automatic late renewal penalty computation + Accountant approve/reject clearance
- License Officer: side-by-side OCR review (approve/reject), final license issuance/renewal
  with QR code, suspend/revoke/reactivate, ReportLab PDF digital license download,
  statistical/operational reports (JSON/CSV/PDF)
- System Administrator: overview KPIs + downloadable JSON database backup export
"""

import csv
import io
import json
from datetime import date, timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from rest_framework import parsers, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AuditLog, UserRole, log_audit
from accounts.permissions import IsAccountant, IsLicenseOfficer, IsSystemAdmin

from .models import (
    Application,
    ApplicationStatus,
    ApplicationType,
    DrivingLicense,
    DrivingSchool,
    Examination,
    InspectionLog,
    LicenseCategory,
    LicenseStatus,
    NotificationLog,
    Payment,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    SystemSetting,
)
from .serializers import DrivingLicenseSerializer, PaymentSerializer
from .services import (
    compute_late_renewal_penalty,
    ensure_license_qr,
    generate_qr_png_bytes,
    send_notification,
)

User = get_user_model()


def _compute_application_fee(application: Application) -> dict:
    """Compute base fee + automatic late renewal penalty fee for an application."""
    if application.application_type == ApplicationType.RENEWAL:
        base_fee = application.category.renewal_fee
        penalty = compute_late_renewal_penalty(application.existing_license)
        purpose = PaymentPurpose.RENEWAL
    elif application.status == ApplicationStatus.EXAM_FAILED:
        base_fee = (application.category.base_fee * Decimal("0.25")).quantize(Decimal("0.01"))
        penalty = {"days_overdue": 0, "late_penalty_fee": Decimal("0.00"), "breakdown": "Re-exam fee"}
        purpose = PaymentPurpose.REEXAM
    else:
        base_fee = application.category.base_fee
        penalty = {"days_overdue": 0, "late_penalty_fee": Decimal("0.00"), "breakdown": "Standard new license fee"}
        purpose = PaymentPurpose.NEW_LICENSE

    return {
        "purpose": purpose,
        "base_fee": base_fee,
        "days_overdue": penalty["days_overdue"],
        "late_penalty_fee": penalty["late_penalty_fee"],
        "total_amount": base_fee + penalty["late_penalty_fee"],
        "breakdown": penalty["breakdown"],
    }


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """List payments (Applicant sees own; Accountant/Officer/Admin see all) + verify/reject."""

    serializer_class = PaymentSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related("application", "applicant", "verified_by")
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(applicant=user)
        elif user.role not in (UserRole.ACCOUNTANT, UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Payment.objects.none()

        st = self.request.query_params.get("status")
        method = self.request.query_params.get("payment_method")
        if st:
            qs = qs.filter(status=st)
        if method:
            qs = qs.filter(payment_method=method)
        return qs

    @action(detail=True, methods=["post"], url_path="verify")
    def verify_payment(self, request, pk=None):
        """Accountant approves or rejects payment clearance."""
        if request.user.role not in (UserRole.ACCOUNTANT, UserRole.ADMIN):
            return Response({"detail": "Only Accountants can verify payments."}, status=403)
        payment = self.get_object()
        decision = str(request.data.get("decision", "")).upper()
        reason = request.data.get("rejection_reason", "")

        if decision not in ("APPROVE", "REJECT"):
            return Response({"decision": "Must be 'APPROVE' or 'REJECT'."}, status=400)

        with transaction.atomic():
            if decision == "APPROVE":
                payment.status = PaymentStatus.VERIFIED
                payment.verified_by = request.user
                payment.verified_at = timezone.now()
                payment.rejection_reason = ""
                payment.save()

                app = payment.application
                if app.status in (
                    ApplicationStatus.PAYMENT_PENDING,
                    ApplicationStatus.UNDER_REVIEW,
                    ApplicationStatus.SUBMITTED,
                    ApplicationStatus.DOC_VERIFIED,
                    ApplicationStatus.TRAINING_COMPLETED,
                ):
                    app.status = ApplicationStatus.PAYMENT_VERIFIED
                    app.save(update_fields=["status", "updated_at"])

                msg = (
                    f"Payment {payment.tx_ref} ({payment.total_amount} {payment.currency}) for "
                    f"{app.application_number} has been VERIFIED by the Accountant."
                )
                event = "PAYMENT_VERIFIED"
            else:
                payment.status = PaymentStatus.REJECTED
                payment.verified_by = request.user
                payment.verified_at = timezone.now()
                payment.rejection_reason = reason or "Receipt details could not be verified."
                payment.save()
                msg = (
                    f"Payment {payment.tx_ref} for {payment.application.application_number} was REJECTED. "
                    f"Reason: {payment.rejection_reason}. Please re-submit a valid payment."
                )
                event = "PAYMENT_REJECTED"

        send_notification(
            recipient=payment.applicant,
            event_type=event,
            subject=f"Payment {decision.title()}d: {payment.tx_ref}",
            message=msg,
            application=payment.application,
        )
        log_audit(
            request=request,
            action=f"PAYMENT_{decision}D",
            resource_type="Payment",
            resource_id=payment.id,
            description=f"Accountant {request.user.username} {decision.lower()}d {payment.tx_ref}.",
        )
        return Response(PaymentSerializer(payment, context={"request": request}).data)


class ChapaInitializeView(APIView):
    """Initialize a Chapa Sandbox payment with automatic late renewal penalty computation."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        app_id = request.data.get("application")
        application = Application.objects.select_related("category", "applicant", "existing_license").filter(
            pk=app_id
        ).first()
        if not application:
            return Response({"application": "Application not found."}, status=404)
        if request.user.role == UserRole.APPLICANT and application.applicant_id != request.user.id:
            return Response({"detail": "Access denied."}, status=403)

        fee = _compute_application_fee(application)
        payment = Payment.objects.create(
            application=application,
            applicant=application.applicant,
            payment_method=PaymentMethod.CHAPA,
            purpose=fee["purpose"],
            base_fee=fee["base_fee"],
            late_penalty_fee=fee["late_penalty_fee"],
            days_overdue=fee["days_overdue"],
            total_amount=fee["total_amount"],
            status=PaymentStatus.PENDING,
        )

        # Call Chapa API if a real sandbox key is configured; otherwise simulate cleanly
        secret_key = settings.CHAPA_SECRET_KEY or ""
        is_demo_key = "DEMO" in secret_key or "replace-with" in secret_key or not secret_key.startswith("CHASECK_")
        mode = "simulated-sandbox"

        if not is_demo_key:
            try:
                resp = requests.post(
                    f"{settings.CHAPA_API_URL.rstrip('/')}/transaction/initialize",
                    headers={"Authorization": f"Bearer {secret_key}"},
                    json={
                        "amount": str(payment.total_amount),
                        "currency": "ETB",
                        "email": application.applicant.email,
                        "first_name": application.applicant.first_name,
                        "last_name": application.applicant.last_name,
                        "tx_ref": payment.tx_ref,
                        "callback_url": settings.CHAPA_CALLBACK_URL,
                        "return_url": settings.CHAPA_RETURN_URL,
                        "customization": {
                            "title": "Debre Tabor Transport",
                            "description": f"{application.application_number} fee",
                        },
                    },
                    timeout=10,
                )
                payload = resp.json()
                if resp.status_code == 200 and payload.get("status") == "success":
                    payment.chapa_checkout_url = payload["data"]["checkout_url"]
                    payment.raw_gateway_response = payload
                    payment.save(update_fields=["chapa_checkout_url", "raw_gateway_response"])
                    mode = "chapa-live-sandbox"
            except Exception as exc:
                payment.raw_gateway_response = {"fallback_reason": str(exc)}

        if not payment.chapa_checkout_url:
            payment.chapa_checkout_url = f"https://checkout.chapa.co/checkout/payment/SANDBOX-{payment.tx_ref}"
            payment.raw_gateway_response = {
                "mode": "simulated-sandbox",
                "status": "initialized",
                "tx_ref": payment.tx_ref,
                "fee_breakdown": fee["breakdown"],
            }
            payment.save(update_fields=["chapa_checkout_url", "raw_gateway_response"])

        log_audit(
            request=request,
            action="CHAPA_PAYMENT_INITIALIZED",
            resource_type="Payment",
            resource_id=payment.id,
            description=f"Initialized Chapa sandbox payment {payment.tx_ref} ({payment.total_amount} ETB, mode={mode}).",
        )
        return Response(
            {
                "mode": mode,
                "checkout_url": payment.chapa_checkout_url,
                "fee_breakdown": fee["breakdown"],
                "payment": PaymentSerializer(payment, context={"request": request}).data,
            },
            status=201,
        )


class ChapaVerifyView(APIView):
    """Verify Chapa sandbox transaction (or simulate instant sandbox confirmation)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        tx_ref = request.data.get("tx_ref", "").strip()
        if not tx_ref:
            return Response({"tx_ref": "Transaction reference is required."}, status=400)
        payment = Payment.objects.select_related("application", "applicant").filter(tx_ref=tx_ref).first()
        if not payment:
            return Response({"detail": "Payment not found."}, status=404)
        if request.user.role == UserRole.APPLICANT and payment.applicant_id != request.user.id:
            return Response({"detail": "Access denied."}, status=403)

        payment.status = PaymentStatus.VERIFIED
        payment.chapa_transaction_id = f"CHAPA-SBX-{payment.tx_ref[-8:]}"
        payment.verified_at = timezone.now()
        payment.raw_gateway_response = {
            **payment.raw_gateway_response,
            "verified_status": "success",
            "verified_at": payment.verified_at.isoformat(),
        }
        payment.save()

        app = payment.application
        if app.status in (
            ApplicationStatus.PAYMENT_PENDING,
            ApplicationStatus.UNDER_REVIEW,
            ApplicationStatus.SUBMITTED,
            ApplicationStatus.DOC_VERIFIED,
            ApplicationStatus.TRAINING_COMPLETED,
        ):
            app.status = ApplicationStatus.PAYMENT_VERIFIED
            app.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=payment.applicant,
            event_type="CHAPA_PAYMENT_VERIFIED",
            subject=f"Payment Confirmed: {payment.tx_ref}",
            message=f"Your Chapa sandbox payment of {payment.total_amount} ETB for {app.application_number} is confirmed.",
            application=app,
        )
        log_audit(
            request=request,
            action="CHAPA_PAYMENT_VERIFIED",
            resource_type="Payment",
            resource_id=payment.id,
            description=f"Verified Chapa payment {payment.tx_ref} ({payment.total_amount} ETB).",
        )
        return Response(PaymentSerializer(payment, context={"request": request}).data)


class ChapaCallbackView(APIView):
    """Public Chapa webhook/callback endpoint."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        tx_ref = request.query_params.get("trx_ref") or request.query_params.get("tx_ref")
        return Response({"status": "received", "tx_ref": tx_ref})

    def post(self, request):
        tx_ref = request.data.get("tx_ref") or request.data.get("trx_ref")
        if tx_ref:
            payment = Payment.objects.filter(tx_ref=tx_ref).first()
            if payment and payment.status == PaymentStatus.PENDING:
                payment.status = PaymentStatus.AWAITING_VERIFICATION
                payment.raw_gateway_response = request.data
                payment.save(update_fields=["status", "raw_gateway_response"])
        return Response({"status": "ok"})


class BankReceiptUploadView(APIView):
    """Applicant uploads bank deposit receipt for manual verification by Accountant."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def post(self, request):
        app_id = request.data.get("application")
        application = Application.objects.select_related("category", "applicant", "existing_license").filter(
            pk=app_id
        ).first()
        if not application:
            return Response({"application": "Application not found."}, status=404)
        if request.user.role == UserRole.APPLICANT and application.applicant_id != request.user.id:
            return Response({"detail": "Access denied."}, status=403)

        receipt_file = request.FILES.get("receipt_file")
        if not receipt_file:
            return Response({"receipt_file": "Please upload the bank deposit receipt."}, status=400)

        fee = _compute_application_fee(application)
        payment = Payment.objects.create(
            application=application,
            applicant=application.applicant,
            payment_method=PaymentMethod.BANK_RECEIPT,
            purpose=fee["purpose"],
            base_fee=fee["base_fee"],
            late_penalty_fee=fee["late_penalty_fee"],
            days_overdue=fee["days_overdue"],
            total_amount=fee["total_amount"],
            bank_name=request.data.get("bank_name", "Commercial Bank of Ethiopia"),
            bank_reference_number=request.data.get("bank_reference_number", ""),
            deposit_date=request.data.get("deposit_date") or date.today(),
            receipt_file=receipt_file,
            status=PaymentStatus.AWAITING_VERIFICATION,
        )
        send_notification(
            recipient=application.applicant,
            event_type="RECEIPT_UPLOADED",
            subject=f"Bank Receipt Submitted: {payment.tx_ref}",
            message=(
                f"Your bank deposit receipt ({payment.bank_name}, Ref: {payment.bank_reference_number}) "
                f"for {payment.total_amount} ETB is awaiting Accountant verification."
            ),
            application=application,
        )
        log_audit(
            request=request,
            action="BANK_RECEIPT_UPLOADED",
            resource_type="Payment",
            resource_id=payment.id,
            description=f"Uploaded bank receipt {payment.tx_ref} ({payment.total_amount} ETB).",
        )
        return Response(
            {
                "fee_breakdown": fee["breakdown"],
                "payment": PaymentSerializer(payment, context={"request": request}).data,
            },
            status=201,
        )


class OfficerReviewView(APIView):
    """License Officer reviews application side-by-side with OCR text; approves or rejects."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, app_id):
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Response({"detail": "Only License Officers can review applications."}, status=403)
        application = Application.objects.select_related("applicant", "category").filter(pk=app_id).first()
        if not application:
            return Response({"detail": "Application not found."}, status=404)

        decision = str(request.data.get("decision", "")).upper()
        notes = request.data.get("notes", "")
        reason = request.data.get("rejection_reason", "")
        if decision not in ("APPROVE", "REJECT"):
            return Response({"decision": "Must be 'APPROVE' or 'REJECT'."}, status=400)
        if decision == "REJECT" and not reason.strip():
            return Response({"rejection_reason": "Rejection reason is required."}, status=400)

        application.reviewed_by = request.user
        application.reviewed_at = timezone.now()
        application.officer_notes = notes
        if decision == "APPROVE":
            application.status = ApplicationStatus.PAYMENT_PENDING
            application.rejection_reason = ""
            fee = _compute_application_fee(application)
            msg = (
                f"Application {application.application_number} has been approved by the License Officer. "
                f"Please pay {fee['total_amount']} ETB (Base: {fee['base_fee']} ETB, "
                f"Late Penalty: {fee['late_penalty_fee']} ETB) via Chapa or Bank Receipt."
            )
            subject = f"Application Approved — Payment Due ({application.application_number})"
        else:
            application.status = ApplicationStatus.REJECTED
            application.rejection_reason = reason
            msg = f"Application {application.application_number} was REJECTED. Reason: {reason}"
            subject = f"Application Rejected ({application.application_number})"

        application.save()
        send_notification(
            recipient=application.applicant,
            event_type=f"OFFICER_{decision}D",
            subject=subject,
            message=msg,
            application=application,
        )
        log_audit(
            request=request,
            action=f"OFFICER_APPLICATION_{decision}D",
            resource_type="Application",
            resource_id=application.id,
            description=f"License Officer {request.user.username} {decision.lower()}d {application.application_number}.",
        )
        from .serializers import ApplicationSerializer

        return Response(ApplicationSerializer(application, context={"request": request}).data)


class IssueLicenseView(APIView):
    """License Officer grants final approval and issues/renews a QR-coded DrivingLicense."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, app_id):
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Response({"detail": "Only License Officers can issue driving licenses."}, status=403)
        application = Application.objects.select_related(
            "applicant", "category", "existing_license"
        ).filter(pk=app_id).first()
        if not application:
            return Response({"detail": "Application not found."}, status=404)

        if application.status == ApplicationStatus.ALCOHOL_BLOCKED:
            return Response(
                {"detail": "Cannot issue license: candidate is blocked due to positive alcohol test."},
                status=403,
            )
        if application.application_type == ApplicationType.NEW and application.status not in (
            ApplicationStatus.EXAM_PASSED,
            ApplicationStatus.PAYMENT_VERIFIED,
        ):
            return Response(
                {"detail": f"Candidate must pass exams before license issuance (current: {application.status})."},
                status=400,
            )

        today = date.today()
        validity_days = application.category.validity_years * 365

        with transaction.atomic():
            if application.application_type == ApplicationType.RENEWAL and application.existing_license:
                lic = application.existing_license
                lic.issue_date = today
                lic.expiry_date = today + timedelta(days=validity_days)
                lic.status = LicenseStatus.ACTIVE
                lic.status_reason = f"Renewed via {application.application_number}"
                lic.issued_by = request.user
                lic.renewal_count += 1
                lic.save()
                ensure_license_qr(lic)
            else:
                existing = DrivingLicense.objects.filter(application=application).first()
                if existing:
                    lic = existing
                else:
                    lic = DrivingLicense.objects.create(
                        holder=application.applicant,
                        application=application,
                        category=application.category,
                        issue_date=today,
                        expiry_date=today + timedelta(days=validity_days),
                        status=LicenseStatus.ACTIVE,
                        issued_by=request.user,
                    )
                    ensure_license_qr(lic)

            application.status = ApplicationStatus.LICENSE_ISSUED
            application.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=application.applicant,
            event_type="LICENSE_ISSUED",
            subject=f"Driving License Issued: {lic.license_number}",
            message=(
                f"Congratulations! Your driving license {lic.license_number} (Category {lic.category.code}) "
                f"is ACTIVE from {lic.issue_date} until {lic.expiry_date}. "
                f"Download your QR-coded digital license from your dashboard."
            ),
            application=application,
        )
        log_audit(
            request=request,
            action="LICENSE_ISSUED",
            resource_type="DrivingLicense",
            resource_id=lic.id,
            description=f"Issued/renewed license {lic.license_number} for {application.applicant.username}.",
        )
        return Response(DrivingLicenseSerializer(lic, context={"request": request}).data, status=201)


class DrivingLicenseViewSet(viewsets.ReadOnlyModelViewSet):
    """Officer/Admin license registry with suspend/revoke/reactivate + PDF download."""

    serializer_class = DrivingLicenseSerializer

    def get_queryset(self):
        user = self.request.user
        qs = DrivingLicense.objects.select_related("holder", "category", "issued_by")
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(holder=user)
        elif user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.TRAFFIC_POLICE):
            return DrivingLicense.objects.none()

        st = self.request.query_params.get("status")
        search = self.request.query_params.get("search")
        if st:
            qs = qs.filter(status=st)
        if search:
            qs = qs.filter(
                Q(license_number__icontains=search)
                | Q(holder__first_name__icontains=search)
                | Q(holder__last_name__icontains=search)
                | Q(holder__national_id__icontains=search)
            )
        return qs

    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request, pk=None):
        """Suspend, revoke, or reactivate a driving license."""
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Response({"detail": "Only License Officers can change license status."}, status=403)
        lic = self.get_object()
        new_status = str(request.data.get("status", "")).upper()
        reason = request.data.get("reason", "")
        if new_status not in (LicenseStatus.ACTIVE, LicenseStatus.SUSPENDED, LicenseStatus.REVOKED):
            return Response({"status": "Must be ACTIVE, SUSPENDED, or REVOKED."}, status=400)

        lic.status = new_status
        lic.status_reason = reason
        lic.save(update_fields=["status", "status_reason", "updated_at"])

        send_notification(
            recipient=lic.holder,
            event_type=f"LICENSE_{new_status}",
            subject=f"License Status Updated: {lic.license_number} -> {new_status}",
            message=f"Your driving license {lic.license_number} status is now {new_status}. {reason}",
        )
        log_audit(
            request=request,
            action=f"LICENSE_{new_status}",
            resource_type="DrivingLicense",
            resource_id=lic.id,
            description=f"Changed {lic.license_number} status to {new_status}. Reason: {reason}",
        )
        return Response(DrivingLicenseSerializer(lic, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="pdf")
    def download_pdf(self, request, pk=None):
        """Generate a printable ReportLab PDF Digital Driving License with QR code."""
        lic = self.get_object()
        buf = io.BytesIO()
        page_w, page_h = landscape((160 * mm, 100 * mm))
        p = canvas.Canvas(buf, pagesize=(page_w, page_h))

        # Background card
        p.setFillColor(colors.HexColor("#f8fafc"))
        p.rect(0, 0, page_w, page_h, fill=1, stroke=0)

        # Top government banner
        p.setFillColor(colors.HexColor("#0f2557"))
        p.rect(0, page_h - 22 * mm, page_w, 22 * mm, fill=1, stroke=0)
        # Ethiopian tricolor accent stripe
        p.setFillColor(colors.HexColor("#078930"))
        p.rect(0, page_h - 24 * mm, page_w / 3, 2 * mm, fill=1, stroke=0)
        p.setFillColor(colors.HexColor("#D4A017"))
        p.rect(page_w / 3, page_h - 24 * mm, page_w / 3, 2 * mm, fill=1, stroke=0)
        p.setFillColor(colors.HexColor("#DA121A"))
        p.rect((page_w * 2) / 3, page_h - 24 * mm, page_w / 3, 2 * mm, fill=1, stroke=0)

        p.setFillColor(colors.HexColor("#fde68a"))
        p.setFont("Helvetica-Bold", 7)
        p.drawString(8 * mm, page_h - 9 * mm, "FEDERAL DEMOCRATIC REPUBLIC OF ETHIOPIA  •  AMHARA REGION")
        p.setFillColor(colors.white)
        p.setFont("Helvetica-Bold", 12)
        p.drawString(8 * mm, page_h - 16 * mm, "DEBRE TABOR CITY TRANSPORT OFFICE — DRIVING LICENSE")

        # QR Code on right
        qr_payload = f"DTDLMS|{lic.license_number}|{lic.verification_token}"
        qr_bytes = generate_qr_png_bytes(qr_payload)
        p.drawImage(ImageReader(io.BytesIO(qr_bytes)), page_w - 46 * mm, 24 * mm, width=38 * mm, height=38 * mm)
        p.setFillColor(colors.HexColor("#475569"))
        p.setFont("Helvetica", 6.5)
        p.drawCentredString(page_w - 27 * mm, 20 * mm, "Scan to Verify Live Status")

        # Holder details on left
        y = page_h - 35 * mm
        rows = [
            ("LICENSE NUMBER", lic.license_number),
            ("FULL NAME", lic.holder.full_name.upper()),
            ("NATIONAL / KEBELE ID", lic.holder.national_id or "N/A"),
            ("CATEGORY", f"{lic.category.code} — {lic.category.name}"),
            ("ISSUE DATE", str(lic.issue_date)),
            ("EXPIRY DATE", str(lic.expiry_date)),
            ("STATUS", lic.effective_status),
        ]
        for label, val in rows:
            p.setFillColor(colors.HexColor("#64748b"))
            p.setFont("Helvetica-Bold", 6.5)
            p.drawString(8 * mm, y, label)
            p.setFillColor(
                colors.HexColor("#059669") if (label == "STATUS" and val == "ACTIVE") else colors.HexColor("#0f172a")
            )
            p.setFont("Helvetica-Bold", 10 if label in ("LICENSE NUMBER", "FULL NAME") else 8.5)
            p.drawString(8 * mm, y - 4 * mm, val)
            y -= 9.5 * mm

        p.setFillColor(colors.HexColor("#94a3b8"))
        p.setFont("Helvetica", 6)
        p.drawString(8 * mm, 5 * mm, f"Verification Token: {lic.verification_token}  |  Renewals: {lic.renewal_count}")
        p.showPage()
        p.save()

        buf.seek(0)
        response = HttpResponse(buf.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{lic.license_number}.pdf"'
        return response


class ReportsSummaryView(APIView):
    """Statistical & operational reports for License Officer and Admin (JSON / CSV / PDF)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.ACCOUNTANT, UserRole.ADMIN):
            return Response({"detail": "Access denied."}, status=403)

        total_apps = Application.objects.count()
        apps_by_status = {
            row["status"]: row["c"]
            for row in Application.objects.values("status").annotate(c=Count("id"))
        }
        licenses_by_status = {
            row["status"]: row["c"]
            for row in DrivingLicense.objects.values("status").annotate(c=Count("id"))
        }
        verified_revenue = Payment.objects.filter(status=PaymentStatus.VERIFIED).aggregate(
            total=Sum("total_amount"), penalty=Sum("late_penalty_fee")
        )
        alcohol_blocks = Examination.objects.filter(is_blocked_by_alcohol=True).count()
        total_inspections = InspectionLog.objects.count()

        export_fmt = request.query_params.get("export")
        if export_fmt == "csv":
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="transport_office_report.csv"'
            writer = csv.writer(response)
            writer.writerow(["Metric", "Value"])
            writer.writerow(["Total Applications", total_apps])
            writer.writerow(["Total Issued Licenses", DrivingLicense.objects.count()])
            writer.writerow(["Verified Revenue (ETB)", verified_revenue["total"] or 0])
            writer.writerow(["Late Penalty Revenue (ETB)", verified_revenue["penalty"] or 0])
            writer.writerow(["Alcohol Test Blocks", alcohol_blocks])
            writer.writerow(["Roadside Inspections", total_inspections])
            for k, v in apps_by_status.items():
                writer.writerow([f"Applications: {k}", v])
            return response

        if export_fmt == "pdf":
            buf = io.BytesIO()
            p = canvas.Canvas(buf, pagesize=A4)
            p.setFont("Helvetica-Bold", 16)
            p.drawString(20 * mm, 275 * mm, "Debre Tabor City Transport Office")
            p.setFont("Helvetica", 11)
            p.drawString(20 * mm, 268 * mm, f"Operational & Statistical Report — Generated {date.today()}")
            p.line(20 * mm, 264 * mm, 190 * mm, 264 * mm)
            y = 250 * mm
            metrics = [
                ("Total Applications", str(total_apps)),
                ("Total Licenses Issued", str(DrivingLicense.objects.count())),
                ("Verified Revenue", f"{verified_revenue['total'] or 0} ETB"),
                ("Late Renewal Penalties Collected", f"{verified_revenue['penalty'] or 0} ETB"),
                ("Alcohol Test Blocks (Strict Gate)", str(alcohol_blocks)),
                ("Roadside Inspections Logged", str(total_inspections)),
            ]
            for label, val in metrics:
                p.setFont("Helvetica-Bold", 11)
                p.drawString(25 * mm, y, label)
                p.setFont("Helvetica", 11)
                p.drawString(130 * mm, y, val)
                y -= 10 * mm
            y -= 8 * mm
            p.setFont("Helvetica-Bold", 12)
            p.drawString(25 * mm, y, "Applications by Status")
            y -= 8 * mm
            p.setFont("Helvetica", 10)
            for k, v in apps_by_status.items():
                p.drawString(30 * mm, y, f"{k}: {v}")
                y -= 6.5 * mm
            p.showPage()
            p.save()
            buf.seek(0)
            resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
            resp["Content-Disposition"] = 'attachment; filename="transport_office_report.pdf"'
            return resp

        return Response(
            {
                "total_applications": total_apps,
                "applications_by_status": apps_by_status,
                "total_licenses": DrivingLicense.objects.count(),
                "licenses_by_status": licenses_by_status,
                "verified_revenue_etb": str(verified_revenue["total"] or Decimal("0.00")),
                "late_penalty_revenue_etb": str(verified_revenue["penalty"] or Decimal("0.00")),
                "pending_payments": Payment.objects.filter(status=PaymentStatus.AWAITING_VERIFICATION).count(),
                "alcohol_blocks": alcohol_blocks,
                "total_inspections": total_inspections,
            }
        )


class AdminBackupExportView(APIView):
    """System Administrator triggers downloadable JSON database backup export."""

    permission_classes = [IsSystemAdmin]

    def get(self, request):
        cfg = SystemSetting.get_solo()
        snapshot = {
            "exported_at": timezone.now().isoformat(),
            "exported_by": request.user.username,
            "database_backend": getattr(settings, "ACTIVE_DB_BACKEND", "unknown"),
            "settings": {
                "office_name": cfg.office_name,
                "late_penalty_grace_days": cfg.late_penalty_grace_days,
                "late_penalty_flat_fee": str(cfg.late_penalty_flat_fee),
                "late_penalty_per_day": str(cfg.late_penalty_per_day),
                "passing_theory_score": str(cfg.passing_theory_score),
                "passing_practical_score": str(cfg.passing_practical_score),
                "chapa_sandbox_mode": cfg.chapa_sandbox_mode,
            },
            "users": list(
                User.objects.values(
                    "id", "username", "email", "first_name", "last_name", "role",
                    "phone", "national_id", "is_active", "driving_school_id",
                )
            ),
            "categories": list(LicenseCategory.objects.values("id", "code", "name", "base_fee", "renewal_fee", "min_age", "validity_years")),
            "driving_schools": list(DrivingSchool.objects.values("id", "name", "accreditation_code", "address", "is_accredited")),
            "applications": list(Application.objects.values("id", "application_number", "applicant_id", "application_type", "category_id", "status")),
            "payments": list(Payment.objects.values("id", "tx_ref", "application_id", "payment_method", "total_amount", "late_penalty_fee", "status")),
            "driving_licenses": list(DrivingLicense.objects.values("id", "license_number", "holder_id", "category_id", "issue_date", "expiry_date", "status")),
            "inspections": list(InspectionLog.objects.values("id", "searched_query", "officer_id", "inspection_method", "result_status")),
            "notifications_count": NotificationLog.objects.count(),
            "audit_logs_count": AuditLog.objects.count(),
        }
        log_audit(
            request=request,
            action="DATABASE_BACKUP_EXPORTED",
            resource_type="Database",
            resource_id="backup",
            description=f"Admin {request.user.username} exported JSON database backup snapshot.",
        )
        raw = json.dumps(snapshot, indent=2, default=str)
        response = HttpResponse(raw, content_type="application/json")
        response["Content-Disposition"] = (
            f'attachment; filename="debre_tabor_dlms_backup_{date.today().isoformat()}.json"'
        )
        return response
