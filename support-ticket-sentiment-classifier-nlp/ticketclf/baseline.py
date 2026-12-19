"""TF-IDF + logistic regression baseline, one classifier per label."""
from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .text import tokenize

TASKS = ("sentiment", "urgency")


def _make_pipeline(C: float = 4.0) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(tokenizer=tokenize, lowercase=False, token_pattern=None,
                                  ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced")),
    ])


class BaselineClassifier:
    name = "baseline"

    def __init__(self, C: float = 4.0):
        self.C = C

    def fit(self, train_df, val_df=None) -> "BaselineClassifier":
        self.models_ = {t: _make_pipeline(self.C).fit(train_df["text"], train_df[t]) for t in TASKS}
        return self

    def predict(self, texts) -> dict[str, list[str]]:
        return {t: list(m.predict(list(texts))) for t, m in self.models_.items()}

    def predict_proba(self, texts) -> dict[str, list[dict[str, float]]]:
        out = {}
        for t, m in self.models_.items():
            probs = m.predict_proba(list(texts))
            out[t] = [dict(zip(m.classes_, map(float, p))) for p in probs]
        return out
