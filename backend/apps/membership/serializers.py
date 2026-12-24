from rest_framework import serializers

from .models import PlusPlan


class PlanSerializer(serializers.ModelSerializer):
    """A plan on C8. `per_month` lets the page say how much a yearly plan saves."""

    per_month = serializers.SerializerMethodField()

    class Meta:
        model = PlusPlan
        fields = ["id", "code", "name", "price", "period_days", "trial_days", "per_month"]

    def get_per_month(self, p):
        """price / period_days * 30, rounded to whole rupees."""
        return f"{p.price / p.period_days * 30:.0f}" if p.period_days else None


class AdminPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlusPlan
        fields = ["id", "code", "name", "price", "period_days", "trial_days", "is_active", "sort"]
        read_only_fields = ["id", "code"]
        extra_kwargs = {"price": {"min_value": 0}, "period_days": {"min_value": 1}}


class PlanChoiceSerializer(serializers.Serializer):
    plan = serializers.IntegerField()


class SubscribeSerializer(PlanChoiceSerializer):
    provider = serializers.ChoiceField(choices=["khalti", "esewa"])
