"""Churn risk scoring with out-of-time validation.

Training pools several monthly snapshots; validation uses a later snapshot
whose label window starts after every training label window ends, which is
how the score will be used: fitted on the past, applied to next quarter.
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from .features import CATEGORICAL, NUMERIC, label_window, snapshot

FEATURES = NUMERIC + CATEGORICAL


def make_model(name: str):
    prep = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ])
    if name == "logistic":
        return make_pipeline(prep, LogisticRegression(C=0.5, max_iter=2000))
    if name == "xgboost":
        return make_pipeline(prep, XGBClassifier(
            n_estimators=250, max_depth=3, learning_rate=0.05, subsample=0.8,
            colsample_bytree=0.8, eval_metric="logloss", n_jobs=4, random_state=0))
    raise KeyError(f"unknown model {name!r}")


def top_decile(y, p) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    k = max(1, int(round(len(p) * 0.1)))
    top = np.argsort(-p)[:k]
    rate = y[top].mean()
    return {"top10_churn_rate": float(rate), "top10_lift": float(rate / y.mean()),
            "top10_capture": float(y[top].sum() / y.sum())}


def evaluate(y, p) -> dict:
    return {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "brier": float(brier_score_loss(y, p)), "base_rate": float(np.mean(y)), **top_decile(y, p)}


def check_no_overlap(train_cutoffs: list[str], valid_cutoff: str, horizon: int) -> None:
    last_train_label = max(label_window(c, horizon)[1] for c in train_cutoffs)
    if pd.Period(last_train_label, "M") > pd.Period(valid_cutoff, "M"):
        raise ValueError(f"training labels run to {last_train_label}, after the validation cutoff "
                         f"{valid_cutoff}: the validation would see the future")


def train_and_validate(conn: sqlite3.Connection, train_cutoffs: list[str], valid_cutoff: str,
                       horizon: int = 3, models=("logistic", "xgboost")) -> dict:
    check_no_overlap(train_cutoffs, valid_cutoff, horizon)
    train = pd.concat([snapshot(conn, c, horizon) for c in train_cutoffs], ignore_index=True)
    valid = snapshot(conn, valid_cutoff, horizon)
    results, fitted, preds = {}, {}, valid[["customer_id", "churned"]].copy()
    for name in models:
        model = make_model(name).fit(train[FEATURES], train["churned"])
        p = model.predict_proba(valid[FEATURES])[:, 1]
        results[name] = evaluate(valid["churned"], p)
        fitted[name], preds[name] = model, p
    board = pd.DataFrame(results).T.sort_values("pr_auc", ascending=False)
    best = board.index[0]
    return {"leaderboard": board, "best": best, "model": fitted[best], "models": fitted,
            "validation": preds, "train_rows": len(train), "valid_rows": len(valid)}


def score(model, snap: pd.DataFrame) -> pd.Series:
    return pd.Series(model.predict_proba(snap[FEATURES])[:, 1], index=snap.index, name="risk")


def calibration_table(y, p, bins: int = 5) -> pd.DataFrame:
    df = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), bins, labels=False)
    return df.groupby("bin").agg(predicted=("p", "mean"), actual=("y", "mean"), customers=("y", "size")).reset_index()
