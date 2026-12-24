from rest_framework import serializers

from . import services
from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    """A review as shown on C3. Only a short name and district, never contact details."""

    author = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "rating", "text", "author", "is_mine", "created_at", "updated_at"]

    def get_author(self, r):
        return services.reviewer_label(r)

    def get_is_mine(self, r):
        user = self.context.get("request") and self.context["request"].user
        return bool(user and user.is_authenticated and r.user_id == user.pk)


class ReviewWriteSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")


class ReviewEditSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5, required=False)
    text = serializers.CharField(max_length=1000, allow_blank=True, required=False)
