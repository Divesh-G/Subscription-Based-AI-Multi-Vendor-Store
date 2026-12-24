"""Plus lifecycle rules (pure Python, no database), so they are easy to test and explain.

    Free --start trial--> Trial (trial_days) --pay--> Active (period_days)
    Active/Trial --cancel--> Cancelled: benefits stay until the period ends
    any of them --period end passes (daily job)--> Expired = Free again

Paying adds time on top of what is left:
    new_end = max(now, current_end) + period_days
so paying during the trial or early never loses days.
"""
from datetime import timedelta

LIVE = {"trial", "active", "cancelled"}


def is_member(status, period_end, now):
    """Plus benefits apply while the status is live and the period has not ended."""
    return status in LIVE and period_end is not None and period_end > now


def trial_end(now, trial_days):
    return now + timedelta(days=trial_days)


def extend(current_end, now, period_days):
    """new_end = max(now, current_end) + period_days"""
    start = current_end if current_end and current_end > now else now
    return start + timedelta(days=period_days)


def can_start_trial(trial_used, status, period_end, now, trial_days):
    """A trial is offered once per customer, only to non-members, and only if the plan has trial days."""
    return not trial_used and trial_days > 0 and not is_member(status, period_end, now)


def is_due_to_expire(status, period_end, now):
    return status in LIVE and period_end is not None and period_end <= now


def days_left(period_end, now):
    """Whole days left, rounded up (a membership ending in 3 hours shows 1 day)."""
    if period_end is None or period_end <= now:
        return 0
    seconds = (period_end - now).total_seconds()
    return int(-(-seconds // 86400))
