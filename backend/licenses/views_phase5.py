"""
Phase 5 API views:
- Traffic Police real-time driving license verification (QR scan payload / UUID token / manual number)
- Automatic roadside inspection logging with optional GPS coordinates & location notes
- Inspection history endpoint (Traffic Police sees own; Officer/Admin see all)
"""

from decimal import Decimal

from django.db.models import Q
from rest_framework import permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole, log_audit

from .models import (
    DrivingLicense,
    InspectionLog,
    InspectionMethod,
    InspectionResult,
)
from .serializers import DrivingLicenseSerializer, InspectionLogSerializer


def _parse_qr_or_query(raw_query: str) -> tuple[str | None, str | None]:
    """
    Parse either a QR payload ('DTDLMS|<license_number>|<token>')
    or a plain license number / UUID verification token.
    Returns (license_number, token).
    """
    q = (raw_query or "").strip()
    if not q:
        return None, None
    if q.upper().startswith("DTDLMS|"):
        parts = q.split("|")
        lic_num = parts[1].strip() if len(parts) > 1 else None
        tok = parts[2].strip() if len(parts) > 2 else None
        return lic_num, tok
    # Simple UUID check
    if len(q) == 36 and q.count("-") == 4:
        return None, q
    return q, None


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
            or (InspectionMethod.QR_SCAN if params.get("qr_payload") or params.get("token") else InspectionMethod.MANUAL_SEARCH)
        ).upper()
        if method not in (InspectionMethod.QR_SCAN, InspectionMethod.MANUAL_SEARCH):
            method = InspectionMethod.MANUAL_SEARCH

        lic_num, token = _parse_qr_or_query(raw_query)
        lic = None
        if lic_num and token:
            lic = DrivingLicense.objects.select_related("holder", "category").filter(
                Q(license_number__iexact=lic_num) & Q(verification_token=token)
            ).first()
            if not lic:
                lic = DrivingLicense.objects.select_related("holder", "category").filter(
                    license_number__iexact=lic_num
                ).first()
        elif token:
            try:
                lic = DrivingLicense.objects.select_related("holder", "category").filter(
                    verification_token=token
                ).first()
            except Exception:
                lic = None
        elif lic_num:
            lic = DrivingLicense.objects.select_related("holder", "category").filter(
                license_number__iexact=lic_num
            ).first()

        result_status = lic.effective_status if lic else InspectionResult.NOT_FOUND
        lat = params.get("latitude")
        lon = params.get("longitude")

        inspection = InspectionLog.objects.create(
            license=lic,
            searched_query=raw_query[:120],
            officer=request.user,
            inspection_method=method,
            result_status=result_status,
            location_name=params.get("location_name") or "Debre Tabor Checkpoint",
            latitude=Decimal(str(round(float(lat), 6))) if lat not in (None, "", "null") else None,
            longitude=Decimal(str(round(float(lon), 6))) if lon not in (None, "", "null") else None,
            notes=params.get("notes") or "",
        )
        log_audit(
            request=request,
            action="ROADSIDE_LICENSE_VERIFIED",
            resource_type="InspectionLog",
            resource_id=inspection.id,
            description=f"Officer {request.user.username} verified '{raw_query}' via {method} -> {result_status}.",
        )

        if not lic:
            return Response(
                {
                    "found": False,
                    "result_status": InspectionResult.NOT_FOUND,
                    "message": f"No driving license found matching '{raw_query}'.",
                    "inspection_id": inspection.id,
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
