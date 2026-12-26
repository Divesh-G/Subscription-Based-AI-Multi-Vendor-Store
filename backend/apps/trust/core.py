"""Algorithm 2: Vendor Trust Score, 0 to 100. Pure Python (no Django), so every formula is unit tested.

For shop v (docs/ALGORITHMS.md):
  rating    = scale(bayes)  where bayes = (C*m + sum_ratings) / (C + n),  scale(x) = (x - 1) / 4
              m = marketplace mean rating, C = prior weight (10): few reviews stay near m.
  ontime    = delivered on or before the promised date / delivered orders
  noncancel = 1 - orders the shop cancelled / orders
  response  = clamp(1 - median_minutes / target, 0, 1)   target = 60 minutes
              minutes = from when the shop could act (placed, or paid for online orders)
              to its first action (Packed, or cancelling).
  score     = 100 * (0.40*rating + 0.30*ontime + 0.15*noncancel + 0.15*response)
A part with no data yet uses the marketplace value. Fewer than 5 orders shows "New shop".
Bands: 80 and above good (green), 60 to 79 warn (amber), below 60 bad (red).
"""


def bayesian_rating(total, count, mean, prior):
    """(C*m + sum) / (C + n). With no reviews this is just the marketplace mean m."""
    return (prior * mean + total) / (prior + count)


def scale_rating(stars):
    """1 star -> 0.0, 5 stars -> 1.0"""
    return clamp((stars - 1) / 4)


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def median(values):
    """Middle value (mean of the two middle ones for an even count); None for no values."""
    xs = sorted(values)
    if not xs:
        return None
    mid = len(xs) // 2
    return xs[mid] if len(xs) % 2 else (xs[mid - 1] + xs[mid]) / 2


def response_part(median_minutes, target):
    """1.0 for an instant reply, 0.0 at `target` minutes or slower."""
    return clamp(1 - median_minutes / target)


def ratio(part, whole):
    """part / whole, or None when there is nothing to measure yet."""
    return part / whole if whole else None


def band(score, good=80, warn=60):
    """'good' (green), 'warn' (amber) or 'bad' (red)."""
    if score >= good:
        return "good"
    if score >= warn:
        return "warn"
    return "bad"


def compute(stats, market, weights, prior=10, target=60, new_below=5, bands=(80, 60)):
    """Trust Score for one shop.

    stats:  {"ratings_sum", "ratings_n", "orders", "vendor_cancelled", "delivered", "ontime", "reply_minutes": [...]}
    market: {"rating_mean", "ontime", "noncancel", "response"}  (used for parts with no data)
    Returns {"score", "band", "is_new", "components": {name: {"value", "shown", "weight", "from_market"}}}
    `value` is 0..1; `shown` is what people read (4.6 stars, 97 %, 12 min).
    """
    bayes = bayesian_rating(stats["ratings_sum"], stats["ratings_n"], market["rating_mean"], prior)
    ontime = ratio(stats["ontime"], stats["delivered"])
    cancelled = ratio(stats["vendor_cancelled"], stats["orders"])
    reply = median(stats["reply_minutes"])
    parts = {
        "rating": (scale_rating(bayes), round(bayes, 2), stats["ratings_n"] == 0),
        "ontime": (market["ontime"] if ontime is None else ontime, None if ontime is None else round(100 * ontime, 1), ontime is None),
        "noncancel": (market["noncancel"] if cancelled is None else 1 - cancelled,
                      None if cancelled is None else round(100 * cancelled, 1), cancelled is None),
        "response": (market["response"] if reply is None else response_part(reply, target),
                     None if reply is None else round(reply), reply is None),
    }
    total = sum(weights[name] * value for name, (value, _, _) in parts.items())
    score = round(100 * total)
    return {
        "score": score,
        "band": band(score, *bands),
        "is_new": stats["orders"] < new_below,
        "components": {
            name: {"value": round(value, 4), "shown": shown, "weight": weights[name], "from_market": from_market}
            for name, (value, shown, from_market) in parts.items()
        },
    }
