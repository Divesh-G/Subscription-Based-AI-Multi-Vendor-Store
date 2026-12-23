"""Order status machine (pure Python, no Django imports).

    Placed -> Packed -> Shipped -> Delivered
    Placed -> Cancelled

Who may move an order:
    vendor:   Placed->Packed, Packed->Shipped, Shipped->Delivered, Placed->Cancelled
    customer: Placed->Cancelled only
    system:   Placed->Cancelled only (an online payment that never arrived)
"""
PLACED, PACKED, SHIPPED, DELIVERED, CANCELLED = "placed", "packed", "shipped", "delivered", "cancelled"
STEPS = [PLACED, PACKED, SHIPPED, DELIVERED]

NEXT = {
    PLACED: {PACKED, CANCELLED},
    PACKED: {SHIPPED},
    SHIPPED: {DELIVERED},
    DELIVERED: set(),
    CANCELLED: set(),
}
ALLOWED_FOR = {
    "vendor": {PACKED, SHIPPED, DELIVERED, CANCELLED},
    "customer": {CANCELLED},
    "system": {CANCELLED},
}


class TransitionError(Exception):
    """The requested status change is not allowed."""


def allowed_next(current, actor):
    """Statuses `actor` may move an order to from `current`."""
    return sorted(NEXT.get(current, set()) & ALLOWED_FOR.get(actor, set()), key=_order)


def check(current, new, actor):
    """Raise TransitionError unless `actor` may change `current` to `new`."""
    if new not in NEXT.get(current, set()):
        raise TransitionError(f"An order that is {current} cannot become {new}.")
    if new not in ALLOWED_FOR.get(actor, set()):
        raise TransitionError(f"A {actor} cannot mark an order as {new}.")


def summary(statuses):
    """One status for a checkout made of several shop orders.

    All cancelled -> cancelled. Otherwise the least advanced of the orders
    that are not cancelled (the checkout is only as far as its slowest shop).
    """
    live = [s for s in statuses if s != CANCELLED]
    if not live:
        return CANCELLED
    return min(live, key=STEPS.index)


def _order(status):
    return (STEPS + [CANCELLED]).index(status)
