"""
Phase 3 API views:
- Driving School Manager: assign instructors, approve completion, school summary CSV/JSON report
- Driving Instructor: training schedules, daily attendance & practical skill scores, forward to office
- Examiner & Exam Scheduling: mandatory Pre-Exam Physical Alcohol Test (STRICT HARD BLOCK),
  theory/practical scoring, HTML5 MediaRecorder live practical exam video with GPS & server timestamp.
"""

import csv
import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Avg, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import parsers, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserRole, log_audit
from accounts.permissions import IsExaminer, IsInstructor, IsLicenseOfficer, IsSchoolManager
from accounts.serializers import UserSummarySerializer

from .models import (
    AlcoholTestResult,
    Application,
    ApplicationStatus,
    AttendanceRecord,
    AttendanceStatus,
    ExamOverallResult,
    Examination,
    ExamVideoCaptureSession,
    ExamVideoEvidence,
    SessionType,
    SystemSetting,
    TrainingAssignment,
    TrainingSchedule,
    TrainingStatus,
)
from .serializers import (
    AttendanceRecordSerializer,
    ExaminationSerializer,
    ExamVideoEvidenceSerializer,
    TrainingAssignmentSerializer,
    TrainingScheduleSerializer,
)
from .services import send_notification, sha256_of_file

User = get_user_model()


class SchoolInstructorsListView(APIView):
    """List certified Driving Instructors (scoped to manager's school unless Admin)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role not in (UserRole.SCHOOL_MANAGER, UserRole.REGISTRAR, UserRole.ADMIN):
            return Response({"detail": "Access denied."}, status=403)
        qs = User.objects.filter(role=UserRole.INSTRUCTOR, is_active=True)
        if request.user.role in (UserRole.SCHOOL_MANAGER, UserRole.REGISTRAR) and request.user.driving_school_id:
            qs = qs.filter(driving_school_id=request.user.driving_school_id)
        return Response(UserSummarySerializer(qs, many=True, context={"request": request}).data)


class ExaminersListView(APIView):
    """List active Examiners for License Officers/Admins."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.EXAMINER, UserRole.ADMIN):
            return Response({"detail": "Access denied."}, status=403)
        qs = User.objects.filter(role=UserRole.EXAMINER, is_active=True)
        return Response(UserSummarySerializer(qs, many=True, context={"request": request}).data)


