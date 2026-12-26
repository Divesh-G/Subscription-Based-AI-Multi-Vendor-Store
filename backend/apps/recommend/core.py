"""Algorithm 1: hybrid recommender. Pure Python with sparse dicts (no NumPy), so each step is
easy to test and explain. A "vector" is a dict {key: weight} holding only non-zero entries.

1. Implicit score r(u, i): strongest signal (view 1, cart 3, order 5) + (rating - 3) if rated.
2. Item-based CF: item vector = column of R (users who touched the item, with r).
       sim(i, j) = cosine(R[:, i], R[:, j]) = (R_i . R_j) / (|R_i| |R_j|)
       cf(u, i)  = sum_j sim(i, j) * r(u, j) / sum_j |sim(i, j)|   over items j that u touched
3. Content (TF-IDF): text = title + category + brand + description.
       tf = count / words in text,  idf = ln((1 + N) / (1 + df)) + 1,  vector L2-normalised,
       similarity = dot product.  A user's profile = sum of r(u, j) * vector(j), normalised.
4. Blend: score = alpha * cf + (1 - alpha) * content, each first divided by its largest value
   among the candidates (so both run 0..1). alpha = 0.6 with >= 5 interactions, else 0.
   No interactions at all: popularity (sum of r over users).
"""
import math
from collections import Counter, defaultdict

# Small English stop-word list: words that say nothing about the product.
STOP = set("a an and are as at be by for from has in is it its of on or the to with this that your you our".split())


# ---- 1. implicit scores -------------------------------------------------------------

def implicit_scores(rows, signals, centre=3):
    """rows: (user, item, kind, value). Returns {user: {item: r}}.
    r = strongest of view/cart/order seen (0 if only rated) + (rating - centre) for a rating."""
    best, rated = defaultdict(dict), defaultdict(dict)
    for user, item, kind, value in rows:
        if kind == "rating":
            rated[user][item] = value - centre
        else:
            best[user][item] = max(best[user].get(item, 0), signals[kind])
    out = defaultdict(dict)
    for user in set(best) | set(rated):
        for item in set(best[user]) | set(rated[user]):
            out[user][item] = best[user].get(item, 0) + rated[user].get(item, 0)
    return dict(out)


# ---- vectors ------------------------------------------------------------------------

def norm(v):
    return math.sqrt(sum(x * x for x in v.values()))


