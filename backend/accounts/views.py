"""Authentication, profile, admin user management, and audit log views."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import AuditLog, UserRole, log_audit
from .permissions import IsSystemAdmin
from .serializers import (
    AdminUserCreateSerializer,
    AuditLogSerializer,
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    RegisterApplicantSerializer,
    UserProfileSerializer,
)

User = get_user_model()


class LoginView(TokenObtainPairView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            user_data = response.data.get("user", {})
            user = User.objects.filter(id=user_data.get("id")).first()
            log_audit(
                request=request,
                actor=user,
                action="USER_LOGIN",
                resource_type="User",
                resource_id=user.id if user else "",
                description=f"User {user.username if user else ''} signed in.",
            )
        return response


class RefreshTokenView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterApplicantSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        refresh["username"] = user.username
        refresh["email"] = user.email
        refresh["role"] = user.role
        refresh["full_name"] = user.full_name

        log_audit(
            request=request,
            actor=user,
            action="APPLICANT_REGISTERED",
            resource_type="User",
            resource_id=user.id,
            description=f"Applicant self-registered: {user.username}.",
        )
        return Response(
            {
                "message": "Account registered successfully.",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserProfileSerializer(user, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        log_audit(
            request=request,
            action="USER_LOGOUT",
            resource_type="User",
            resource_id=request.user.id,
            description=f"User {request.user.username} logged out.",
        )
        return Response({"message": "Logged out successfully."})


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"old_password": "Incorrect current password."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save()
        log_audit(
            request=request,
            action="PASSWORD_CHANGED",
            resource_type="User",
            resource_id=user.id,
            description=f"User {user.username} changed their password.",
        )
        return Response({"message": "Password updated successfully."})


class RolesMetaView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response(
            [{"value": choice.value, "label": choice.label} for choice in UserRole]
        )


class AdminUserViewSet(viewsets.ModelViewSet):
    """System Administrator CRUD across all 9 user roles."""

    permission_classes = [IsSystemAdmin]
    queryset = User.objects.select_related("driving_school").all()

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return AdminUserCreateSerializer
        return UserProfileSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        role = self.request.query_params.get("role")
        is_active = self.request.query_params.get("is_active")
        search = self.request.query_params.get("search")
        if role:
            qs = qs.filter(role=role)
        if is_active in ("true", "false"):
            qs = qs.filter(is_active=(is_active == "true"))
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(national_id__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        user = serializer.save()
        log_audit(
            request=self.request,
            action="ADMIN_USER_CREATED",
            resource_type="User",
            resource_id=user.id,
            description=f"Created user {user.username} with role {user.role}.",
        )

    def perform_update(self, serializer):
        user = serializer.save()
        log_audit(
            request=self.request,
            action="ADMIN_USER_UPDATED",
            resource_type="User",
            resource_id=user.id,
            description=f"Updated user {user.username} (role={user.role}, active={user.is_active}).",
        )

    @action(detail=True, methods=["post"], url_path="toggle-active")
    def toggle_active(self, request, pk=None):
        user = self.get_object()
        if user.id == request.user.id:
            return Response(
                {"detail": "You cannot deactivate your own admin account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        log_audit(
            request=request,
            action="ADMIN_USER_TOGGLED",
            resource_type="User",
            resource_id=user.id,
            description=f"Set user {user.username} is_active={user.is_active}.",
        )
        return Response(UserProfileSerializer(user, context={"request": request}).data)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only audit log feed for System Administrators."""

    permission_classes = [IsSystemAdmin]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("actor").all()

    def get_queryset(self):
        qs = super().get_queryset()
        action_filter = self.request.query_params.get("action")
        role_filter = self.request.query_params.get("role")
        search = self.request.query_params.get("search")
        if action_filter:
            qs = qs.filter(action__icontains=action_filter)
        if role_filter:
            qs = qs.filter(actor_role=role_filter)
        if search:
            qs = qs.filter(
                Q(description__icontains=search)
                | Q(actor__username__icontains=search)
                | Q(resource_type__icontains=search)
            )
        return qs
