"""Shared sparse text baseline for supervised classification experiments."""

from collections.abc import Callable

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


SEED = 42


def build_text_classifier(normalize: Callable[[str], str]) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            preprocessor=normalize, lowercase=False,
            token_pattern=r"(?u)\b\w+\b", ngram_range=(1, 2), norm="l2",
        )),
        ("classifier", LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=SEED)),
    ])
