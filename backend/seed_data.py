"""
Idempotent database seed script for Debre Tabor City Transport Office DLMS.

Run with:
    python seed_data.py
"""

import io
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.core.files.base import ContentFile
from django.db import transaction
import qrcode

from accounts.models import AuditLog, EducationLevel, Gender, User, UserRole
from licenses.models import (
    Application,
    ApplicationStatus,
    ApplicationType,
    DrivingLicense,
    DrivingSchool,
    LicenseCategory,
    LicenseStatus,
    NotificationChannel,
    NotificationLog,
    SystemSetting,
)

DEMO_PASSWORD = "Password123!"


def _generate_qr_bytes(payload: str) -> bytes:
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@transaction.atomic
def run_seed():
    print("Seeding Debre Tabor City Transport Office DLMS database...")

    # 1. System Settings
    settings_obj = SystemSetting.get_solo()
    settings_obj.office_name = "Debre Tabor City Transport Office"
    settings_obj.office_address = "Debre Tabor, South Gondar Zone, Amhara Region, Ethiopia"
    settings_obj.contact_phone = "+251-58-441-0100"
    settings_obj.contact_email = "info@debretabor-transport.gov.et"
    settings_obj.late_penalty_grace_days = 30
    settings_obj.late_penalty_flat_fee = Decimal("150.00")
    settings_obj.late_penalty_per_day = Decimal("10.00")
    settings_obj.passing_theory_score = Decimal("74.00")
    settings_obj.passing_practical_score = Decimal("75.00")
    settings_obj.chapa_sandbox_mode = True
    settings_obj.save()

    # 2. License Categories
    categories_data = [
        {
            "code": "AUTO",
            "name": "Automobile (Private Car)",
            "description": "Private passenger vehicles up to 9 seats.",
            "min_age": 18,
            "min_education": EducationLevel.GRADE_8,
            "min_training_hours_theory": 24,
            "min_training_hours_practical": 36,
            "base_fee": Decimal("1200.00"),
            "renewal_fee": Decimal("600.00"),
            "validity_years": 4,
        },
        {
            "code": "MOTO",
            "name": "Motorcycle",
            "description": "Two-wheel and three-wheel (Bajaj) motor vehicles.",
            "min_age": 18,
            "min_education": EducationLevel.GRADE_4,
            "min_training_hours_theory": 16,
            "min_training_hours_practical": 24,
            "base_fee": Decimal("850.00"),
            "renewal_fee": Decimal("400.00"),
            "validity_years": 4,
        },
        {
            "code": "TAXI-1",
            "name": "Taxi / Small Public Transport",
            "description": "Commercial taxi and minibus passenger service up to 12 seats.",
            "min_age": 20,
            "min_education": EducationLevel.GRADE_10,
            "min_training_hours_theory": 30,
            "min_training_hours_practical": 45,
            "base_fee": Decimal("1650.00"),
            "renewal_fee": Decimal("800.00"),
            "validity_years": 4,
        },
        {
            "code": "PUBLIC-1",
            "name": "Public Transport Level 1 (Bus)",
            "description": "Medium and large public passenger buses.",
            "min_age": 24,
            "min_education": EducationLevel.GRADE_10,
            "min_training_hours_theory": 36,
            "min_training_hours_practical": 60,
            "base_fee": Decimal("2400.00"),
            "renewal_fee": Decimal("1100.00"),
            "validity_years": 4,
        },
        {
            "code": "DRY-1",
            "name": "Dry Cargo Truck Level 1",
            "description": "Light and medium commercial freight trucks.",
            "min_age": 21,
            "min_education": EducationLevel.GRADE_10,
            "min_training_hours_theory": 32,
            "min_training_hours_practical": 50,
            "base_fee": Decimal("2100.00"),
            "renewal_fee": Decimal("950.00"),
            "validity_years": 4,
        },
        {
            "code": "SPECIAL",
            "name": "Special Machinery",
            "description": "Heavy construction, agricultural, and specialized mobile machinery.",
            "min_age": 22,
            "min_education": EducationLevel.GRADE_10,
            "min_training_hours_theory": 28,
            "min_training_hours_practical": 48,
            "base_fee": Decimal("2800.00"),
            "renewal_fee": Decimal("1300.00"),
            "validity_years": 4,
        },
    ]

    categories = {}
    for item in categories_data:
        cat, _ = LicenseCategory.objects.update_or_create(code=item["code"], defaults=item)
        categories[item["code"]] = cat

    # 3. Accredited Driving Schools in Debre Tabor
    schools_data = [
        {
            "accreditation_code": "DT-DS-001",
            "name": "Fikr Driving School (ፍቅር አሽከርካሪዎች ማሰልጠኛ ተቋም)",
            "address": "Kebele 02, Near Tewodros Square, Debre Tabor",
            "phone": "+251-58-441-1122",
            "email": "info@fikrdriving.et",
            "max_trainee_capacity": 120,
            "is_accredited": True,
        },
        {
            "accreditation_code": "DT-DS-002",
            "name": "Reja Driving School (ረጃ አሽከርካሪዎች ማሰልጠኛ ተቋም)",
            "address": "Kebele 04, University Road, Debre Tabor",
            "phone": "+251-58-441-3344",
            "email": "info@rejadriving.et",
            "max_trainee_capacity": 90,
            "is_accredited": True,
        },
        {
            "accreditation_code": "DT-DS-003",
            "name": "Alem Driving School (ዓለም አሽከርካሪዎች ማሰልጠኛ ተቋም)",
            "address": "Kebele 01, Main Highway, Debre Tabor",
            "phone": "+251-58-441-5566",
            "email": "info@alemdriving.et",
            "max_trainee_capacity": 100,
            "is_accredited": True,
        },
    ]

    schools = {}
    for item in schools_data:
        school, _ = DrivingSchool.objects.update_or_create(
            accreditation_code=item["accreditation_code"], defaults=item
        )
        schools[item["accreditation_code"]] = school

    primary_school = schools["DT-DS-001"]

    # 4. Demo Users across all 9 roles
    users_data = [
        {
            "username": "applicant",
            "email": "applicant@dt.gov.et",
            "first_name": "Abebe",
            "last_name": "Kebede",
            "role": UserRole.APPLICANT,
            "phone": "+251911000001",
            "national_id": "ET-AMH-DT-100001",
            "date_of_birth": date(1998, 5, 14),
            "gender": Gender.MALE,
            "address": "Kebele 03, Debre Tabor",
            "kebele": "03",
            "education_level": EducationLevel.DEGREE,
            "driving_school": primary_school,
        },
        {
            "username": "registrar",
            "email": "registrar@dt.gov.et",
            "first_name": "Tigist",
            "last_name": "Alemu",
            "role": UserRole.REGISTRAR,
            "phone": "+251911000002",
            "national_id": "ET-AMH-DT-100002",
            "date_of_birth": date(1995, 2, 20),
            "gender": Gender.FEMALE,
            "driving_school": primary_school,
            "license_badge_number": "REG-001",
        },
        {
            "username": "manager",
            "email": "manager@dt.gov.et",
            "first_name": "Dawit",
            "last_name": "Tesfaye",
            "role": UserRole.SCHOOL_MANAGER,
            "phone": "+251911000003",
            "national_id": "ET-AMH-DT-100003",
            "date_of_birth": date(1985, 8, 9),
            "gender": Gender.MALE,
            "driving_school": primary_school,
            "license_badge_number": "MGR-001",
        },
        {
            "username": "instructor",
            "email": "instructor@dt.gov.et",
            "first_name": "Solomon",
            "last_name": "Girma",
            "role": UserRole.INSTRUCTOR,
            "phone": "+251911000004",
            "national_id": "ET-AMH-DT-100004",
            "date_of_birth": date(1988, 11, 3),
            "gender": Gender.MALE,
            "driving_school": primary_school,
            "license_badge_number": "INS-014",
        },
        {
            "username": "examiner",
            "email": "examiner@dt.gov.et",
            "first_name": "Mulugeta",
            "last_name": "Tadesse",
            "role": UserRole.EXAMINER,
            "phone": "+251911000005",
            "national_id": "ET-AMH-DT-100005",
            "date_of_birth": date(1982, 4, 25),
            "gender": Gender.MALE,
            "license_badge_number": "EXM-007",
        },
        {
            "username": "officer",
            "email": "officer@dt.gov.et",
            "first_name": "Rahel",
            "last_name": "Bekele",
            "role": UserRole.LICENSE_OFFICER,
            "phone": "+251911000006",
            "national_id": "ET-AMH-DT-100006",
            "date_of_birth": date(1990, 7, 17),
            "gender": Gender.FEMALE,
            "license_badge_number": "LIC-003",
        },
        {
            "username": "accountant",
            "email": "accountant@dt.gov.et",
            "first_name": "Yonas",
            "last_name": "Mekonnen",
            "role": UserRole.ACCOUNTANT,
            "phone": "+251911000007",
            "national_id": "ET-AMH-DT-100007",
            "date_of_birth": date(1989, 1, 12),
            "gender": Gender.MALE,
            "license_badge_number": "ACC-002",
        },
        {
            "username": "police",
            "email": "police@dt.gov.et",
            "first_name": "Getachew",
            "last_name": "Worku",
            "role": UserRole.TRAFFIC_POLICE,
            "phone": "+251911000008",
            "national_id": "ET-AMH-DT-100008",
            "date_of_birth": date(1986, 9, 30),
            "gender": Gender.MALE,
            "license_badge_number": "TP-DT-119",
        },
        {
            "username": "admin",
            "email": "admin@dt.gov.et",
            "first_name": "System",
            "last_name": "Administrator",
            "role": UserRole.ADMIN,
            "phone": "+251911000009",
            "national_id": "ET-AMH-DT-100009",
            "date_of_birth": date(1984, 3, 1),
            "gender": Gender.MALE,
            "is_staff": True,
            "is_superuser": True,
            "license_badge_number": "ADM-001",
        },
    ]

    users = {}
    for udata in users_data:
        username = udata["username"]
        user, created = User.objects.get_or_create(username=username, defaults=udata)
        if not created:
            for k, v in udata.items():
                setattr(user, k, v)
        user.set_password(DEMO_PASSWORD)
        user.save()
        users[username] = user

    # Link primary school manager
    primary_school.manager = users["manager"]
    primary_school.save(update_fields=["manager"])

    # 5. Seed a second applicant with an EXPIRED license to test renewal penalty calculation
    expired_holder, _ = User.objects.get_or_create(
        username="renewal_demo",
        defaults={
            "email": "renewal@dt.gov.et",
            "first_name": "Meron",
            "last_name": "Desta",
            "role": UserRole.APPLICANT,
            "phone": "+251911000010",
            "national_id": "ET-AMH-DT-100010",
            "date_of_birth": date(1992, 6, 18),
            "gender": Gender.FEMALE,
            "education_level": EducationLevel.DIPLOMA,
            "driving_school": schools["DT-DS-002"],
        },
    )
    expired_holder.set_password(DEMO_PASSWORD)
    expired_holder.save()

    # 6. Seed 1 Active License (for instant Traffic Police QR/lookup verification)
    active_license, created = DrivingLicense.objects.get_or_create(
        license_number="DT-DL-2025-00101",
        defaults={
            "holder": users["applicant"],
            "category": categories["AUTO"],
            "issue_date": date.today() - timedelta(days=300),
            "expiry_date": date.today() + timedelta(days=1160),
            "status": LicenseStatus.ACTIVE,
            "issued_by": users["officer"],
        },
    )
    if created or not active_license.qr_code_image:
        payload = f"DTDLMS|{active_license.license_number}|{active_license.verification_token}"
        active_license.qr_code_image.save(
            f"{active_license.license_number}.png",
            ContentFile(_generate_qr_bytes(payload)),
            save=True,
        )

    # 7. Seed 1 Expired License (95 days overdue -> late penalty ready)
    expired_license, created = DrivingLicense.objects.get_or_create(
        license_number="DT-DL-2021-00042",
        defaults={
            "holder": expired_holder,
            "category": categories["TAXI-1"],
            "issue_date": date.today() - timedelta(days=1555),
            "expiry_date": date.today() - timedelta(days=95),
            "status": LicenseStatus.EXPIRED,
            "issued_by": users["officer"],
        },
    )
    if created or not expired_license.qr_code_image:
        payload = f"DTDLMS|{expired_license.license_number}|{expired_license.verification_token}"
        expired_license.qr_code_image.save(
            f"{expired_license.license_number}.png",
            ContentFile(_generate_qr_bytes(payload)),
            save=True,
        )

    # 8. Seed a sample submitted application for Applicant
    sample_app, _ = Application.objects.get_or_create(
        application_number="DT-APP-2026-00001",
        defaults={
            "applicant": users["applicant"],
            "application_type": ApplicationType.NEW,
            "category": categories["TAXI-1"],
            "driving_school": primary_school,
            "status": ApplicationStatus.SUBMITTED,
        },
    )
    if not sample_app.applicant_slip_qr:
        slip_payload = f"DTSLIP|{sample_app.application_number}|{sample_app.applicant_slip_token}"
        sample_app.applicant_slip_qr.save(
            f"{sample_app.application_number}.png",
            ContentFile(_generate_qr_bytes(slip_payload)),
            save=True,
        )

    # 9. Welcome notification & audit log
    NotificationLog.objects.get_or_create(
        recipient=users["applicant"],
        event_type="SYSTEM_WELCOME",
        defaults={
            "application": sample_app,
            "channel": NotificationChannel.BOTH,
            "subject": "Welcome to Debre Tabor Transport Office DLMS",
            "message": "Your account is active. Application DT-APP-2026-00001 is submitted.",
            "email_sent": True,
            "sms_simulated": True,
            "sms_phone": users["applicant"].phone,
        },
    )

    AuditLog.objects.get_or_create(
        action="SYSTEM_SEEDED",
        resource_type="Database",
        resource_id="init",
        defaults={
            "actor": users["admin"],
            "actor_role": UserRole.ADMIN,
            "description": "Seeded 9 role accounts, 6 license categories, 3 driving schools, and demo records.",
        },
    )

    print("\nSeed complete! Demo credentials (all share password: Password123!):")
    print("-" * 68)
    print(f"{'ROLE':<18} {'USERNAME':<14} {'EMAIL':<24} {'NAME'}")
    print("-" * 68)
    for udata in users_data:
        u = users[udata["username"]]
        print(f"{u.role:<18} {u.username:<14} {u.email:<24} {u.full_name}")
    print(f"{'APPLICANT':<18} {'renewal_demo':<14} {'renewal@dt.gov.et':<24} Meron Desta (Expired License)")
    print("-" * 68)
    print(f"Active License:  {active_license.license_number} (AUTO)")
    print(f"Expired License: {expired_license.license_number} (TAXI-1, 95 days overdue)")
    print(f"Sample App:      {sample_app.application_number}")


if __name__ == "__main__":
    run_seed()