class TrainingAssignmentViewSet(viewsets.ModelViewSet):
    """Manage trainee assignments, instructor assignment, forwarding, and manager completion approval."""

    serializer_class = TrainingAssignmentSerializer

    def get_queryset(self):
        user = self.request.user
        qs = TrainingAssignment.objects.select_related(
            "application",
            "application__applicant",
            "application__category",
            "driving_school",
            "instructor",
        ).prefetch_related("schedules", "attendance_records")

        if user.role == UserRole.APPLICANT:
            qs = qs.filter(application__applicant=user)
        elif user.role in (UserRole.SCHOOL_MANAGER, UserRole.REGISTRAR):
            if user.driving_school_id:
                qs = qs.filter(driving_school_id=user.driving_school_id)
        elif user.role == UserRole.INSTRUCTOR:
            qs = qs.filter(instructor=user)
        elif user.role == UserRole.TRAFFIC_POLICE:
            return TrainingAssignment.objects.none()

        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        data = serializer.data
        # Enrich with application summary fields for convenient dashboard display
        app_map = {a.id: a for a in queryset}
        for item in data:
            obj = app_map.get(item["id"])
            if obj:
                item["application_number"] = obj.application.application_number
                item["application_status"] = obj.application.status
                item["applicant_name"] = obj.application.applicant.full_name
                item["applicant_phone"] = obj.application.applicant.phone
                item["category_code"] = obj.application.category.code
                item["category_name"] = obj.application.category.name
                item["required_theory_hours"] = obj.application.category.min_training_hours_theory
                item["required_practical_hours"] = obj.application.category.min_training_hours_practical
                scores = [
                    float(r.practical_skill_score)
                    for r in obj.attendance_records.all()
                    if r.practical_skill_score is not None
                ]
                item["avg_practical_skill"] = round(sum(scores) / len(scores), 1) if scores else None
        return Response(data)

    @action(detail=True, methods=["post"], url_path="assign-instructor")
    def assign_instructor(self, request, pk=None):
        """Driving School Manager assigns a certified instructor to a trainee."""
        if request.user.role not in (UserRole.SCHOOL_MANAGER, UserRole.ADMIN):
            return Response({"detail": "Only Driving School Managers can assign instructors."}, status=403)
        assignment = self.get_object()
        instructor_id = request.data.get("instructor")
        instructor = User.objects.filter(pk=instructor_id, role=UserRole.INSTRUCTOR, is_active=True).first()
        if not instructor:
            return Response({"instructor": "Valid active Driving Instructor is required."}, status=400)

        with transaction.atomic():
            assignment.instructor = instructor
            assignment.assigned_by = request.user
            if assignment.status == TrainingStatus.PENDING_INSTRUCTOR:
                assignment.status = TrainingStatus.ASSIGNED
            assignment.save()

            app = assignment.application
            if app.status in (ApplicationStatus.DOC_VERIFIED, ApplicationStatus.SUBMITTED):
                app.status = ApplicationStatus.IN_TRAINING
                app.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=assignment.application.applicant,
            event_type="INSTRUCTOR_ASSIGNED",
            subject=f"Instructor Assigned: {assignment.application.application_number}",
            message=(
                f"You have been assigned to Driving Instructor {instructor.full_name} "
                f"({instructor.phone}) at {assignment.driving_school.name}."
            ),
            application=assignment.application,
        )
        send_notification(
            recipient=instructor,
            event_type="TRAINEE_ASSIGNED",
            subject=f"New Trainee Assigned: {assignment.application.application_number}",
            message=(
                f"Trainee {assignment.application.applicant.full_name} "
                f"({assignment.application.category.code}) has been assigned to you."
            ),
            application=assignment.application,
        )
        log_audit(
            request=request,
            action="INSTRUCTOR_ASSIGNED",
            resource_type="TrainingAssignment",
            resource_id=assignment.id,
            description=f"Assigned instructor {instructor.username} to {assignment.application.application_number}.",
        )
        return Response(TrainingAssignmentSerializer(assignment, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="forward-to-office")
    def forward_to_office(self, request, pk=None):
        """Instructor forwards completed trainee for Manager approval / Transport Office exam."""
        if request.user.role not in (UserRole.INSTRUCTOR, UserRole.SCHOOL_MANAGER, UserRole.ADMIN):
            return Response({"detail": "Only Instructors can forward completed trainees."}, status=403)
        assignment = self.get_object()
        if request.user.role == UserRole.INSTRUCTOR and assignment.instructor_id != request.user.id:
            return Response({"detail": "You can only forward your own assigned trainees."}, status=403)

        notes = request.data.get("notes", "")
        with transaction.atomic():
            assignment.status = TrainingStatus.FORWARDED_TO_OFFICE
            assignment.instructor_notes = notes or assignment.instructor_notes
            assignment.instructor_forwarded_at = timezone.now()
            assignment.save()

            app = assignment.application
            app.status = ApplicationStatus.TRAINING_COMPLETED
            app.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=assignment.application.applicant,
            event_type="TRAINING_FORWARDED",
            subject=f"Training Completed & Forwarded: {assignment.application.application_number}",
            message=(
                f"Your instructor marked your training complete "
                f"({assignment.theory_hours_completed}h theory, {assignment.practical_hours_completed}h practical) "
                f"and forwarded your file for Driving School Manager sign-off."
            ),
            application=assignment.application,
        )
        log_audit(
            request=request,
            action="TRAINEE_FORWARDED_TO_OFFICE",
            resource_type="TrainingAssignment",
            resource_id=assignment.id,
            description=f"Forwarded {assignment.application.application_number} to Transport Office.",
        )
        return Response(TrainingAssignmentSerializer(assignment, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="approve-completion")
    def approve_completion(self, request, pk=None):
        """Driving School Manager approves official training completion -> sends to License Officer."""
        if request.user.role not in (UserRole.SCHOOL_MANAGER, UserRole.ADMIN):
            return Response(
                {"detail": "Only Driving School Managers can approve official training completion."},
                status=403,
            )
        assignment = self.get_object()
        notes = request.data.get("notes", "Official training completion verified and approved.")
        with transaction.atomic():
            assignment.status = TrainingStatus.APPROVED_COMPLETED
            assignment.manager_approved_by = request.user
            assignment.manager_approved_at = timezone.now()
            assignment.manager_approval_notes = notes
            assignment.save()

            app = assignment.application
            app.status = ApplicationStatus.UNDER_REVIEW
            app.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=assignment.application.applicant,
            event_type="TRAINING_APPROVED",
            subject=f"Training Completion Approved: {assignment.application.application_number}",
            message=(
                f"{assignment.driving_school.name} has officially approved your training completion. "
                f"Your application is now under License Officer review at Debre Tabor City Transport Office."
            ),
            application=assignment.application,
        )
        log_audit(
            request=request,
            action="TRAINING_COMPLETION_APPROVED",
            resource_type="TrainingAssignment",
            resource_id=assignment.id,
            description=f"Manager approved training completion for {assignment.application.application_number}.",
        )
        return Response(TrainingAssignmentSerializer(assignment, context={"request": request}).data)


