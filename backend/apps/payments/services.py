"""Payment rules: start a payment, verify what the gateway says, mark the checkout paid.

The browser redirect is never trusted on its own. A payment counts only when
    1. the gateway confirms it (Khalti lookup API / eSewa signed response or status API),
    2. the confirmed amount equals the amount we asked for, and
    3. it belongs to our payment row (pidx / transaction_uuid).
Anything else leaves the checkout unpaid, so the customer can try again.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.orders import status as st
from apps.orders.models import Checkout

from . import gateways as gw
from .models import Payment

PAID, FAILED, PENDING = "paid", "failed", "pending"

ONLINE = {Checkout.PaymentMethod.KHALTI, Checkout.PaymentMethod.ESEWA}


class PaymentError(Exception):
    def __init__(self, message, field="detail"):
        super().__init__(message)
        self.field = field


def method_available(method):
    """Cash on delivery and eSewa (public test merchant) always work; Khalti needs a secret key."""
    return method != Checkout.PaymentMethod.KHALTI or gw.khalti_enabled()


def methods():
    """What C6 shows under Payment."""
    notes = {"khalti": "Pay with your Khalti wallet", "esewa": "Pay with your eSewa wallet",
             "cod": "Pay the delivery person when your order arrives"}
    return [{"code": m.value, "label": m.label, "note": notes[m.value], "available": method_available(m.value)}
            for m in (Checkout.PaymentMethod.KHALTI, Checkout.PaymentMethod.ESEWA, Checkout.PaymentMethod.COD)]


def awaiting_payment(checkout):
    """Online checkout, not paid yet, and at least one shop order still alive."""
    live = st.summary(checkout.orders.values_list("status", flat=True)) != st.CANCELLED
    return checkout.payment_method in ONLINE and checkout.payment_status == Checkout.PaymentStatus.UNPAID and live


def callback_url(name, *parts):
    return settings.BACKEND_URL.rstrip("/") + "/api/payments/" + "/".join([name, *parts]) + "/"


def start_payment(checkout, provider):
    """Create a Payment row and return what the browser must do next:
    Khalti -> {"type": "redirect", "url"}; eSewa -> {"type": "form", "url", "fields"} (a POST form).
    """
    if checkout.payment_method != provider:
        raise PaymentError(f"This order is set to {checkout.get_payment_method_display()}.", "provider")
    if not awaiting_payment(checkout):
        raise PaymentError("This order does not need an online payment.")
    if not method_available(provider):
        raise PaymentError("Khalti is not set up on this server yet.", "provider")

    a = checkout.address
    payment = Payment.objects.create(checkout=checkout, provider=provider, amount=checkout.total)
    return open_payment(payment, f"SBMVS order {checkout.number}",
                        {"name": a.get("full_name", ""), "phone": a.get("phone", ""), "email": checkout.user.email})


def start_plus_payment(purchase, provider):
    """Pay for one Plus period online. Cash on delivery is not possible for a membership."""
    if provider not in ONLINE:
        raise PaymentError("Plus can be paid with Khalti or eSewa.", "provider")
    if purchase.status != "unpaid":
        raise PaymentError("This Plus period is already paid.")
    if not method_available(provider):
        raise PaymentError("Khalti is not set up on this server yet.", "provider")
    u = purchase.user
    payment = Payment.objects.create(plus_purchase=purchase, provider=provider, amount=purchase.amount)
    return open_payment(payment, f"SBMVS Plus {purchase.plan.name}", {"name": u.name, "phone": u.phone, "email": u.email})


def start_vendor_plan_payment(purchase, provider):
    """Pay for one vendor plan period online (optional module, VENDOR_PLANS_ENABLED)."""
    if provider not in ONLINE:
        raise PaymentError("A plan can be paid with Khalti or eSewa.", "provider")
    if purchase.status != "unpaid":
        raise PaymentError("This plan period is already paid.")
    if not method_available(provider):
        raise PaymentError("Khalti is not set up on this server yet.", "provider")
    u = purchase.vendor.user
    payment = Payment.objects.create(vendor_purchase=purchase, provider=provider, amount=purchase.amount)
    return open_payment(payment, f"SBMVS seller plan {purchase.plan.name}", {"name": u.name, "phone": u.phone, "email": u.email})


def open_payment(payment, name, customer):
    """Give the attempt its gateway id (e.g. SB-20001-3) and ask the gateway to start it."""
    payment.ref = f"{payment.number}-{payment.pk}"
    payment.save(update_fields=["ref"])
    try:
        if payment.provider == Payment.Provider.KHALTI:
            return start_khalti(payment, name, customer)
        return {"type": "form", **gw.esewa_form(
            ref=payment.ref, amount=payment.amount,
            success_url=callback_url("esewa", "callback"), failure_url=callback_url("esewa", "failed", payment.ref),
        )}
    except gw.GatewayError as exc:
        payment.status, payment.raw = Payment.Status.FAILED, {"error": str(exc)}
        payment.save(update_fields=["status", "raw"])
        raise PaymentError(f"{payment.get_provider_display()} could not be reached. Try again in a minute.")


def start_khalti(payment, name, customer):
    data = gw.khalti_initiate(
        ref=payment.ref, name=name, amount=payment.amount,
        return_url=callback_url("khalti", "callback"), customer=customer,
    )
    payment.pidx, payment.raw = data["pidx"], data
    payment.save(update_fields=["pidx", "raw"])
    return {"type": "redirect", "url": data["payment_url"]}


# ---------- verdicts: what the gateway's answer means ----------

def khalti_verdict(payment, lookup):
    """Completed + same amount in paisa = paid. Expired / User canceled / Refunded = failed. Else pending."""
    s = lookup.get("status")
    if s == "Completed":
        return PAID if int(lookup.get("total_amount", -1)) == gw.to_paisa(payment.amount) else FAILED
    if s in ("Expired", "User canceled", "Refunded", "Partially Refunded"):
        return FAILED
    return PENDING


def esewa_verdict(payment, data):
    """COMPLETE + same uuid, product code and amount = paid. Other final states = failed."""
    s = data.get("status")
    if s == "COMPLETE":
        same = (data.get("transaction_uuid", payment.ref) == payment.ref
                and data.get("product_code", settings.ESEWA_PRODUCT_CODE) == settings.ESEWA_PRODUCT_CODE
                and gw.to_decimal(data.get("total_amount", payment.amount)) == payment.amount)
        return PAID if same else FAILED
    if s in ("CANCELED", "NOT_FOUND", "FULL_REFUND", "PARTIAL_REFUND", "AMBIENT_REFUND"):
        return FAILED
    return PENDING


@transaction.atomic
def record(payment, verdict, raw, txn=""):
    """Save the verdict once. Paid marks the checkout paid, or extends Plus or a vendor plan. A second callback changes nothing."""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != Payment.Status.INITIATED or verdict == PENDING:
        return payment
    payment.raw, payment.gateway_txn, payment.verified_at = raw, txn or "", timezone.now()
    payment.status = Payment.Status.COMPLETED if verdict == PAID else Payment.Status.FAILED
    payment.save(update_fields=["status", "raw", "gateway_txn", "verified_at"])
    if verdict == PAID and payment.checkout_id:
        from apps.orders import refunds

        Checkout.objects.filter(pk=payment.checkout_id).update(payment_status=Checkout.PaymentStatus.PAID)
        refunds.update(payment.checkout)  # paid after the order was already cancelled: owed back
    if verdict == PAID and payment.plus_purchase_id:
        from apps.membership.services import activate_purchase

        activate_purchase(payment.plus_purchase_id)
    if verdict == PAID and payment.vendor_purchase_id:
        from apps.vendors.plans import activate_purchase as activate_plan

        activate_plan(payment.vendor_purchase_id)
    return payment


# ---------- entry points for the callbacks and the expiry job ----------

def confirm_khalti(pidx):
    payment = Payment.objects.select_related("checkout", "plus_purchase", "vendor_purchase").get(pidx=pidx, provider=Payment.Provider.KHALTI)
    lookup = gw.khalti_lookup(pidx)
    return record(payment, khalti_verdict(payment, lookup), lookup, lookup.get("transaction_id", ""))


def confirm_esewa(data):
    """`data` is the Base64 string eSewa appends to success_url. Its signature is checked first."""
    payload = gw.esewa_decode(data)
    payment = Payment.objects.select_related("checkout", "plus_purchase", "vendor_purchase").get(ref=payload.get("transaction_uuid"), provider=Payment.Provider.ESEWA)
    return record(payment, esewa_verdict(payment, payload), payload, payload.get("transaction_code", ""))


def refresh(payment):
    """Ask the gateway directly (used on eSewa failure redirects and before expiring an order)."""
    if payment.provider == Payment.Provider.KHALTI:
        if not payment.pidx:
            return record(payment, FAILED, {"error": "never started"})
        return confirm_khalti(payment.pidx)
    data = gw.esewa_status(payment.ref, payment.amount)
    return record(payment, esewa_verdict(payment, data), data, data.get("ref_id") or "")


def expire_unpaid(now=None):
    """Cancel online checkouts still unpaid after PAYMENT_TIMEOUT_MINUTES, putting stock back.

    Before cancelling, every open attempt is checked with the gateway, so an order
    paid at the last minute (with a lost redirect) is kept. If a gateway cannot be
    reached the checkout is left for the next run. Returns the checkouts cancelled.
    """
    from apps.orders.services import change_status

    cutoff = (now or timezone.now()) - timedelta(minutes=settings.PAYMENT_TIMEOUT_MINUTES)
    due = Checkout.objects.filter(payment_method__in=ONLINE, payment_status=Checkout.PaymentStatus.UNPAID,
                                  created_at__lt=cutoff, orders__status=st.PLACED).distinct()
    cancelled = []
    for checkout in due:
        try:
            for payment in checkout.payments.filter(status=Payment.Status.INITIATED):
                refresh(payment)
        except gw.GatewayError:
            continue
        checkout.refresh_from_db()
        if checkout.payment_status == Checkout.PaymentStatus.PAID:
            continue
        with transaction.atomic():
            for order in checkout.orders.filter(status=st.PLACED):
                change_status(order, st.CANCELLED, "system")
        cancelled.append(checkout)
    return cancelled
