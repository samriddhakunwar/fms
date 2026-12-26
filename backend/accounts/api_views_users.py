from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from fms.actor import admin_of
from fms.search import PrefixSearchFilter

from .models import User
from .permissions import IsAdmin, IsManager
from .serializers import (
    AdminAccountSerializer,
    ManagerAccountSerializer,
    ManagerProfileSerializer,
    UserSerializer,
)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Every login account, read-only. Accounts are created and changed through
    /admins/, /managers/ and /staff/ so each one lands in the right table.
    """

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]
    filter_backends = [PrefixSearchFilter]
    search_fields = ["username", "first_name", "last_name", "email", "role"]

    def get_queryset(self):
        queryset = super().get_queryset()
        role = self.request.query_params.get("role")
        if role:
            queryset = queryset.filter(role=role.upper())
        return queryset


class RoleAccountViewSet(viewsets.ModelViewSet):
    role_value: str = ""
    profile_attr: str = ""
    permission_classes = [IsAdmin]
    filter_backends = [PrefixSearchFilter]
    search_fields = ["username", "first_name", "last_name", "email"]

    def get_queryset(self):
        return User.objects.filter(role=self.role_value).select_related(
            self.profile_attr
        )


class AdminAccountViewSet(RoleAccountViewSet):
    """
    Admin accounts (`user` + `admin`), read-only: Admins cannot create, edit
    or delete Admin accounts through the API.
    """

    role_value = User.Role.ADMIN
    profile_attr = "admin_profile"
    serializer_class = AdminAccountSerializer
    http_method_names = ["get", "head", "options"]


class ManagerAccountViewSet(RoleAccountViewSet):
    """Manager accounts (`user` + `manager`)."""

    role_value = User.Role.MANAGER
    profile_attr = "manager_profile"
    serializer_class = ManagerAccountSerializer

    def get_queryset(self):
        return super().get_queryset().select_related("manager_profile__created_by_admin__user")

    def perform_create(self, serializer):
        user = serializer.save()
        profile = user.manager_profile  # created by the post_save signal
        profile.created_by_admin = admin_of(self.request.user)
        profile.save(update_fields=["created_by_admin"])

    @action(detail=False, methods=["get"], permission_classes=[IsManager])
    def me(self, request):
        """The logged-in Manager's own profile; never looked up by an id."""
        return Response(ManagerProfileSerializer(request.user).data)