class TrainingScheduleViewSet(viewsets.ModelViewSet):
    """Theoretical & practical training schedules created by Driving Instructors."""

    serializer_class = TrainingScheduleSerializer

    def get_queryset(self):
        user = self.request.user
        qs = TrainingSchedule.objects.select_related(
            "assignment", "assignment__application", "assignment__application__applicant", "instructor"
        )
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(assignment__application__applicant=user)
        elif user.role == UserRole.INSTRUCTOR:
            qs = qs.filter(Q(instructor=user) | Q(assignment__instructor=user))
        elif user.role == UserRole.SCHOOL_MANAGER and user.driving_school_id:
            qs = qs.filter(assignment__driving_school_id=user.driving_school_id)
        return qs

    def perform_create(self, serializer):
        assignment = serializer.validated_data["assignment"]
        if self.request.user.role == UserRole.INSTRUCTOR and assignment.instructor_id not in (None, self.request.user.id):
            raise PermissionError("You are not the assigned instructor for this trainee.")
        schedule = serializer.save(instructor=self.request.user)
        if assignment.status == TrainingStatus.ASSIGNED:
            assignment.status = TrainingStatus.IN_PROGRESS
            assignment.save(update_fields=["status"])
        send_notification(
            recipient=assignment.application.applicant,
            event_type="TRAINING_SCHEDULED",
            subject=f"New {schedule.get_session_type_display()}: {schedule.title}",
            message=(
                f"Scheduled for {schedule.scheduled_date} from {schedule.start_time} to {schedule.end_time} "
                f"at {schedule.location}."
            ),
            application=assignment.application,
        )


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    """Daily lesson attendance and practical driving skill progress logged by Instructors."""

    serializer_class = AttendanceRecordSerializer

    def get_queryset(self):
        user = self.request.user
        qs = AttendanceRecord.objects.select_related(
            "assignment", "assignment__application", "recorded_by"
        )
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(assignment__application__applicant=user)
        elif user.role == UserRole.INSTRUCTOR:
            qs = qs.filter(assignment__instructor=user)
        elif user.role == UserRole.SCHOOL_MANAGER and user.driving_school_id:
            qs = qs.filter(assignment__driving_school_id=user.driving_school_id)
        return qs

    def create(self, request, *args, **kwargs):
        if request.user.role not in (UserRole.INSTRUCTOR, UserRole.SCHOOL_MANAGER, UserRole.ADMIN):
            return Response({"detail": "Only Instructors can record attendance."}, status=403)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save(recorded_by=request.user)

        # Recompute cumulative completed hours on TrainingAssignment
        assignment = record.assignment
        totals = assignment.attendance_records.filter(status=AttendanceStatus.PRESENT)
        theory_hrs = totals.filter(session_type=SessionType.THEORY).aggregate(s=Sum("hours_logged"))["s"] or Decimal("0.00")
        practical_hrs = totals.filter(session_type=SessionType.PRACTICAL).aggregate(s=Sum("hours_logged"))["s"] or Decimal("0.00")
        assignment.theory_hours_completed = theory_hrs
        assignment.practical_hours_completed = practical_hrs
        if assignment.status == TrainingStatus.ASSIGNED:
            assignment.status = TrainingStatus.IN_PROGRESS
        assignment.save(update_fields=["theory_hours_completed", "practical_hours_completed", "status", "updated_at"])

        return Response(AttendanceRecordSerializer(record, context={"request": request}).data, status=201)