def dot(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def cosine(a, b):
    """(a . b) / (|a| |b|), 0 if either vector is all zeros."""
    na, nb = norm(a), norm(b)
    return dot(a, b) / (na * nb) if na and nb else 0.0


def normalise(v):
    """Scale to length 1 (L2)."""
    n = norm(v)
    return {k: x / n for k, x in v.items()} if n else {}


# ---- 2. item-based collaborative filtering ------------------------------------------

def item_vectors(R):
    """Columns of R: {item: {user: r}}."""
    cols = defaultdict(dict)
    for user, items in R.items():
        for item, r in items.items():
            cols[item][user] = r
    return dict(cols)


def item_similarities(R, keep=50):
    """{item: {other: cosine}} for items that share at least one user, top `keep` per item.
    The dot products are summed user by user, so only co-touched pairs are ever computed."""
    cols = item_vectors(R)
    lengths = {i: norm(v) for i, v in cols.items()}
    dots = defaultdict(lambda: defaultdict(float))
    for items in R.values():
        pairs = list(items.items())
        for a, (i, ri) in enumerate(pairs):
            for j, rj in pairs[a + 1:]:
                dots[i][j] += ri * rj
                dots[j][i] += ri * rj
    sims = {}
    for i, row in dots.items():
        scored = {j: d / (lengths[i] * lengths[j]) for j, d in row.items() if lengths[i] and lengths[j]}
        sims[i] = dict(sorted(scored.items(), key=lambda kv: -kv[1])[:keep])
    return sims


def cf_scores(user_items, sims, candidates=None):
    """cf(u, i) = sum_j sim(i, j) * r(u, j) / sum_j |sim(i, j)| over items j the user touched."""
    top, bottom = defaultdict(float), defaultdict(float)
    for j, r in user_items.items():
        for i, s in sims.get(j, {}).items():
            if candidates is not None and i not in candidates:
                continue
            top[i] += s * r
            bottom[i] += abs(s)
    return {i: top[i] / bottom[i] for i in top if bottom[i]}


# ---- 3. content: TF-IDF --------------------------------------------------------------

def words(text, tokenize):
    return [w for w in tokenize(text) if w not in STOP and len(w) > 1]


def tfidf_vectors(docs, tokenize):
    """docs: {item: text}. tf = count / len, idf = ln((1 + N) / (1 + df)) + 1, L2-normalised."""
    counted = {i: Counter(words(t, tokenize)) for i, t in docs.items()}
    n = len(docs)
    df = Counter(w for c in counted.values() for w in c)
    idf = {w: math.log((1 + n) / (1 + d)) + 1 for w, d in df.items()}
    vectors = {}
    for i, c in counted.items():
        length = sum(c.values()) or 1
        vectors[i] = normalise({w: (k / length) * idf[w] for w, k in c.items()})
    return vectors


def profile(user_items, vectors):
    """What the user likes, as one TF-IDF vector: sum of r(u, j) * vector(j), normalised.
    Items with r <= 0 (disliked) are left out."""
    total = defaultdict(float)
    for j, r in user_items.items():
        if r > 0:
            for w, x in vectors.get(j, {}).items():
                total[w] += r * x
    return normalise(total)


def content_scores(query_vector, vectors, candidates):
    """Dot product of the (normalised) query vector with each candidate's vector."""
    return {i: dot(query_vector, vectors[i]) for i in candidates if i in vectors}


# ---- 4. blend, popularity, ranking --------------------------------------------------

def scaled(scores):
    """Divide by the largest positive value so the best candidate is 1.0."""
    top = max((s for s in scores.values() if s > 0), default=0)
    return {i: s / top for i, s in scores.items()} if top else {i: 0.0 for i in scores}


def blend(cf, content, alpha):
    """alpha * cf + (1 - alpha) * content, both scaled to 0..1 first."""
    cf, content = scaled(cf), scaled(content)
    return {i: alpha * cf.get(i, 0.0) + (1 - alpha) * content.get(i, 0.0) for i in set(cf) | set(content)}


def alpha_for(n_interactions, alpha=0.6, minimum=5):
    """Cold start: users with fewer than `minimum` products touched get content only."""
    return alpha if n_interactions >= minimum else 0.0


def popularity(R):
    """Sum of r over all users, per item."""
    out = defaultdict(float)
    for items in R.values():
        for i, r in items.items():
            out[i] += r
    return dict(out)


def top(scores, k, exclude=(), tie=None):
    """The k best items, highest score first; ties by `tie` dict (e.g. popularity), then id."""
    tie = tie or {}
    ranked = sorted((i for i, s in scores.items() if s > 0 and i not in exclude),
                    key=lambda i: (-scores[i], -tie.get(i, 0), i))
    return ranked[:k]


# ---- evaluation helpers -------------------------------------------------------------

def precision_at_k(recommended, relevant, k):
    """Share of the first k recommendations that the user really chose later."""
    return len(set(recommended[:k]) & set(relevant)) / k


def rmse(pairs):
    """sqrt(mean((predicted - actual)^2)) over (predicted, actual) pairs."""
    return math.sqrt(sum((p - a) ** 2 for p, a in pairs) / len(pairs)) if pairs else None


def predict_rating(user_ratings, sims_to_target, fallback):
    """Weighted mean of the user's own star ratings on similar items:
    sum_j sim(i, j) * stars(u, j) / sum_j |sim(i, j)|, else `fallback`. Clamped to 1..5."""
    top_, bottom = 0.0, 0.0
    for j, stars in user_ratings.items():
        s = sims_to_target.get(j, 0.0)
        top_ += s * stars
        bottom += abs(s)
    value = top_ / bottom if bottom else fallback
    return max(1.0, min(5.0, value))
