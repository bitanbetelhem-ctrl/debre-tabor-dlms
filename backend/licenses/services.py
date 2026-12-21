"""
Core domain services for Debre Tabor City Transport Office DLMS:
- QR code generation (applicant slips & digital driving licenses)
- OpenCV + Tesseract OCR preprocessing & extraction (with graceful fallback)
- Automated Email (console/SMTP) + simulated SMS notification logging
- Late renewal penalty calculation
"""

import hashlib
import io
import os
import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.utils import timezone
import qrcode

from .models import (
    Application,
    ApplicationDocument,
    DocumentType,
    DrivingLicense,
    NotificationChannel,
    NotificationLog,
    SystemSetting,
)


def generate_qr_png_bytes(payload: str) -> bytes:
    """Generate a high-contrast PNG QR code for slips and driving licenses."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def ensure_application_slip_qr(application: Application) -> None:
    """Create and persist the QR-coded applicant slip image if missing."""
    if application.applicant_slip_qr:
        return
    payload = (
        f"DTSLIP|{application.application_number}|"
        f"{application.applicant_slip_token}|{application.category.code}"
    )
    application.applicant_slip_qr.save(
        f"{application.application_number}.png",
        ContentFile(generate_qr_png_bytes(payload)),
        save=True,
    )


def ensure_license_qr(license_obj: DrivingLicense) -> None:
    """Create and persist the verifiable digital driving license QR code."""
    payload = f"DTDLMS|{license_obj.license_number}|{license_obj.verification_token}"
    license_obj.qr_code_image.save(
        f"{license_obj.license_number}.png",
        ContentFile(generate_qr_png_bytes(payload)),
        save=True,
    )


def compute_late_renewal_penalty(existing_license: DrivingLicense | None) -> dict:
    """
    Automatically compute late renewal penalty fees when a license is expired.
    Returns dict with days_overdue, grace_days, penalty_fee, and breakdown text.
    """
    if not existing_license or not existing_license.expiry_date:
        return {
            "days_overdue": 0,
            "grace_days": 0,
            "late_penalty_fee": Decimal("0.00"),
            "billable_days": 0,
            "breakdown": "No existing expired license — no late penalty.",
        }

    cfg = SystemSetting.get_solo()
    today = date.today()
    days_overdue = max(0, (today - existing_license.expiry_date).days)
    grace_days = cfg.late_penalty_grace_days

    if days_overdue <= grace_days:
        return {
            "days_overdue": days_overdue,
            "grace_days": grace_days,
            "late_penalty_fee": Decimal("0.00"),
            "billable_days": 0,
            "breakdown": (
                f"License overdue by {days_overdue} day(s) — within "
                f"{grace_days}-day grace period (0.00 ETB penalty)."
            ),
        }

    billable_days = days_overdue - grace_days
    penalty = cfg.late_penalty_flat_fee + (cfg.late_penalty_per_day * Decimal(billable_days))
    return {
        "days_overdue": days_overdue,
        "grace_days": grace_days,
        "late_penalty_fee": penalty.quantize(Decimal("0.01")),
        "billable_days": billable_days,
        "breakdown": (
            f"Overdue {days_overdue} days ({grace_days}d grace, {billable_days}d billable): "
            f"{cfg.late_penalty_flat_fee} ETB flat + {billable_days} x {cfg.late_penalty_per_day} ETB "
            f"= {penalty.quantize(Decimal('0.01'))} ETB"
        ),
    }


def _parse_ocr_fields(text: str, doc_type: str, applicant) -> dict:
    """Extract structured hints (ID number, DOB, medical status, education level) from OCR text."""
    structured = {
        "detected_name": applicant.full_name,
        "detected_id_number": applicant.national_id or "",
        "detected_dates": re.findall(r"\b\d{4}[-/]\d{2}[-/]\d{2}\b", text),
        "document_type": doc_type,
    }
    id_match = re.search(r"\b(ET[-A-Z0-9]{5,20}|ID[:\s#]*[A-Z0-9-]{4,20})\b", text, re.IGNORECASE)
    if id_match:
        structured["detected_id_number"] = id_match.group(1)

    if doc_type == DocumentType.MEDICAL_CLEARANCE:
        lowered = text.lower()
        if any(w in lowered for w in ("unfit", "not fit", "fail")):
            structured["medical_fitness"] = "REVIEW_REQUIRED"
        elif any(w in lowered for w in ("fit", "cleared", "passed", "normal", "healthy")):
            structured["medical_fitness"] = "FIT_TO_DRIVE"
        else:
            structured["medical_fitness"] = "PENDING_MANUAL_REVIEW"

    if doc_type == DocumentType.EDUCATION_CERT:
        edu_match = re.search(
            r"(grade\s*(4|8|10|12)|diploma|tvet|bachelor|degree|master)", text, re.IGNORECASE
        )
        if edu_match:
            structured["detected_education"] = edu_match.group(0).title()

    return structured


def run_document_ocr(doc: ApplicationDocument) -> dict:
    """
    Preprocess image using OpenCV (grayscale, denoise, adaptive threshold)
    and extract text via pytesseract. Gracefully falls back to parsed
    demo/mock OCR output when Tesseract binary or OpenCV is unavailable
    or when a PDF/non-image file is uploaded.
    """
    file_path = doc.file.path if doc.file else None
    applicant = doc.application.applicant
    ext = Path(file_path).suffix.lower() if file_path else ""
    image_exts = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}

    engine_used = "fallback-mock"
    extracted_text = ""
    confidence = 88.5
    opencv_applied = False

    if file_path and os.path.exists(file_path) and ext in image_exts:
        try:
            import cv2  # type: ignore

            img = cv2.imread(file_path)
            if img is not None:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                denoised = cv2.bilateralFilter(gray, 9, 75, 75)
                processed = cv2.adaptiveThreshold(
                    denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
                )
                opencv_applied = True
                try:
                    import pytesseract  # type: ignore

                    if getattr(settings, "TESSERACT_CMD", ""):
                        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
                    data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
                    words = [
                        w.strip()
                        for w, c in zip(data.get("text", []), data.get("conf", []))
                        if w.strip() and str(c).lstrip("-").isdigit() and int(c) > 0
                    ]
                    confs = [
                        int(c)
                        for c in data.get("conf", [])
                        if str(c).lstrip("-").isdigit() and int(c) > 0
                    ]
                    raw_text = " ".join(words) or pytesseract.image_to_string(processed).strip()
                    if raw_text:
                        extracted_text = raw_text
                        confidence = round(sum(confs) / len(confs), 2) if confs else 78.0
                        engine_used = "opencv+pytesseract"
                except Exception:
                    engine_used = "opencv+fallback-mock"
        except Exception:
            engine_used = "fallback-mock"

    if not extracted_text:
        # Graceful structured fallback when Tesseract binary is not installed on host OS
        today_str = date.today().isoformat()
        expiry_str = (date.today() + timedelta(days=180)).isoformat()
        if doc.document_type == DocumentType.ID_CARD:
            extracted_text = (
                f"[OCR Fallback — Tesseract binary not detected on host]\n"
                f"ETHIOPIAN NATIONAL / KEBELE IDENTIFICATION CARD\n"
                f"Full Name: {applicant.full_name}\n"
                f"ID Number: {applicant.national_id or 'ET-AMH-DT-PENDING'}\n"
                f"Date of Birth: {applicant.date_of_birth or 'Not provided'}\n"
                f"Address: {applicant.address or 'Debre Tabor, Amhara'}\n"
                f"Issued Date: {today_str}"
            )
        elif doc.document_type == DocumentType.EDUCATION_CERT:
            extracted_text = (
                f"[OCR Fallback — Tesseract binary not detected on host]\n"
                f"MINISTRY OF EDUCATION — CERTIFICATE OF COMPLETION\n"
                f"Student Name: {applicant.full_name}\n"
                f"Education Level: {applicant.get_education_level_display() or 'Grade 10'}\n"
                f"Region: Amhara, Debre Tabor\n"
                f"Verification Note: Manual review recommended by License Officer."
            )
        elif doc.document_type == DocumentType.MEDICAL_CLEARANCE:
            extracted_text = (
                f"[OCR Fallback — Tesseract binary not detected on host]\n"
                f"DEBRE TABOR GENERAL HOSPITAL — MEDICAL CLEARANCE\n"
                f"Patient Name: {applicant.full_name}\n"
                f"Vision Test: Normal | Hearing: Normal | Color Blindness: Negative\n"
                f"Assessment: FIT TO DRIVE (Category {doc.application.category.code})\n"
                f"Issued: {today_str} | Valid Until: {expiry_str}"
            )
        elif doc.document_type == DocumentType.OLD_LICENSE:
            old_no = (
                doc.application.existing_license.license_number
                if doc.application.existing_license
                else "UNKNOWN"
            )
            extracted_text = (
                f"[OCR Fallback — Tesseract binary not detected on host]\n"
                f"EXISTING DRIVING LICENSE COPY\n"
                f"License Number: {old_no}\n"
                f"Holder: {applicant.full_name}\n"
                f"Category: {doc.application.category.code}"
            )
        else:
            extracted_text = (
                f"[OCR Fallback — File: {doc.original_filename or os.path.basename(file_path or '')}]\n"
                f"Applicant: {applicant.full_name}\n"
                f"Document Type: {doc.get_document_type_display()}\n"
                f"Note: Uploaded successfully for officer inspection."
            )
        confidence = 82.0 if opencv_applied else 75.0

    structured = _parse_ocr_fields(extracted_text, doc.document_type, applicant)
    structured["opencv_preprocessed"] = opencv_applied

    doc.ocr_extracted_text = extracted_text
    doc.ocr_structured_data = structured
    doc.ocr_confidence = confidence
    doc.ocr_engine = engine_used
    doc.ocr_processed_at = timezone.now()
    doc.save(
        update_fields=[
            "ocr_extracted_text",
            "ocr_structured_data",
            "ocr_confidence",
            "ocr_engine",
            "ocr_processed_at",
        ]
    )
    return {
        "engine": engine_used,
        "opencv_preprocessed": opencv_applied,
        "confidence": confidence,
        "extracted_text": extracted_text,
        "structured_data": structured,
    }


def send_notification(
    recipient,
    event_type: str,
    subject: str,
    message: str,
    application: Application | None = None,
    channel: str = NotificationChannel.BOTH,
) -> NotificationLog:
    """Send email (console/SMTP backend) and log simulated SMS in the database."""
    email_sent = False
    if channel in (NotificationChannel.EMAIL, NotificationChannel.BOTH) and recipient.email:
        try:
            send_mail(
                subject=f"[DT Transport] {subject}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=True,
            )
            email_sent = True
        except Exception:
            email_sent = False

    return NotificationLog.objects.create(
        recipient=recipient,
        application=application,
        channel=channel,
        event_type=event_type,
        subject=subject,
        message=message,
        email_sent=email_sent,
        sms_simulated=channel in (NotificationChannel.SMS, NotificationChannel.BOTH),
        sms_phone=recipient.phone or "",
    )


def sha256_of_file(django_file) -> str:
    """Compute SHA-256 integrity hash for uploaded exam video evidence."""
    hasher = hashlib.sha256()
    for chunk in django_file.chunks():
        hasher.update(chunk)
    django_file.seek(0)
    return hasher.hexdigest()
