"""Serializers for sign-up, the current user and addresses."""
from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.validators import mobile_validator

from .models import Address, User
from .nepal import address_errors

SELF_SIGNUP_ROLES = (User.Role.CUSTOMER, User.Role.VENDOR)


def tokens_for(user):
    """Return a fresh JWT pair for `user`."""
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class UserSerializer(serializers.ModelSerializer):
    """The logged-in user. Email and role cannot be changed through /me/.

    `shop` is filled for vendors so the frontend can route them:
    null = not applied yet, otherwise {status, shop_name, slug, reject_reason}.
    """

    shop = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "name", "phone", "role", "date_joined", "shop"]
        read_only_fields = ["id", "email", "role", "date_joined"]

    def get_shop(self, user):
        shop = getattr(user, "vendor", None) if user.role == User.Role.VENDOR else None
        if shop is None:
            return None
        return {
            "status": shop.status,
            "shop_name": shop.shop_name,
            "slug": shop.slug,
            "reject_reason": shop.reject_reason,
        }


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
    """A delivery address that belongs to the logged-in user. The phone follows the same rule as at checkout."""

    phone = serializers.CharField(max_length=10, required=False, allow_blank=True, validators=[mobile_validator])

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

    def validate(self, attrs):
        province = attrs.get("province", getattr(self.instance, "province", None))
        district = attrs.get("district", getattr(self.instance, "district", None))
        errors = address_errors(province, district)
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