class SchoolReportView(APIView):
    """Summary metrics & CSV export for Driving School Managers."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role not in (UserRole.SCHOOL_MANAGER, UserRole.ADMIN):
            return Response({"detail": "Access denied."}, status=403)
        qs = TrainingAssignment.objects.select_related(
            "application", "application__applicant", "application__category", "instructor", "driving_school"
        )
        if request.user.role == UserRole.SCHOOL_MANAGER and request.user.driving_school_id:
            qs = qs.filter(driving_school_id=request.user.driving_school_id)

        if request.query_params.get("export") == "csv":
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="driving_school_report.csv"'
            writer = csv.writer(response)
            writer.writerow([
                "Application #", "Trainee Name", "Category", "Instructor",
                "Status", "Theory Hours", "Practical Hours", "Approved At",
            ])
            for a in qs:
                writer.writerow([
                    a.application.application_number,
                    a.application.applicant.full_name,
                    a.application.category.code,
                    a.instructor.full_name if a.instructor else "Unassigned",
                    a.get_status_display(),
                    a.theory_hours_completed,
                    a.practical_hours_completed,
                    a.manager_approved_at.isoformat() if a.manager_approved_at else "",
                ])
            return response

        summary = {
            "total_trainees": qs.count(),
            "pending_instructor": qs.filter(status=TrainingStatus.PENDING_INSTRUCTOR).count(),
            "assigned": qs.filter(status=TrainingStatus.ASSIGNED).count(),
            "in_progress": qs.filter(status=TrainingStatus.IN_PROGRESS).count(),
            "forwarded_to_office": qs.filter(status=TrainingStatus.FORWARDED_TO_OFFICE).count(),
            "approved_completed": qs.filter(status=TrainingStatus.APPROVED_COMPLETED).count(),
            "avg_theory_hours": round(float(qs.aggregate(v=Avg("theory_hours_completed"))["v"] or 0), 1),
            "avg_practical_hours": round(float(qs.aggregate(v=Avg("practical_hours_completed"))["v"] or 0), 1),
        }
        return Response(summary)


class ExaminationViewSet(viewsets.ModelViewSet):
    """
    Examiner & License Officer examination management.
    Enforces STRICT PRE-EXAM ALCOHOL TEST gate before practical road test scoring or video upload.
    """

    serializer_class = ExaminationSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Examination.objects.select_related(
            "application",
            "application__applicant",
            "application__category",
            "examiner",
            "alcohol_tested_by",
        ).prefetch_related("video_evidence")
        if user.role == UserRole.APPLICANT:
            qs = qs.filter(application__applicant=user)
        elif user.role == UserRole.EXAMINER:
            qs = qs.filter(Q(examiner=user) | Q(examiner__isnull=True))
        elif user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Examination.objects.none()
        return qs

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        data = self.get_serializer(queryset, many=True).data
        exam_map = {e.id: e for e in queryset}
        cfg = SystemSetting.get_solo()
        for item in data:
            obj = exam_map.get(item["id"])
            if obj:
                item["application_number"] = obj.application.application_number
                item["applicant_name"] = obj.application.applicant.full_name
                item["applicant_phone"] = obj.application.applicant.phone
                item["applicant_national_id"] = obj.application.applicant.national_id
                item["category_code"] = obj.application.category.code
                item["category_name"] = obj.application.category.name
                item["passing_theory_score"] = str(cfg.passing_theory_score)
                item["passing_practical_score"] = str(cfg.passing_practical_score)
        return Response(data)

    @action(detail=False, methods=["post"], url_path="schedule")
    def schedule_exam(self, request):
        """License Officer / Admin schedules official theoretical & practical exam."""
        if request.user.role not in (UserRole.LICENSE_OFFICER, UserRole.ADMIN):
            return Response({"detail": "Only License Officers can schedule official exams."}, status=403)
        app_id = request.data.get("application")
        application = Application.objects.filter(pk=app_id).first()
        if not application:
            return Response({"application": "Application not found."}, status=404)

        examiner_id = request.data.get("examiner")
        examiner = User.objects.filter(pk=examiner_id, role=UserRole.EXAMINER).first() if examiner_id else None
        theory_dt = parse_datetime(request.data.get("theory_exam_date") or "") if request.data.get("theory_exam_date") else None
        practical_dt = parse_datetime(request.data.get("practical_exam_date") or "") if request.data.get("practical_exam_date") else None

        exam = Examination.objects.create(
            application=application,
            scheduled_by=request.user,
            examiner=examiner,
            theory_exam_date=theory_dt,
            theory_venue=request.data.get("theory_venue") or "Debre Tabor Transport Office Exam Hall",
            practical_exam_date=practical_dt,
            practical_venue=request.data.get("practical_venue") or "Debre Tabor Practical Testing Ground",
        )
        application.status = ApplicationStatus.EXAM_SCHEDULED
        application.save(update_fields=["status", "updated_at"])

        send_notification(
            recipient=application.applicant,
            event_type="EXAM_SCHEDULED",
            subject=f"Exam Scheduled: {application.application_number}",
            message=(
                f"Your driving license exam has been scheduled. "
                f"Theory: {exam.theory_exam_date or 'TBD'} at {exam.theory_venue}. "
                f"Practical: {exam.practical_exam_date or 'TBD'} at {exam.practical_venue}. "
                f"Note: Mandatory Pre-Exam Alcohol Test will be conducted before the practical road test."
            ),
            application=application,
        )
        log_audit(
            request=request,
            action="EXAM_SCHEDULED",
            resource_type="Examination",
            resource_id=exam.id,
            description=f"Scheduled exam for {application.application_number}.",
        )
        return Response(ExaminationSerializer(exam, context={"request": request}).data, status=201)

    @action(detail=True, methods=["post"], url_path="alcohol-test")
    def record_alcohol_test(self, request, pk=None):
        """
        Record mandatory Pre-Exam Physical Alcohol Test result (PASS/Negative vs FAIL/Positive).
        STRICT BUSINESS RULE: FAIL automatically blocks the candidate from the practical road test.
        """
        if request.user.role not in (UserRole.EXAMINER, UserRole.ADMIN):
            return Response({"detail": "Only Examiners can record the alcohol test."}, status=403)
        exam = self.get_object()
        result = str(request.data.get("alcohol_test_result", "")).upper()
        if result not in (AlcoholTestResult.PASS, AlcoholTestResult.FAIL):
            return Response(
                {"alcohol_test_result": "Must be 'PASS' (Negative) or 'FAIL' (Positive)."},
                status=400,
            )

        bac = request.data.get("alcohol_bac_level")
        notes = request.data.get("alcohol_notes", "")

        if result == AlcoholTestResult.FAIL and exam.practical_score is not None:
            exam.practical_score = None

        exam.alcohol_test_result = result
        exam.alcohol_bac_level = Decimal(str(bac)) if bac not in (None, "") else (Decimal("0.000") if result == "PASS" else Decimal("0.080"))
        exam.alcohol_tested_at = timezone.now()
        exam.alcohol_tested_by = request.user
        exam.alcohol_notes = notes
        exam.examiner = exam.examiner or request.user

        if result == AlcoholTestResult.FAIL:
            exam.is_blocked_by_alcohol = True
            exam.overall_result = ExamOverallResult.BLOCKED_ALCOHOL
            exam.save()
            exam.application.status = ApplicationStatus.ALCOHOL_BLOCKED
            exam.application.save(update_fields=["status", "updated_at"])
            send_notification(
                recipient=exam.application.applicant,
                event_type="ALCOHOL_TEST_BLOCKED",
                subject=f"URGENT: Exam Blocked — Positive Alcohol Test ({exam.application.application_number})",
                message=(
                    f"You failed the mandatory Pre-Exam Physical Alcohol Test (BAC: {exam.alcohol_bac_level}). "
                    f"You are STRICTLY BLOCKED from taking the practical road test. Contact the Transport Office."
                ),
                application=exam.application,
            )
            log_audit(
                request=request,
                action="ALCOHOL_TEST_FAILED_BLOCKED",
                resource_type="Examination",
                resource_id=exam.id,
                description=f"STRICT BLOCK: Candidate {exam.application.application_number} failed alcohol test (BAC={exam.alcohol_bac_level}).",
            )
        else:
            exam.is_blocked_by_alcohol = False
            if exam.overall_result == ExamOverallResult.BLOCKED_ALCOHOL:
                exam.overall_result = ExamOverallResult.PENDING
            exam.save()
            log_audit(
                request=request,
                action="ALCOHOL_TEST_PASSED",
                resource_type="Examination",
                resource_id=exam.id,
                description=f"Candidate {exam.application.application_number} passed alcohol test (BAC={exam.alcohol_bac_level}).",
            )

        return Response(ExaminationSerializer(exam, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="score")
    def record_scores(self, request, pk=None):
        """Record theoretical and practical exam scores with strict alcohol-test enforcement."""
        if request.user.role not in (UserRole.EXAMINER, UserRole.ADMIN):
            return Response({"detail": "Only Examiners can score exams."}, status=403)
        exam = self.get_object()
        theory_score = request.data.get("theory_score")
        practical_score = request.data.get("practical_score")
        remarks = request.data.get("examiner_remarks", "")

        # STRICT BUSINESS RULE enforcement before assigning practical score
        if practical_score not in (None, ""):
            if exam.alcohol_test_result == AlcoholTestResult.FAIL or exam.is_blocked_by_alcohol:
                log_audit(
                    request=request,
                    action="ALCOHOL_BLOCK_ENFORCED",
                    resource_type="Examination",
                    resource_id=exam.id,
                    description=f"Blocked attempt to enter practical score for alcohol-failed candidate {exam.application.application_number}.",
                )
                return Response(
                    {
                        "detail": (
                            "STRICT BUSINESS RULE BLOCK: Candidate FAILED (Positive) the mandatory "
                            "Pre-Exam Physical Alcohol Test and cannot take or be scored on the practical road test."
                        ),
                        "code": "ALCOHOL_BLOCKED",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if exam.alcohol_test_result != AlcoholTestResult.PASS:
                return Response(
                    {
                        "detail": (
                            "Mandatory Pre-Exam Physical Alcohol Test must be recorded as PASS (Negative) "
                            "before entering a practical road test score."
                        ),
                        "code": "ALCOHOL_TEST_REQUIRED",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if theory_score not in (None, ""):
            exam.theory_score = Decimal(str(theory_score))
        if practical_score not in (None, ""):
            exam.practical_score = Decimal(str(practical_score))
        exam.examiner_remarks = remarks or exam.examiner_remarks
        exam.examiner = exam.examiner or request.user
        exam.scored_at = timezone.now()

        try:
            exam.save()
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=400)

        app = exam.application
        if exam.overall_result == ExamOverallResult.PASSED:
            app.status = ApplicationStatus.EXAM_PASSED
            app.save(update_fields=["status", "updated_at"])
            send_notification(
                recipient=app.applicant,
                event_type="EXAM_PASSED",
                subject=f"Congratulations! Exam Passed ({app.application_number})",
                message=(
                    f"You passed your driving examination! Theory: {exam.theory_score}%, "
                    f"Practical: {exam.practical_score}%. Your application is ready for final license issuance."
                ),
                application=app,
            )
        elif exam.overall_result == ExamOverallResult.FAILED:
            app.status = ApplicationStatus.EXAM_FAILED
            app.save(update_fields=["status", "updated_at"])
            send_notification(
                recipient=app.applicant,
                event_type="EXAM_FAILED",
                subject=f"Exam Result Notification ({app.application_number})",
                message=(
                    f"Exam scores recorded — Theory: {exam.theory_score}%, Practical: {exam.practical_score}%. "
                    f"Result: Did not meet passing threshold. Please contact the Transport Office for re-exam scheduling."
                ),
                application=app,
            )

        log_audit(
            request=request,
            action="EXAM_SCORED",
            resource_type="Examination",
            resource_id=exam.id,
            description=f"Scored {app.application_number}: theory={exam.theory_score}, practical={exam.practical_score}, result={exam.overall_result}.",
        )
        return Response(ExaminationSerializer(exam, context={"request": request}).data)

    LIVE_UPLOAD_MAX_BUFFER_SECONDS = 120

    @action(detail=True, methods=["post"], url_path="start-capture-session")
    def start_capture_session(self, request, pk=None):
        """
        Issue a single-use server capture_session_token and server_started_at
        timestamp right when the examiner begins live MediaRecorder capture.
        """
        if request.user.role not in (UserRole.EXAMINER, UserRole.ADMIN):
            return Response(
                {"detail": "Only Examiners can start live practical exam recording sessions."},
                status=status.HTTP_403_FORBIDDEN,
            )
        exam = self.get_object()

        if exam.alcohol_test_result == AlcoholTestResult.FAIL or exam.is_blocked_by_alcohol:
            return Response(
                {
                    "detail": (
                        "Candidate is BLOCKED due to Positive Alcohol Test. "
                        "Live practical road test recording cannot be started."
                    ),
                    "code": "ALCOHOL_BLOCKED",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        lat = request.data.get("latitude")
        lon = request.data.get("longitude")
        try:
            parsed_lat = Decimal(str(round(float(lat), 6))) if lat not in (None, "", "null") else None
            parsed_lon = Decimal(str(round(float(lon), 6))) if lon not in (None, "", "null") else None
        except (ValueError, TypeError):
            parsed_lat = None
            parsed_lon = None

        session = ExamVideoCaptureSession.objects.create(
            examination=exam,
            examiner=request.user,
            initial_latitude=parsed_lat,
            initial_longitude=parsed_lon,
        )
        log_audit(
            request=request,
            action="EXAM_CAPTURE_SESSION_STARTED",
            resource_type="ExamVideoCaptureSession",
            resource_id=session.id,
            description=(
                f"Issued live capture session {session.token} for "
                f"{exam.application.application_number} at {session.server_started_at.isoformat()}."
            ),
        )
        return Response(
            {
                "capture_session_token": str(session.token),
                "server_started_at": session.server_started_at.isoformat(),
                "max_buffer_seconds": self.LIVE_UPLOAD_MAX_BUFFER_SECONDS,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="upload-video",
        parser_classes=[parsers.MultiPartParser, parsers.FormParser],
    )
    def upload_video(self, request, pk=None):
        """
        Accept ONLY live MediaRecorder practical exam video backed by a valid,
        single-use server capture_session_token within the strict live-transmission
        window (recording duration + max 120s buffer). Rejects pre-recorded,
        delayed, or replayed uploads with HTTP 400.
        """
        if request.user.role not in (UserRole.EXAMINER, UserRole.ADMIN):
            return Response({"detail": "Only Examiners can upload practical exam video evidence."}, status=403)
        exam = self.get_object()

        if exam.alcohol_test_result == AlcoholTestResult.FAIL or exam.is_blocked_by_alcohol:
            return Response(
                {
                    "detail": "Candidate is BLOCKED due to Positive Alcohol Test. Practical road test video cannot be attached.",
                    "code": "ALCOHOL_BLOCKED",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # 1. Require valid single-use capture_session_token
        raw_token = str(request.data.get("capture_session_token") or "").strip()
        if not raw_token:
            log_audit(
                request=request,
                action="PRE_RECORDED_VIDEO_REJECTED",
                resource_type="Examination",
                resource_id=exam.id,
                description=f"Rejected video upload for {exam.application.application_number}: missing capture_session_token.",
            )
            return Response(
                {
                    "detail": "Anti-fraud violation: missing live capture_session_token. Pre-recorded or gallery uploads are strictly prohibited.",
                    "code": "PRE_RECORDED_VIDEO_REJECTED",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            session_uuid = uuid.UUID(raw_token)
        except ValueError:
            return Response(
                {
                    "detail": "Anti-fraud violation: malformed capture_session_token.",
                    "code": "PRE_RECORDED_VIDEO_REJECTED",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 2. Require active live GPS coordinates
        lat_raw = request.data.get("latitude")
        lon_raw = request.data.get("longitude")
        if lat_raw in (None, "", "null") or lon_raw in (None, "", "null"):
            return Response(
                {
                    "detail": "Live GPS coordinates (latitude and longitude) are required for practical exam video evidence.",
                    "code": "GPS_REQUIRED",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            latitude = Decimal(str(round(float(lat_raw), 6)))
            longitude = Decimal(str(round(float(lon_raw), 6)))
        except (ValueError, TypeError):
            return Response(
                {
                    "detail": "Invalid GPS coordinates provided.",
                    "code": "GPS_REQUIRED",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 3. Validate video file & claimed duration
        video_file = request.FILES.get("video_file")
        if not video_file or video_file.size == 0:
            return Response({"video_file": "No live video stream provided."}, status=400)

        try:
            duration_seconds = float(request.data.get("duration_seconds") or 0)
        except (ValueError, TypeError):
            duration_seconds = 0.0
        if duration_seconds < 0:
            duration_seconds = 0.0

        acc = request.data.get("gps_accuracy_meters")
        captured_at_raw = request.data.get("captured_at")
        server_now = timezone.now()

        with transaction.atomic():
            session = (
                ExamVideoCaptureSession.objects.select_for_update()
                .filter(token=session_uuid, examination=exam)
                .first()
            )
            if not session:
                log_audit(
                    request=request,
                    action="PRE_RECORDED_VIDEO_REJECTED",
                    resource_type="Examination",
                    resource_id=exam.id,
                    description=f"Rejected unknown capture_session_token {raw_token} for {exam.application.application_number}.",
                )
                return Response(
                    {
                        "detail": "Invalid or unrecognized live capture_session_token for this examination.",
                        "code": "PRE_RECORDED_VIDEO_REJECTED",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if session.is_used:
                log_audit(
                    request=request,
                    action="PRE_RECORDED_VIDEO_REJECTED",
                    resource_type="ExamVideoCaptureSession",
                    resource_id=session.id,
                    description=f"Blocked replay attack: capture_session_token {raw_token} was already used.",
                )
                return Response(
                    {
                        "detail": "Replay rejected: this single-use capture_session_token has already been used.",
                        "code": "PRE_RECORDED_VIDEO_REJECTED",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # 4. Strict live-transmission elapsed-time check
            elapsed_seconds = (server_now - session.server_started_at).total_seconds()
            too_late = elapsed_seconds > (duration_seconds + self.LIVE_UPLOAD_MAX_BUFFER_SECONDS)
            too_short = duration_seconds > (elapsed_seconds + 10.0)

            if elapsed_seconds < 0 or too_late or too_short:
                reason = (
                    f"Delayed upload exceeded live buffer ({elapsed_seconds:.1f}s elapsed vs "
                    f"{duration_seconds:.1f}s duration + {self.LIVE_UPLOAD_MAX_BUFFER_SECONDS}s buffer)."
                    if too_late
                    else f"Claimed duration ({duration_seconds:.1f}s) exceeds real server elapsed time ({elapsed_seconds:.1f}s)."
                )
                log_audit(
                    request=request,
                    action="PRE_RECORDED_VIDEO_REJECTED",
                    resource_type="ExamVideoCaptureSession",
                    resource_id=session.id,
                    description=f"Rejected {exam.application.application_number}: {reason}",
                )
                return Response(
                    {
                        "detail": f"Pre-recorded or delayed video rejected. {reason}",
                        "code": "PRE_RECORDED_VIDEO_REJECTED",
                        "elapsed_seconds": round(elapsed_seconds, 2),
                        "duration_seconds": round(duration_seconds, 2),
                        "max_buffer_seconds": self.LIVE_UPLOAD_MAX_BUFFER_SECONDS,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Mark single-use session consumed atomically
            session.is_used = True
            session.used_at = server_now
            session.save(update_fields=["is_used", "used_at"])

            sha_hash = sha256_of_file(video_file)
            evidence = ExamVideoEvidence.objects.create(
                examination=exam,
                capture_session=session,
                video_file=video_file,
                duration_seconds=int(round(duration_seconds)),
                elapsed_seconds=round(elapsed_seconds, 2),
                server_started_at=session.server_started_at,
                latitude=latitude,
                longitude=longitude,
                gps_accuracy_meters=float(acc) if acc not in (None, "", "null") else None,
                captured_at=parse_datetime(captured_at_raw) if captured_at_raw else server_now,
                recorded_by=request.user,
                sha256_hash=sha_hash,
                notes=request.data.get("notes", ""),
            )

        log_audit(
            request=request,
            action="EXAM_VIDEO_UPLOADED",
            resource_type="ExamVideoEvidence",
            resource_id=evidence.id,
            description=(
                f"Verified live video for {exam.application.application_number} "
                f"(session={str(session.token)[:8]}..., elapsed={elapsed_seconds:.1f}s, "
                f"duration={duration_seconds:.1f}s, GPS={latitude},{longitude}, SHA256={sha_hash[:12]}...)."
            ),
        )
        return Response(ExamVideoEvidenceSerializer(evidence, context={"request": request}).data, status=201)
