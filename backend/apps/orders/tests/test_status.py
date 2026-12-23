"""The order status machine (pure rules)."""
import pytest

from apps.orders import status as st


@pytest.mark.parametrize("current,new", [
    ("placed", "packed"), ("packed", "shipped"), ("shipped", "delivered"), ("placed", "cancelled"),
])
def test_vendor_moves_forward(current, new):
    st.check(current, new, "vendor")


@pytest.mark.parametrize("current,new", [
    ("placed", "shipped"), ("placed", "delivered"), ("packed", "placed"), ("packed", "cancelled"),
    ("delivered", "cancelled"), ("cancelled", "placed"), ("shipped", "packed"),
])
def test_invalid_moves(current, new):
    with pytest.raises(st.TransitionError):
        st.check(current, new, "vendor")


def test_customer_can_only_cancel_placed():
    st.check("placed", "cancelled", "customer")
    for current, new in [("placed", "packed"), ("packed", "cancelled")]:
        with pytest.raises(st.TransitionError):
            st.check(current, new, "customer")


def test_allowed_next():
    assert st.allowed_next("placed", "vendor") == ["packed", "cancelled"]
    assert st.allowed_next("placed", "customer") == ["cancelled"]
    assert st.allowed_next("shipped", "customer") == []
    assert st.allowed_next("delivered", "vendor") == []


def test_summary_is_slowest_live_order():
    assert st.summary(["delivered", "packed"]) == "packed"
    assert st.summary(["cancelled", "delivered"]) == "delivered"
    assert st.summary(["cancelled", "cancelled"]) == "cancelled"
    assert st.summary(["placed", "shipped", "cancelled"]) == "placed"
