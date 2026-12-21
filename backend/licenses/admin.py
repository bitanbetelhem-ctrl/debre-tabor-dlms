from django.contrib import admin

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

admin.site.register(SystemSetting)
admin.site.register(LicenseCategory)
admin.site.register(DrivingSchool)
admin.site.register(Application)
admin.site.register(ApplicationDocument)
admin.site.register(TrainingAssignment)
admin.site.register(TrainingSchedule)
admin.site.register(AttendanceRecord)
admin.site.register(Examination)
admin.site.register(ExamVideoEvidence)
admin.site.register(Payment)
admin.site.register(DrivingLicense)
admin.site.register(InspectionLog)
admin.site.register(NotificationLog)
