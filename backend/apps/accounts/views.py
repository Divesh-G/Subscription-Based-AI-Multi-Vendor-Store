"""Auth and profile endpoints (docs/ARCHITECTURE.md, REST API > Auth)."""
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.common.permissions import IsAdmin, IsCustomer, IsVendor

from .nepal import PROVINCES
from .serializers import (
    AddressSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
    tokens_for,
)


class RegisterView(generics.CreateAPIView):
    """POST auth/register/ : create a customer or vendor and return a JWT pair."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        body = {"user": UserSerializer(user).data, **tokens_for(user)}
        return Response(body, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    """POST auth/login/ : email + password in, access + refresh + user out."""

    serializer_class = LoginSerializer


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH me/ : the logged-in user's profile."""

    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class AddressListCreateView(generics.ListCreateAPIView):
    """GET/POST me/addresses/ : only the logged-in user's own addresses."""

    serializer_class = AddressSerializer
    pagination_class = None

    def get_queryset(self):
        return self.request.user.addresses.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class LocationsView(APIView):
    """GET locations/ : provinces and their districts, for address forms."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response([{"province": p, "districts": d} for p, d in PROVINCES.items()])


class RoleCheckView(APIView):
    """GET auth/check/<role>/ : returns 200 only for that role. Used to test the guards."""

    def get(self, request):
        return Response({"ok": True, "role": request.user.role})


def role_check(permission_class):
    """Build a RoleCheckView guarded by one permission class."""
    return RoleCheckView.as_view(permission_classes=[permission_class])


admin_check = role_check(IsAdmin)
vendor_check = role_check(IsVendor)
customer_check = role_check(IsCustomer)
