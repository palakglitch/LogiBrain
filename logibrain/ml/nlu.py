"""Intent classifier for the assistant: TF-IDF features + Logistic Regression (scikit-learn).
It is trained in a moment from ml/intents.py the first time it is needed."""
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline, make_union

from ml.intents import INTENTS

MIN_CONFIDENCE = 0.30
ID_RE = re.compile(r"\b[a-z]{2}\d{6,10}\b")

_pipe = None
_stats = None


def clean(text):
    text = text.lower()
    text = ID_RE.sub(" ", text)          # a tracking ID says WHICH parcel, not WHAT is asked
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return " ".join(text.split())


def _new_pipeline():
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
    )
    return Pipeline([("tfidf", features), ("clf", LogisticRegression(C=20, max_iter=2000))])


def _data():
    X, y = [], []
    for intent, phrases in INTENTS.items():
        for p in phrases:
            X.append(clean(p))
            y.append(intent)
    return X, y


def _model():
    global _pipe
    if _pipe is None:
        X, y = _data()
        _pipe = _new_pipeline().fit(X, y)
    return _pipe


def classify(text):
    """Returns (intent, confidence). Low confidence means 'not sure'."""
    pipe = _model()
    cleaned = clean(text)
    if not cleaned and ID_RE.search(text.lower()):
        return "where_parcel", 1.0            # the message is only a tracking ID
    proba = pipe.predict_proba([cleaned or "x"])[0]
    i = int(np.argmax(proba))
    return pipe.classes_[i], float(proba[i])


def evaluate():
    """5-fold cross-validated accuracy on the training phrases (cached)."""
    global _stats
    if _stats is None:
        X, y = _data()
        scores = cross_val_score(_new_pipeline(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=42))
        _stats = {"phrases": len(X), "intents": len(set(y)), "cv_accuracy": round(float(scores.mean()), 3)}
    return _stats
