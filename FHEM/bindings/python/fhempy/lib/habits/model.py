"""A habit which depends on many context values at once: a sparse logistic
regression over all values, P(hit | context) = sigmoid(b + sum w_i x_i).

Hard conditions ("only if lux <= 40 and it is dark") are readable and run in
FHEM itself, but a few of them can't describe a habit which depends on many
values a little each. The model weighs all values at the same time. The L1
penalty (lasso) sets the weight of every value which doesn't help to 0, so
with few observations only the strongest values count and more come in with
more data.

Thousands of readings are too many to fit on a Pi and most of them have
nothing to do with the habit: the candidates are the values with the highest
information gain (conditions.feature_splits), each value is encoded as one
number (numeric values standardized, text values as "is <value>")."""

import math
import operator

from . import conditions

# values the model looks at, the best by information gain
MAX_FEATURES = 40
# penalties tried, chosen by cross validation
PENALTIES = (0.2, 0.1, 0.05, 0.02, 0.01)
ITERATIONS = 80
FOLDS = 3
STEP = 0.5
THRESHOLD = 0.5


def _sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def _encoders(observations, excluded, splits=None):
    if splits is None:
        splits = conditions.feature_splits(observations, excluded)
    encoders = []
    for split in splits:
        if split["gain"] <= 0:
            continue
        name = split["f"]
        if split["op"] in ("<=", ">"):
            values = [
                f[name]
                for _, f in observations
                if isinstance(f.get(name), (int, float))
            ]
            mean = sum(values) / len(values)
            std = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))
            if std <= 0:
                continue
            encoders.append({"f": name, "kind": "num", "mean": mean, "std": std})
        else:
            encoders.append({"f": name, "kind": "eq", "v": str(split["v"])})
        if len(encoders) >= MAX_FEATURES:
            break
    return encoders


def encode(encoder, features):
    """the value as number, a missing value is 0 (the mean)"""
    value = features.get(encoder["f"])
    if value is None:
        return 0.0
    if encoder["kind"] == "num":
        if not isinstance(value, (int, float)):
            return 0.0
        # far outliers don't dominate
        z = (value - encoder["mean"]) / encoder["std"]
        return max(-4.0, min(4.0, z))
    return 1.0 if str(value) == encoder["v"] else 0.0


def _fit(rows, outcomes, penalty, start=None):
    """proximal gradient descent (ISTA), the bias isn't penalized; start:
    (bias, weights) of a stronger penalty (warm start). Column wise, only
    the values with a weight count for the prediction: fast enough in pure
    Python on a Pi."""
    n = len(rows)
    width = len(rows[0]) if rows else 0
    columns = [list(column) for column in zip(*rows)]
    if start is None:
        rate = sum(outcomes) / n
        rate = min(max(rate, 0.01), 0.99)
        bias, weights = math.log(rate / (1 - rate)), [0.0] * width
    else:
        bias, weights = start[0], list(start[1])
    shrink = STEP * penalty
    for _ in range(ITERATIONS):
        z = [bias] * n
        for w, column in zip(weights, columns):
            if w:
                z = list(map(lambda a, x, w=w: a + w * x, z, column))
        errors = [_sigmoid(value) - y for value, y in zip(z, outcomes)]
        bias -= STEP * sum(errors) / n
        for j, column in enumerate(columns):
            w = weights[j] - STEP * sum(map(operator.mul, errors, column)) / n
            # soft thresholding: small weights become exactly 0
            weights[j] = math.copysign(max(abs(w) - shrink, 0.0), w)
    return bias, weights


def probability(model, features):
    z = model["bias"] + sum(
        item["w"] * encode(item, features) for item in model["features"]
    )
    return _sigmoid(z)


def predicts(model, features):
    return probability(model, features) >= model.get("threshold", THRESHOLD)


def _path(rows, outcomes):
    """the fits of all penalties, strongest first (warm started)"""
    fits = []
    start = None
    for penalty in PENALTIES:
        start = _fit(rows, outcomes, penalty, start)
        fits.append(start)
    return fits


def _log_loss(bias, weights, rows, outcomes):
    loss = 0.0
    for row, y in zip(rows, outcomes):
        p = _sigmoid(bias + sum(w * x for w, x in zip(weights, row)))
        p = min(max(p, 1e-6), 1 - 1e-6)
        loss -= math.log(p) if y else math.log(1 - p)
    return loss


def _cross_validated(rows, outcomes):
    """index of the penalty with the lowest log loss on held out
    observations (k-fold cross validation): strong enough that values which
    only fit by chance get 0"""
    losses = [0.0] * len(PENALTIES)
    for fold in range(FOLDS):
        train = [i for i in range(len(rows)) if i % FOLDS != fold]
        test = [i for i in range(len(rows)) if i % FOLDS == fold]
        train_outcomes = [outcomes[i] for i in train]
        if not test or sum(train_outcomes) in (0, len(train_outcomes)):
            continue
        fits = _path([rows[i] for i in train], train_outcomes)
        for index, (bias, weights) in enumerate(fits):
            losses[index] += _log_loss(
                bias, weights, [rows[i] for i in test], [outcomes[i] for i in test]
            )
    best = min(losses)
    # the strongest penalty within 1 % of the best: as few values as possible
    return next(i for i, loss in enumerate(losses) if loss <= best * 1.01)


def learn(training, validation, excluded, splits=None):
    """the model of the training observations, the penalty chosen by cross
    validation; it has to predict all hits of the validation observations
    (new data), None otherwise"""
    if not training:
        return None
    encoders = _encoders(training, excluded, splits)
    if not encoders:
        return None
    rows = [[encode(e, f) for e in encoders] for _, f in training]
    outcomes = [y for y, _ in training]
    bias, weights = _path(rows, outcomes)[_cross_validated(rows, outcomes)]
    used = [dict(e, w=round(w, 4)) for e, w in zip(encoders, weights) if w]
    if not used:
        return None
    model = {"bias": round(bias, 4), "features": used, "threshold": THRESHOLD}
    if all(predicts(model, f) for y, f in validation if y):
        return model
    return None


def importance(model, limit=None):
    """share of each value in the decision: |weight| of the standardized
    value, in percent of all"""
    total = sum(abs(item["w"]) for item in model["features"]) or 1.0
    items = sorted(model["features"], key=lambda item: -abs(item["w"]))
    result = [dict(item, share=abs(item["w"]) / total) for item in items]
    return result[:limit] if limit else result
