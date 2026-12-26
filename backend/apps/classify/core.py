"""Algorithm 5: Naive Bayes category check and price check (pure Python, no Django).

Category: multinomial Naive Bayes on the words of title + description.
    P(c | x)  ~  P(c) * prod_w P(w | c) ^ count(w, x)
    P(c)      =  docs in c / all docs
    P(w | c)  =  (count(w, c) + alpha) / (words in c + alpha * |V|)        (Laplace smoothing)
Computed with logarithms (adding logs instead of multiplying tiny numbers), then turned back
into probabilities that add up to 1 (softmax over the log scores).

Price: per category, the mean and standard deviation of log(price).
    z = (log(price) - mean) / std ;  flagged when |z| > limit (3)
    usual range = exp(mean - k * std) .. exp(mean + k * std)   (k = 2 for display)
Log, because prices are skewed: Rs. 500 and Rs. 5,000 are as far apart as Rs. 5,000 and Rs. 50,000.
"""
import math
import random
from collections import Counter

from apps.search.core import tokens as split_words

STOP = {"and", "the", "for", "with", "of", "in", "a", "an", "to", "is", "on", "by", "or"}


# ---------- words ----------

def words(title, description=""):
    """Lower-case words of title and description, without one-letter words and stop words."""
    return [w for w in split_words(f"{title} {description or ''}") if len(w) > 1 and w not in STOP]


# ---------- Naive Bayes ----------

def train(docs, alpha=1.0):
    """docs = [(words, label)]. Returns the counts the classifier needs:
    {doc_count[c], word_count[c][w], total[c], vocab, docs, alpha}."""
    doc_count, word_count, total = Counter(), {}, Counter()
    vocab = set()
    for ws, label in docs:
        doc_count[label] += 1
        counts = word_count.setdefault(label, Counter())
        counts.update(ws)
        total[label] += len(ws)
        vocab.update(ws)
    return {"doc_count": doc_count, "word_count": word_count, "total": total,
            "vocab": vocab, "docs": sum(doc_count.values()), "alpha": alpha}


def log_prior(model, c):
    """log P(c) = log(docs in c / all docs)"""
    return math.log(model["doc_count"][c] / model["docs"])


def log_likelihood(model, c, w):
    """log P(w | c) with Laplace smoothing: a word never seen in c still gets alpha, not zero."""
    a = model["alpha"]
    return math.log((model["word_count"][c][w] + a) / (model["total"][c] + a * len(model["vocab"])))


def log_scores(model, ws):
    """log P(c) + sum over the words of log P(w | c), for every category.
    Words never seen in training are skipped (they say nothing about any category)."""
    known = [w for w in ws if w in model["vocab"]]
    return {c: log_prior(model, c) + sum(log_likelihood(model, c, w) for w in known)
            for c in model["doc_count"]}


def softmax(logs):
    """exp(l_c - max) / sum: log scores back to probabilities that add up to 1."""
    if not logs:
        return {}
    top = max(logs.values())
    ex = {c: math.exp(l - top) for c, l in logs.items()}
    s = sum(ex.values())
    return {c: v / s for c, v in ex.items()}


def predict(model, ws):
    """[(category, probability)] best first."""
    probs = softmax(log_scores(model, ws))
    return sorted(probs.items(), key=lambda kv: (-kv[1], str(kv[0])))


def category_flag(chosen, ranked, top_n=2, min_confidence=0.70, runner_up_min=0.0):
    """Flag when the vendor's category is not in the top_n AND the classifier is sure
    (top probability >= min_confidence). An unsure classifier never flags.
    runner_up_min: a place below the first counts only with at least this probability
    (99.8% phone, 0.1% clothing: clothing is 'second' but has no real chance)."""
    if not ranked:
        return False
    best, best_p = ranked[0]
    plausible = [c for c, p in ranked[:top_n] if c == best or p >= runner_up_min]
    return chosen not in plausible and best_p >= min_confidence


# ---------- price ----------

def log_price_stats(prices):
    """(n, mean, std) of log(price); std is the population standard deviation."""
    logs = [math.log(p) for p in prices if p > 0]
    n = len(logs)
    if n == 0:
        return 0, 0.0, 0.0
    mean = sum(logs) / n
    var = sum((x - mean) ** 2 for x in logs) / n
    return n, mean, math.sqrt(var)


def stats_from_sums(n, s, ss):
    """Same (n, mean, std) from running sums s = sum(x), ss = sum(x^2): var = ss/n - mean^2.
    Lets a product be left out of its own category's numbers by subtracting it."""
    if n <= 0:
        return 0, 0.0, 0.0
    mean = s / n
    return n, mean, math.sqrt(max(ss / n - mean * mean, 0.0))


def z_score(price, mean, std):
    """z = (log(price) - mean) / std ; 0 when there is no spread."""
    if std <= 0 or price <= 0:
        return 0.0
    return (math.log(price) - mean) / std


def usual_range(mean, std, k=2.0):
    """exp(mean - k*std) .. exp(mean + k*std), rounded to a 'nice' number for display."""
    return nice(math.exp(mean - k * std)), nice(math.exp(mean + k * std))


def nice(x):
    """Round to 2 significant digits: 14,873 -> 15,000; 487 -> 490."""
    if x <= 0:
        return 0
    step = 10 ** max(int(math.floor(math.log10(x))) - 1, 0)
    return int(round(x / step) * step)


def price_flag(z, limit=3.0):
    return abs(z) > limit


# ---------- evaluation helpers ----------

def split(items, test_share, seed):
    """Shuffle with a fixed seed and cut: (train, test). Same seed, same split."""
    items = list(items)
    random.Random(seed).shuffle(items)
    cut = int(round(len(items) * (1 - test_share)))
    return items[:cut], items[cut:]


def accuracy(pairs):
    """pairs = [(true, predicted)]: share that are equal."""
    return sum(1 for t, p in pairs if t == p) / len(pairs) if pairs else 0.0


def confusion(pairs, labels):
    """matrix[i][j] = test products of labels[i] predicted as labels[j]."""
    index = {l: i for i, l in enumerate(labels)}
    m = [[0] * len(labels) for _ in labels]
    for t, p in pairs:
        if t in index and p in index:
            m[index[t]][index[p]] += 1
    return m


def precision_recall(results):
    """results = [(is_outlier, flagged)]. precision = TP/(TP+FP), recall = TP/(TP+FN)."""
    tp = sum(1 for o, f in results if o and f)
    fp = sum(1 for o, f in results if not o and f)
    fn = sum(1 for o, f in results if o and not f)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return precision, recall
