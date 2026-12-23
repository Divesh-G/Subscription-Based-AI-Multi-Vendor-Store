"""Gateway helpers: signatures, amounts, decoding. No network, no database."""
import base64
import json
from decimal import Decimal

import pytest

from apps.payments import gateways as gw

TEST_SECRET = "8gBm/:&EnhH.1/q"  # eSewa's public test merchant secret


def test_esewa_signature_matches_the_example_in_esewa_docs():
    values = {"total_amount": "110", "transaction_uuid": "241028", "product_code": "EPAYTEST"}
    assert gw.esewa_signature(values, "total_amount,transaction_uuid,product_code", TEST_SECRET) == \
        "i94zsd3oXF6ZsSr/kGqT4sSzYQzjj1W/waxjWyRwaME="


def test_esewa_signature_follows_the_order_of_signed_field_names():
    values = {"a": "1", "b": "2"}
    assert gw.esewa_signature(values, "a,b", TEST_SECRET) != gw.esewa_signature(values, "b,a", TEST_SECRET)


def test_esewa_form_is_signed_and_carries_the_total(settings):
    settings.ESEWA_SECRET_KEY, settings.ESEWA_PRODUCT_CODE = TEST_SECRET, "EPAYTEST"
    form = gw.esewa_form(ref="SB-20001-1", amount=Decimal("57100.00"), success_url="http://s/", failure_url="http://f/")
    f = form["fields"]
    assert f["total_amount"] == f["amount"] == "57100"
    assert f["signed_field_names"] == "total_amount,transaction_uuid,product_code"
    assert f["signature"] == gw.esewa_signature(f, f["signed_field_names"], TEST_SECRET)


def encode(payload):
    return base64.b64encode(json.dumps(payload).encode()).decode()


def signed_response(**over):
    """What eSewa sends to success_url: Base64 JSON signed over its own field list."""
    p = {"transaction_code": "000AWEO", "status": "COMPLETE", "total_amount": "1,000.0",
         "transaction_uuid": "SB-20001-1", "product_code": "EPAYTEST",
         "signed_field_names": "transaction_code,status,total_amount,transaction_uuid,product_code,signed_field_names"}
    p.update(over)
    p["signature"] = gw.esewa_signature(p, p["signed_field_names"], TEST_SECRET)
    return p


def test_esewa_decode_accepts_a_correctly_signed_response(settings):
    settings.ESEWA_SECRET_KEY = TEST_SECRET
    assert gw.esewa_decode(encode(signed_response()))["status"] == "COMPLETE"


def test_esewa_decode_rejects_a_changed_amount(settings):
    settings.ESEWA_SECRET_KEY = TEST_SECRET
    p = signed_response()
    p["total_amount"] = "1.0"  # changed after signing
    with pytest.raises(gw.GatewayError):
        gw.esewa_decode(encode(p))


@pytest.mark.parametrize("junk", ["", "not-base64!!", encode({"status": "COMPLETE"})])
def test_esewa_decode_rejects_junk(settings, junk):
    settings.ESEWA_SECRET_KEY = TEST_SECRET
    with pytest.raises(gw.GatewayError):
        gw.esewa_decode(junk)


@pytest.mark.parametrize("rupees, paisa", [("57100.00", 5710000), ("10", 1000), ("99.5", 9950)])
def test_khalti_amount_is_in_paisa(rupees, paisa):
    assert gw.to_paisa(Decimal(rupees)) == paisa


@pytest.mark.parametrize("raw, value", [("1,000.0", Decimal("1000")), (100, Decimal("100")), ("57100.00", Decimal("57100"))])
def test_to_decimal_reads_gateway_amounts(raw, value):
    assert gw.to_decimal(raw) == value
