"""URL routes for licenses app (Phases 1–5 complete)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ApplicationViewSet,
    DocumentOCRView,
    DrivingSchoolViewSet,
    HealthCheckView,
    LicenseCategoryViewSet,
    MyLicensesView,
    NotificationLogViewSet,
    RegistrarWalkInView,
    RenewalPenaltyPreviewView,
    SystemSettingView,
)
from .views_phase3 import (
    AttendanceRecordViewSet,
    ExaminationViewSet,
    ExaminersListView,
    SchoolInstructorsListView,
    SchoolReportView,
    TrainingAssignmentViewSet,
    TrainingScheduleViewSet,
)
from .views_phase4 import (
    AdminBackupExportView,
    BankReceiptUploadView,
    ChapaCallbackView,
    ChapaInitializeView,
    ChapaVerifyView,
    DrivingLicenseViewSet,
    IssueLicenseView,
    OfficerReviewView,
    PaymentViewSet,
    ReportsSummaryView,
)
from .views_phase5 import InspectionLogViewSet, VerifyLicenseView

router = DefaultRouter()
router.register(r"categories", LicenseCategoryViewSet, basename="license-categories")
router.register(r"driving-schools", DrivingSchoolViewSet, basename="driving-schools")
router.register(r"applications", ApplicationViewSet, basename="applications")
router.register(r"notifications", NotificationLogViewSet, basename="notifications")
# Phase 3
router.register(r"training/assignments", TrainingAssignmentViewSet, basename="training-assignments")
router.register(r"training/schedules", TrainingScheduleViewSet, basename="training-schedules")
router.register(r"training/attendance", AttendanceRecordViewSet, basename="training-attendance")
router.register(r"exams", ExaminationViewSet, basename="examinations")
# Phase 4
router.register(r"payments", PaymentViewSet, basename="payments")
router.register(r"licenses", DrivingLicenseViewSet, basename="driving-licenses")
# Phase 5
router.register(r"verify/inspections", InspectionLogViewSet, basename="inspection-logs")

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="api-health"),
    path("settings/", SystemSettingView.as_view(), name="system-settings"),
    path("documents/<int:doc_id>/ocr/", DocumentOCRView.as_view(), name="document-ocr"),
    path("registrar/walk-in/", RegistrarWalkInView.as_view(), name="registrar-walkin"),
    path("licenses/my/", MyLicensesView.as_view(), name="my-licenses"),
    path("licenses/renewal-preview/", RenewalPenaltyPreviewView.as_view(), name="renewal-preview"),
    # Phase 3
    path("training/instructors/", SchoolInstructorsListView.as_view(), name="school-instructors"),
    path("training/school-report/", SchoolReportView.as_view(), name="school-report"),
    path("exams/examiners/", ExaminersListView.as_view(), name="examiners-list"),
    # Phase 4
    path("payments/chapa/initialize/", ChapaInitializeView.as_view(), name="chapa-init"),
    path("payments/chapa/verify/", ChapaVerifyView.as_view(), name="chapa-verify"),
    path("payments/chapa/callback/", ChapaCallbackView.as_view(), name="chapa-callback"),
    path("payments/upload-receipt/", BankReceiptUploadView.as_view(), name="upload-receipt"),
    path("applications/<int:app_id>/officer-review/", OfficerReviewView.as_view(), name="officer-review"),
    path("applications/<int:app_id>/issue-license/", IssueLicenseView.as_view(), name="issue-license"),
    path("reports/summary/", ReportsSummaryView.as_view(), name="reports-summary"),
    path("admin/backup/", AdminBackupExportView.as_view(), name="admin-backup"),
    # Phase 5
    path("verify/license/", VerifyLicenseView.as_view(), name="verify-license"),
    path("", include(router.urls)),
]
