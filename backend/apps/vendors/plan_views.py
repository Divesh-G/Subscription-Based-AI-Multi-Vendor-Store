"""Optional vendor plans (VENDOR_PLANS_ENABLED). Every endpoint here answers 404 while the setting is off.

GET   vendor-plans/            plans on offer (public: the apply page shows them)
GET   vendor/plan/             the shop's plan, days left, listings used, and past purchases
POST  vendor/plan/pay/         {plan, provider} -> one paid period through Khalti or eSewa
GET   admin/vendor-plans/      A4 table
PATCH admin/vendor-plans/:id/  edit price, length, listing limit, on/off
"""
from django.http import Http404
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsAdmin, IsApprovedVendor
from apps.payments.services import PaymentError, start_vendor_plan_payment

from . import plans
from .models import VendorPlan, VendorPlanPurchase


class PlansOn:
    """Mixin: the whole module is hidden (404) while VENDOR_PLANS_ENABLED is off."""

    def initial(self, request, *args, **kwargs):
        if not plans.enabled():
            raise Http404
        super().initial(request, *args, **kwargs)


class VendorPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorPlan
        fields = ["id", "code", "name", "price", "period_days", "listing_limit"]


class AdminVendorPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorPlan
        fields = ["id", "code", "name", "price", "period_days", "listing_limit", "is_active", "sort"]
        read_only_fields = ["id", "code"]
        extra_kwargs = {"price": {"min_value": 0}, "period_days": {"min_value": 1}, "listing_limit": {"min_value": 1}}


class PaySerializer(serializers.Serializer):
    plan = serializers.IntegerField()
    provider = serializers.ChoiceField(choices=["khalti", "esewa"])


def error(field, message):
    return Response({field: [message]}, status=status.HTTP_400_BAD_REQUEST)


class VendorPlansView(PlansOn, generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = VendorPlanSerializer
    pagination_class = None
    queryset = VendorPlan.objects.filter(is_active=True)


class MyPlanView(PlansOn, APIView):
    permission_classes = [IsApprovedVendor]

    def get(self, request):
        shop = request.user.vendor
        paid = VendorPlanPurchase.objects.filter(vendor=shop, status=VendorPlanPurchase.Status.PAID).select_related("plan")[:10]
        return Response({
            **plans.summary(shop),
            "plans": VendorPlanSerializer(VendorPlan.objects.filter(is_active=True), many=True).data,
            "purchases": [{"number": p.number, "plan": p.plan.name, "amount": p.amount, "paid_at": p.paid_at} for p in paid],
        })


class PayPlanView(PlansOn, APIView):
    permission_classes = [IsApprovedVendor]

    def post(self, request):
        data = PaySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            plan = plans.active_plan(data.validated_data["plan"])
            purchase = plans.buy(request.user.vendor, plan)
            step = start_vendor_plan_payment(purchase, data.validated_data["provider"])
        except plans.PlanError as exc:
            return error(exc.field, str(exc))
        except PaymentError as exc:
            return error(exc.field, str(exc))
        return Response({"number": purchase.number, **step})


class AdminVendorPlanList(PlansOn, generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminVendorPlanSerializer
    pagination_class = None
    queryset = VendorPlan.objects.all()


class AdminVendorPlanDetail(PlansOn, generics.UpdateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminVendorPlanSerializer
    queryset = VendorPlan.objects.all()
    http_method_names = ["patch"]
