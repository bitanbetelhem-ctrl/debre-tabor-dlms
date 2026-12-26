"""
Phase 5 API views:
- Traffic Police real-time driving license verification (QR scan payload / UUID token / manual number)
- Automatic roadside inspection logging with optional GPS coordinates & location notes
- Inspection history endpoint (Traffic Police sees own; Officer/Admin see all)
"""

import json
import re
import uuid
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole, log_audit

from .models import (
    Application,
    DrivingLicense,
    InspectionLog,
    InspectionMethod,
    InspectionResult,
)
from .serializers import DrivingLicenseSerializer, InspectionLogSerializer

LICENSE_NUM_REGEX = re.compile(r"\b(DT-DL-\d{4}-\d+)\b", re.IGNORECASE)
APP_NUM_REGEX = re.compile(r"\b(DT-APP-\d{4}-\d+)\b", re.IGNORECASE)
UUID_REGEX = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _safe_uuid(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(uuid.UUID(value.strip()))
    except (ValueError, TypeError, AttributeError):
        return None


def _parse_qr_or_query(raw_query: str) -> tuple[str | None, str | None, str | None]:
    """
    Parse any scanned QR payload or typed query:
    - Driving License QR: 'DTDLMS|<license_number>|<token>'
    - Applicant Slip QR:  'DTSLIP|<app_number>|<token>|<category>'
    - JSON payload:       '{"license_number": "...", "token": "..."}'
    - URL with params:    'https://.../?license_number=DT-DL-2025-00101'
    - Embedded pattern:   any text containing 'DT-DL-2025-00101'
    - UUID token or plain license number

    Returns (license_number, valid_uuid_token, application_number).
    """
    q = (raw_query or "").strip()
    if not q:
        return None, None, None

    upper = q.upper()
    if upper.startswith("DTDLMS|"):
        parts = q.split("|")
        lic_num = parts[1].strip().upper() if len(parts) > 1 and parts[1].strip() else None
        tok = _safe_uuid(parts[2]) if len(parts) > 2 else None
        return lic_num, tok, None

    if upper.startswith("DTSLIP|"):
        parts = q.split("|")
        app_num = parts[1].strip().upper() if len(parts) > 1 and parts[1].strip() else None
        tok = _safe_uuid(parts[2]) if len(parts) > 2 else None
        return None, tok, app_num

    if q.startswith("{") and q.endswith("}"):
        try:
            obj = json.loads(q)
            if isinstance(obj, dict):
                lic_num = str(
                    obj.get("license_number") or obj.get("licenseNumber") or obj.get("number") or ""
                ).strip().upper() or None
                tok = _safe_uuid(str(obj.get("verification_token") or obj.get("token") or ""))
                app_num = str(obj.get("application_number") or "").strip().upper() or None
                if lic_num or tok or app_num:
                    return lic_num, tok, app_num
        except (ValueError, TypeError):
            pass

    if "://" in q:
        try:
            parsed = urlparse(q)
            qs = parse_qs(parsed.query)
            lic_param = (qs.get("license_number") or qs.get("license") or [""])[0].strip().upper()
            tok_param = _safe_uuid((qs.get("token") or [""])[0])
            if lic_param or tok_param:
                return lic_param or None, tok_param, None
        except Exception:
            pass

    m_lic = LICENSE_NUM_REGEX.search(q)
    if m_lic:
        return m_lic.group(1).upper(), None, None

    m_app = APP_NUM_REGEX.search(q)
    if m_app:
        return None, None, m_app.group(1).upper()

    if UUID_REGEX.match(q):
        return None, _safe_uuid(q), None

    return q.upper(), None, None


class VerifyLicenseView(APIView):
    """
    Real-time license verification endpoint shared by the Traffic Police Web Portal
    and the Flutter Mobile Verification App. Logs every roadside inspection.
    """

    permission_classes = [permissions.IsAuthenticated]

    def _run_verification(self, request, params):
        if request.user.role not in (
            UserRole.TRAFFIC_POLICE,
            UserRole.LICENSE_OFFICER,
            UserRole.EXAMINER,
            UserRole.ADMIN,
        ):
            return Response(
                {"detail": "Only authorized verification officers can verify licenses."},
                status=status.HTTP_403_FORBIDDEN,
            )

        raw_query = (
            params.get("qr_payload")
            or params.get("license_number")
            or params.get("token")
            or params.get("query")
            or ""
        ).strip()
        if not raw_query:
            return Response(
                {"detail": "Provide 'license_number', 'qr_payload', or 'token'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        method = str(
            params.get("inspection_method")
            or (
                InspectionMethod.QR_SCAN
                if params.get("qr_payload") or params.get("token")
                else InspectionMethod.MANUAL_SEARCH
            )
        ).upper()
        if method not in (InspectionMethod.QR_SCAN, InspectionMethod.MANUAL_SEARCH):
            method = InspectionMethod.MANUAL_SEARCH

        lic_num, token, app_num = _parse_qr_or_query(raw_query)
        lic = None

        if lic_num and token:
            lic = (
                DrivingLicense.objects.select_related("holder", "category")
                .filter(Q(license_number__iexact=lic_num) & Q(verification_token=token))
                .first()
            )
            if not lic:
                lic = (
                    DrivingLicense.objects.select_related("holder", "category")
                    .filter(license_number__iexact=lic_num)
                    .first()
                )
        elif token and not app_num:
            lic = (
                DrivingLicense.objects.select_related("holder", "category")
                .filter(verification_token=token)
                .first()
            )
        elif lic_num:
            lic = (
                DrivingLicense.objects.select_related("holder", "category")
                .filter(license_number__iexact=lic_num)
                .first()
            )

        # If an applicant slip QR was scanned, check if a license was issued for that application
        slip_app = None
        if not lic and app_num:
            slip_app = (
                Application.objects.select_related("applicant", "category", "issued_license")
                .filter(application_number__iexact=app_num)
                .first()
            )
            if slip_app and hasattr(slip_app, "issued_license") and slip_app.issued_license:
                lic = DrivingLicense.objects.select_related("holder", "category").filter(
                    pk=slip_app.issued_license.pk
                ).first()

        result_status = lic.effective_status if lic else InspectionResult.NOT_FOUND

        lat_val = None
        lon_val = None
        try:
            raw_lat = params.get("latitude")
            raw_lon = params.get("longitude")
            if raw_lat not in (None, "", "null"):
                lat_val = Decimal(str(round(float(raw_lat), 6)))
            if raw_lon not in (None, "", "null"):
                lon_val = Decimal(str(round(float(raw_lon), 6)))
        except (ValueError, TypeError):
            lat_val = None
            lon_val = None

        inspection = InspectionLog.objects.create(
            license=lic,
            searched_query=(lic_num or raw_query)[:120],
            officer=request.user,
            inspection_method=method,
            result_status=result_status,
            location_name=params.get("location_name") or "Debre Tabor Checkpoint",
            latitude=lat_val,
            longitude=lon_val,
            notes=params.get("notes") or "",
        )
        log_audit(
            request=request,
            action="ROADSIDE_LICENSE_VERIFIED",
            resource_type="InspectionLog",
            resource_id=inspection.id,
            description=(
                f"Officer {request.user.username} verified '{lic_num or raw_query}' "
                f"via {method} -> {result_status}."
            ),
        )

        if not lic:
            if slip_app:
                msg = (
                    f"Application Slip {slip_app.application_number} belongs to "
                    f"{slip_app.applicant.full_name} (Category {slip_app.category.code}), "
                    f"status: {slip_app.get_status_display()}. No driving license issued yet."
                )
            else:
                msg = f"No driving license found matching '{lic_num or raw_query}'."
            return Response(
                {
                    "found": False,
                    "result_status": InspectionResult.NOT_FOUND,
                    "message": msg,
                    "scanned_query": raw_query,
                    "extracted_license_number": lic_num,
                    "inspection_id": inspection.id,
                    "inspection_method": method,
                    "inspected_at": inspection.inspected_at,
                },
                status=status.HTTP_200_OK,
            )

        data = DrivingLicenseSerializer(lic, context={"request": request}).data
        return Response(
            {
                "found": True,
                "result_status": result_status,
                "is_valid": result_status == "ACTIVE",
                "license": data,
                "scanned_query": raw_query,
                "extracted_license_number": lic.license_number,
                "inspection_id": inspection.id,
                "inspection_method": method,
                "inspected_at": inspection.inspected_at,
            }
        )

    def get(self, request):
        return self._run_verification(request, request.query_params)

    def post(self, request):
        return self._run_verification(request, request.data)


class InspectionLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Roadside inspection logs (Traffic Police sees own; Officer/Admin see all)."""

    serializer_class = InspectionLogSerializer

    def get_queryset(self):
        user = self.request.user
        qs = InspectionLog.objects.select_related(
            "officer", "license", "license__holder", "license__category"
        )
        if user.role == UserRole.TRAFFIC_POLICE:
            qs = qs.filter(officer=user)
        elif user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return InspectionLog.objects.none()

        res_filter = self.request.query_params.get("result_status")
        if res_filter:
            qs = qs.filter(result_status=res_filter)
        return qs
