"""Serializers for sign-up, the current user and addresses."""
from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Address, User

SELF_SIGNUP_ROLES = (User.Role.CUSTOMER, User.Role.VENDOR)


def tokens_for(user):
    """Return a fresh JWT pair for `user`."""
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class UserSerializer(serializers.ModelSerializer):
    """The logged-in user. Email and role cannot be changed through /me/."""

    class Meta:
        model = User
        fields = ["id", "email", "name", "phone", "role", "date_joined"]
        read_only_fields = ["id", "email", "role", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    """Sign-up for customers and vendors. Admin can never be chosen here."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    role = serializers.ChoiceField(choices=SELF_SIGNUP_ROLES, default=User.Role.CUSTOMER)

    class Meta:
        model = User
        fields = ["email", "password", "name", "phone", "role"]

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        candidate = User(email=attrs["email"], name=attrs.get("name", ""))
        password_validation.validate_password(attrs["password"], candidate)
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(TokenObtainPairSerializer):
    """Email + password login. Adds the user (with role) to the token response."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class AddressSerializer(serializers.ModelSerializer):
    """A delivery address that belongs to the logged-in user."""

    class Meta:
        model = Address
        fields = [
            "id", "label", "recipient_name", "phone", "province", "district",
            "municipality", "ward", "landmark", "is_default", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_ward(self, value):
        if not 1 <= value <= 35:
            raise serializers.ValidationError("Ward must be between 1 and 35.")
        return value
