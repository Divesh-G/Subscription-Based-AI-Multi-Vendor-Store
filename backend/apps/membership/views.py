"""Plus membership (C8, C10) and plan editing (A4).

    GET   plus/plans/            anyone: plans on offer
    GET   plus/me/               customer: status, days left, can start trial
    POST  plus/start-trial/      customer: {plan}  (once per account)
    POST  plus/subscribe/        customer: {plan, provider} -> payment step (redirect or form), see apps/payments
    POST  plus/cancel/           customer: benefits stay until the period ends
    GET   admin/plus-plans/      admin
    PATCH admin/plus-plans/:id/  admin: price, trial_days, period_days, is_active, name
"""
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsAdmin, IsCustomer
from apps.payments.services import PaymentError, start_plus_payment

from . import services
from .models import PlusPlan
from .serializers import AdminPlanSerializer, PlanChoiceSerializer, PlanSerializer, SubscribeSerializer


def error(field, message):
    return Response({field: [message]}, status=status.HTTP_400_BAD_REQUEST)


class PlansView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PlanSerializer
    pagination_class = None
    queryset = PlusPlan.objects.filter(is_active=True)


class MeView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        return Response(services.summary(request.user))


class StartTrialView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        data = PlanChoiceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            services.start_trial(request.user, services.active_plan(data.validated_data["plan"]))
        except services.PlusError as exc:
            return error(exc.field, str(exc))
        return Response(services.summary(request.user), status=status.HTTP_201_CREATED)


class SubscribeView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        data = SubscribeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            plan = services.active_plan(data.validated_data["plan"])
            purchase = services.buy(request.user, plan)
            step = start_plus_payment(purchase, data.validated_data["provider"])
        except services.PlusError as exc:
            return error(exc.field, str(exc))
        except PaymentError as exc:
            return error(exc.field, str(exc))
        return Response({"number": purchase.number, **step})


class CancelView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        try:
            services.cancel(request.user)
        except services.PlusError as exc:
            return error(exc.field, str(exc))
        return Response(services.summary(request.user))


class AdminPlanList(generics.ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminPlanSerializer
    pagination_class = None
    queryset = PlusPlan.objects.all()


class AdminPlanDetail(generics.UpdateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminPlanSerializer
    queryset = PlusPlan.objects.all()
    http_method_names = ["patch"]
