"""Payment endpoints (C6, C7).

    GET  payments/methods/                 which methods C6 can offer
    POST payments/<provider>/initiate/     {number} -> redirect URL (Khalti) or form (eSewa)
    GET  payments/khalti/callback/         Khalti sends the browser back here (?pidx=...)
    GET  payments/esewa/callback/          eSewa success (?data=<Base64 JSON>)
    GET  payments/esewa/failed/<ref>/      eSewa failure or cancel

The three callbacks are hit by the customer's browser coming back from the gateway,
without our JWT, so they check with the gateway and then redirect to the order page.
"""
from django.conf import settings
from django.shortcuts import get_object_or_404, redirect
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsCustomer
from apps.orders.models import Checkout

from . import gateways as gw
from . import services
from .models import Payment


def back_to(payment, result):
    """Send the browser to C7 (an order), C8 (Plus) or the vendor plan page with ?payment=paid|failed|pending."""
    page = f"orders/{payment.checkout.number}" if payment.checkout_id else "plus" if payment.plus_purchase_id else "vendor/plan"
    return redirect(f"{settings.FRONTEND_URL.rstrip('/')}/{page}?payment={result}")


def back_to_account():
    return redirect(f"{settings.FRONTEND_URL.rstrip('/')}/account?payment=failed")


def result_of(payment):
    return {Payment.Status.COMPLETED: "paid", Payment.Status.FAILED: "failed"}.get(payment.status, "pending")


class MethodsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"methods": services.methods()})


class InitiateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, provider):
        if provider not in Payment.Provider.values:
            return Response({"provider": ["Unknown payment method."]}, status=status.HTTP_404_NOT_FOUND)
        checkout = get_object_or_404(Checkout, number=request.data.get("number"), user=request.user)
        try:
            step = services.start_payment(checkout, provider)
        except services.PaymentError as exc:
            return Response({exc.field: [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(step)


def khalti_callback(request):
    """The ?status= Khalti puts in the URL is ignored: the lookup API decides."""
    payment = Payment.objects.select_related("checkout", "plus_purchase", "vendor_purchase").filter(pidx=request.GET.get("pidx", ""), provider="khalti").first()
    if not payment:
        return back_to_account()
    try:
        payment = services.confirm_khalti(payment.pidx)
    except gw.GatewayError:
        return back_to(payment, "pending")
    return back_to(payment, result_of(payment))


def esewa_callback(request):
    try:
        payment = services.confirm_esewa(request.GET.get("data", ""))
    except (gw.GatewayError, Payment.DoesNotExist):
        return back_to_account()
    return back_to(payment, result_of(payment))


def esewa_failed(request, ref):
    """eSewa sends cancels and failures here. Ask eSewa once; if it cannot answer, the attempt failed."""
    payment = get_object_or_404(Payment.objects.select_related("checkout", "plus_purchase", "vendor_purchase"), ref=ref, provider="esewa")
    try:
        payment = services.refresh(payment)
    except gw.GatewayError:
        payment = services.record(payment, services.FAILED, {"error": "returned to failure_url"})
    return back_to(payment, result_of(payment))
