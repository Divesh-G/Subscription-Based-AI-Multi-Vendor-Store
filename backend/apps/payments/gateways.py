"""Talking to the payment gateways. No database here, so every function is easy to test.

Khalti ePayment v2 (docs.khalti.com):
    initiate: POST {base}epayment/initiate/  -> {pidx, payment_url, expires_at}
    lookup:   POST {base}epayment/lookup/ {pidx} -> {status, total_amount, transaction_id}
    Amounts are in paisa (Rs. 1 = 100 paisa). Only status "Completed" means paid.

eSewa ePay v2 (developer.esewa.com.np):
    The browser POSTs a signed form to ESEWA_FORM_URL.
    signature = Base64( HMAC_SHA256( secret, "total_amount=..,transaction_uuid=..,product_code=.." ) )
    On success eSewa redirects to success_url?data=<Base64 JSON>, which carries its own signature.
    Status check: GET ESEWA_STATUS_URL?product_code=&total_amount=&transaction_uuid= -> {status}
    Only status "COMPLETE" means paid.
"""
import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, InvalidOperation

from django.conf import settings

ESEWA_SIGNED_FIELDS = "total_amount,transaction_uuid,product_code"


class GatewayError(Exception):
    """The gateway could not be reached or answered with something we cannot use."""


# ---------- shared ----------

def http_json(method, url, body=None, headers=None):
    """Send a JSON request and return (http_status, parsed JSON). Network problems raise GatewayError.

    Khalti answers some final states (Expired, User canceled) with HTTP 400 and a JSON body,
    so 4xx bodies are returned to the caller instead of raised.
    """
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=settings.GATEWAY_TIMEOUT_SECONDS) as res:
            return res.status, json.loads(res.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            raise GatewayError(f"Gateway answered HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise GatewayError(f"Gateway not reachable: {exc}") from exc


def to_decimal(value):
    """'1,000.0' or 1000 -> Decimal('1000.0'). eSewa may format amounts with commas."""
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, TypeError) as exc:
        raise GatewayError(f"Bad amount from gateway: {value!r}") from exc


# ---------- Khalti ----------

def khalti_enabled():
    return bool(settings.KHALTI_SECRET_KEY)


def to_paisa(amount):
    """Rs. -> paisa, the unit Khalti uses: paisa = rupees x 100."""
    return int((Decimal(amount) * 100).to_integral_value())


def khalti_headers():
    return {"Authorization": f"key {settings.KHALTI_SECRET_KEY}"}


def khalti_initiate(*, ref, name, amount, return_url, customer):
    """Start a Khalti payment. Returns {pidx, payment_url, ...}."""
    body = {
        "return_url": return_url,
        "website_url": settings.FRONTEND_URL,
        "amount": to_paisa(amount),
        "purchase_order_id": ref,
        "purchase_order_name": name,
        "customer_info": customer,
    }
    code, data = http_json("POST", settings.KHALTI_BASE_URL + "epayment/initiate/", body, khalti_headers())
    if code != 200 or "payment_url" not in data:
        raise GatewayError(f"Khalti did not start the payment: {data}")
    return data


def khalti_lookup(pidx):
    """Ask Khalti what happened to a payment. Returns {status, total_amount (paisa), transaction_id, ...}."""
    code, data = http_json("POST", settings.KHALTI_BASE_URL + "epayment/lookup/", {"pidx": pidx}, khalti_headers())
    if "status" not in data:
        raise GatewayError(f"Khalti lookup failed (HTTP {code}): {data}")
    return data


# ---------- eSewa ----------

def esewa_amount(amount):
    """Format a rupee amount for the form: 57100 stays '57100', 99.5 becomes '99.50'."""
    d = Decimal(amount)
    return str(d.to_integral_value()) if d == d.to_integral_value() else f"{d:.2f}"


def esewa_signature(values, signed_field_names, secret=None):
    """Base64( HMAC_SHA256(secret, "f1=v1,f2=v2,...") ) over the fields named in signed_field_names, in that order."""
    message = ",".join(f"{name}={values[name]}" for name in signed_field_names.split(","))
    digest = hmac.new((secret or settings.ESEWA_SECRET_KEY).encode(), message.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def esewa_form(*, ref, amount, success_url, failure_url):
    """The fields the browser posts to eSewa. Delivery is already inside amount, so the extra charges are 0."""
    fields = {
        "amount": esewa_amount(amount),
        "tax_amount": "0",
        "total_amount": esewa_amount(amount),
        "transaction_uuid": ref,
        "product_code": settings.ESEWA_PRODUCT_CODE,
        "product_service_charge": "0",
        "product_delivery_charge": "0",
        "success_url": success_url,
        "failure_url": failure_url,
        "signed_field_names": ESEWA_SIGNED_FIELDS,
    }
    fields["signature"] = esewa_signature(fields, ESEWA_SIGNED_FIELDS)
    return {"url": settings.ESEWA_FORM_URL, "fields": fields}


def esewa_decode(data):
    """Decode and check the ?data= eSewa sends to success_url. Raises GatewayError if it was tampered with."""
    try:
        payload = json.loads(base64.b64decode(data, validate=False))
        names, signature = payload["signed_field_names"], payload["signature"]
        expected = esewa_signature(payload, names)
    except (ValueError, KeyError, TypeError) as exc:
        raise GatewayError("eSewa response could not be read") from exc
    if not hmac.compare_digest(expected, signature):
        raise GatewayError("eSewa signature does not match")
    return payload


def esewa_status(ref, amount):
    """Ask eSewa about a payment we never got a success redirect for. Returns {status, ref_id, ...}."""
    query = urllib.parse.urlencode({
        "product_code": settings.ESEWA_PRODUCT_CODE, "total_amount": esewa_amount(amount), "transaction_uuid": ref,
    })
    code, data = http_json("GET", f"{settings.ESEWA_STATUS_URL}?{query}")
    if "status" not in data:
        raise GatewayError(f"eSewa status check failed (HTTP {code}): {data}")
    return data
