"""Algorithm 3: typo-tolerant search. Pure Python (no Django), so every step can be unit tested.

Steps (docs/ALGORITHMS.md):
1. normalise: lowercase, trim, collapse spaces; split into word tokens.
2. synonyms: a query token also matches its synonyms (Romanized Nepali to English, e.g. jutta -> shoes).
3. vocabulary: words from product titles, brands and categories, with document frequency (df).
4. correction: a token that is not in the vocabulary (and has no synonym) is replaced by the
   vocabulary word with the smallest Levenshtein distance, if that distance is within
       max_distance(token) = 1 for len(token) <= 4, else 2.
   Ties: higher df wins, then alphabetical (so the result is always the same).
   Tokens with digits ("128gb", "8") are never corrected.
5. ranking: score(product) = sum over query tokens of the weight of the best field the token
   matches in (title 4 > brand 3 > category 2 > description 1). A product must match every token.
"""
import re

TOKEN = re.compile(r"[0-9a-zऀ-ॿ]+")


def normalise(text):
    """'  Samsung   Galaxy ' -> 'samsung galaxy'"""
    return " ".join((text or "").lower().split())


def tokens(text):
    """Words and numbers: 'Phone X, 8 GB RAM' -> ['phone', 'x', '8', 'gb', 'ram']"""
    return TOKEN.findall(normalise(text))


def levenshtein(a, b, max_dist=None):
    """Edit distance (insert, delete, substitute = 1 each) with two rows of the DP table.

    prev[j] = distance between a[:i-1] and b[:j];  cur[j] = distance between a[:i] and b[:j]
    cur[j] = min(prev[j] + 1, cur[j-1] + 1, prev[j-1] + (a[i-1] != b[j-1]))
    If max_dist is given and a whole row is above it, stop early and return max_dist + 1.
    """
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if max_dist is not None and len(a) - len(b) > max_dist:
        return max_dist + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
        if max_dist is not None and min(cur) > max_dist:
            return max_dist + 1
        prev = cur
    return prev[-1]


def max_distance(token, short_len=4, short=1, long=2):
    """How many edits we allow: 1 for short words (<= 4 letters), 2 for longer ones."""
    return short if len(token) <= short_len else long


def correct_token(token, vocab, **limits):
    """Best vocabulary word for `token`, or None. `vocab` maps word -> document frequency."""
    if token in vocab or any(ch.isdigit() for ch in token) or len(token) < 2:
        return None
    limit = max_distance(token, **limits)
    best = None  # (distance, -df, word)
    for word, df in vocab.items():
        if abs(len(word) - len(token)) > limit:
            continue
        d = levenshtein(token, word, limit)
        if d <= limit:
            key = (d, -df, word)
            if best is None or key < best:
                best = key
    return best[2] if best else None


def expand(token, synonyms):
    """The token plus its synonyms. `synonyms` is two-way: {'jutta': {'shoes'}, 'shoes': {'jutta'}}."""
    return {token} | set(synonyms.get(token, ()))


def is_prefix(token, vocab, min_prefix=3):
    """True if `token` (at least min_prefix letters) is the start of some vocabulary word."""
    return len(token) >= min_prefix and any(w.startswith(token) for w in vocab)


def understand(query, vocab, synonyms, exact=False, known=(), min_prefix=3, **limits):
    """Turn the query into token groups to search for, and say what was corrected.

    `vocab` (word -> df) is where corrections come from: titles, brands, categories.
    `known` is every other real word (descriptions): those are never "corrected", and neither is
    the start of a catalog word ('sams' while typing 'samsung').
    Returns {"groups": [set, ...], "corrected": "samsung galaxy" or None, "changes": [(typed, used)]}
    With exact=True nothing is corrected (the "search exactly" link).
    """
    groups, used, changes = [], [], []
    for t in tokens(query):
        fix = None
        if not exact and t not in synonyms and t not in known and not is_prefix(t, vocab, min_prefix):
            fix = correct_token(t, vocab, **limits)
        word = fix or t
        if fix:
            changes.append((t, fix))
        used.append(word)
        groups.append(expand(word, synonyms))
    return {"groups": groups, "corrected": " ".join(used) if changes else None, "changes": changes}


def word_match(group, words, min_prefix=3):
    """A token group matches a field if any of its words is a field word, or a prefix of one
    (so 'sams' finds 'samsung' while typing; prefixes shorter than min_prefix do not count)."""
    for g in group:
        if g in words:
            return True
        if len(g) >= min_prefix and any(w.startswith(g) for w in words):
            return True
    return False


def score(fields, groups, weights, min_prefix=3):
    """Relevance of one product. `fields` maps field name -> set of words; `weights` e.g.
    {"title": 4, "brand": 3, "category": 2, "description": 1}. Returns 0 if a token matches nowhere."""
    total = 0
    for group in groups:
        best = max((w for f, w in weights.items() if word_match(group, fields.get(f, ()), min_prefix)), default=0)
        if best == 0:
            return 0
        total += best
    return total


def hit_at_k(ranked_ids, relevant_ids, k=10):
    """1 if any relevant product is in the first k results, else 0 (averaged over queries = hit-rate@k)."""
    return int(bool(set(ranked_ids[:k]) & set(relevant_ids)))
