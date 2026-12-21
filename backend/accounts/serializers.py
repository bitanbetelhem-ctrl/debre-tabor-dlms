"""Serializers for authentication, user management, and audit logs."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import AuditLog, UserRole

User = get_user_model()


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    driving_school_name = serializers.CharField(
        source="driving_school.name", read_only=True, default=None
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone",
            "driving_school",
            "driving_school_name",
            "license_badge_number",
            "photo",
            "is_active",
        ]


class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    age = serializers.ReadOnlyField()
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    driving_school_name = serializers.CharField(
        source="driving_school.name", read_only=True, default=None
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "role_display",
            "phone",
            "national_id",
            "date_of_birth",
            "age",
            "gender",
            "address",
            "kebele",
            "education_level",
            "photo",
            "driving_school",
            "driving_school_name",
            "license_badge_number",
            "is_active",
            "last_login",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "username",
            "role",
            "is_active",
            "last_login",
            "created_at",
            "updated_at",
        ]


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Allow login with either username or email, and embed role metadata in JWT."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["email"] = user.email
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        identifier = attrs.get(self.username_field, "").strip()
        if identifier and "@" in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                attrs[self.username_field] = matched_user.username
        data = super().validate(attrs)
        data["user"] = UserProfileSerializer(self.user, context=self.context).data
        return data


class RegisterApplicantSerializer(serializers.ModelSerializer):
    """Public self-registration — always assigns APPLICANT role."""

    password = serializers.CharField(write_only=True, min_length=6)
    password_confirm = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "national_id",
            "date_of_birth",
            "gender",
            "address",
            "kebele",
            "education_level",
            "password",
            "password_confirm",
        ]

    def validate_national_id(self, value):
        if value == "":
            return None
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        user = User(**validated_data, role=UserRole.APPLICANT)
        user.set_password(password)
        user.save()
        return user


class AdminUserCreateSerializer(serializers.ModelSerializer):
    """Admin serializer to create/manage accounts across all 9 roles."""

    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "national_id",
            "date_of_birth",
            "gender",
            "address",
            "kebele",
            "education_level",
            "driving_school",
            "license_badge_number",
            "is_active",
            "password",
        ]

    def validate_national_id(self, value):
        if value == "":
            return None
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None) or "ChangeMe123!"
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", read_only=True, default="system")
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_username",
            "actor_name",
            "actor_role",
            "action",
            "resource_type",
            "resource_id",
            "description",
            "ip_address",
            "metadata",
            "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.full_name if obj.actor else "System"
