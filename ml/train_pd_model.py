"""Train a probability-of-default (PD) model on dim_account and write scores to DuckDB.

Target: defaulted_next_month (Oct 2005). Features: the account's 6-month behaviour
from dbt plus static attributes. Two models are compared with stratified 5-fold
cross-validation; every account gets an out-of-fold PD, so no account is scored by
a model that was trained on it.

As a second check, the champion is also refitted on an 80% split and scored on a 20%
holdout it never saw, with a bootstrap 95% confidence interval for holdout AUC and the
train-vs-holdout gap as an overfitting check.

Outputs (schema ml): pd_scores, model_metrics, model_validation, decile_table, feature_effects.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "credit_risk.duckdb"
SEED = 42

NUMERIC = [
    "credit_limit", "age", "worst_repay_status_6m", "months_delinquent_6m",
    "avg_utilization_6m", "latest_utilization", "latest_repay_status",
    "avg_payment_ratio_6m", "bill_trend_per_month",
]
# Sex and marital status are deliberately left out: they are protected attributes
# under fair-lending rules (e.g. US ECOA / Reg B), and a bank model must not use them.
CATEGORICAL = ["education"]
TARGET = "defaulted_next_month"

# Scorecard scaling: 600 points at 50:1 good:bad odds, 20 points to double the odds.
BASE_SCORE, BASE_ODDS, PDO = 600, 50, 20
# Risk grades by PD (upper bounds).
GRADES = [(0.05, "A"), (0.10, "B"), (0.20, "C"), (0.40, "D"), (1.01, "E")]


def ks_statistic(y: np.ndarray, p: np.ndarray) -> float:
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def to_score(pd_: np.ndarray) -> np.ndarray:
    factor = PDO / np.log(2)
    offset = BASE_SCORE - factor * np.log(BASE_ODDS)
    p = np.clip(pd_, 1e-6, 1 - 1e-6)
    return np.round(offset + factor * np.log((1 - p) / p)).astype(int)


def grade(p: float) -> str:
    return next(g for upper, g in GRADES if p < upper)


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    df = con.execute("select * from marts.dim_account order by account_id").df()
    X, y = df[NUMERIC + CATEGORICAL], df[TARGET].astype(int).to_numpy()

    prep = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", drop="first"), CATEGORICAL),
    ])
    models = {
        "logistic_regression": Pipeline([("prep", prep), ("clf", LogisticRegression(max_iter=2000))]),
        "gradient_boosting": Pipeline([
            ("prep", prep),
            ("clf", HistGradientBoostingClassifier(
                max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                l2_regularization=1.0, random_state=SEED)),
        ]),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    oof, rows = {}, []
    for name, model in models.items():
        p = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
        oof[name] = p
        auc = roc_auc_score(y, p)
        rows.append({
            "model": name, "auc": auc, "gini": 2 * auc - 1,
            "ks": ks_statistic(y, p), "brier": brier_score_loss(y, p),
            "default_rate": y.mean(), "n_accounts": len(y),
        })
    metrics = pd.DataFrame(rows).sort_values("auc", ascending=False)
    champion = metrics.iloc[0]["model"]
    metrics["is_champion"] = metrics["model"] == champion
    print(metrics.to_string(index=False))

    # Holdout validation of the champion.
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=7)
    fitted = models[champion].fit(X_tr, y_tr)
    p_tr, p_te = fitted.predict_proba(X_tr)[:, 1], fitted.predict_proba(X_te)[:, 1]
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(1000):
        idx = rng.integers(0, len(y_te), len(y_te))
        boot.append(roc_auc_score(y_te[idx], p_te[idx]))
    validation = pd.DataFrame([{
        "model": champion, "train_auc": roc_auc_score(y_tr, p_tr),
        "holdout_auc": roc_auc_score(y_te, p_te),
        "holdout_auc_ci_low": np.percentile(boot, 2.5),
        "holdout_auc_ci_high": np.percentile(boot, 97.5),
        "holdout_ks": ks_statistic(y_te, p_te), "holdout_n": len(y_te),
    }])
    validation["overfit_gap"] = validation["train_auc"] - validation["holdout_auc"]
    print("\n" + validation.round(4).to_string(index=False))

    pd_ = oof[champion]
    scores = pd.DataFrame({
        "account_id": df["account_id"],
        "pd": pd_,
        "score": to_score(pd_),
        "risk_grade": [grade(v) for v in pd_],
        "model": champion,
    })

    # Decile (gains) table: how many defaulters sit in the riskiest slices.
    d = pd.DataFrame({"pd": pd_, "y": y})
    d["decile"] = pd.qcut(d["pd"].rank(method="first", ascending=False), 10, labels=range(1, 11)).astype(int)
    dec = d.groupby("decile").agg(accounts=("y", "size"), defaults=("y", "sum"),
                                  avg_pd=("pd", "mean"), min_pd=("pd", "min")).reset_index()
    dec["default_rate"] = dec["defaults"] / dec["accounts"]
    dec["cum_capture"] = dec["defaults"].cumsum() / dec["defaults"].sum()

    # Interpretable effects from the logistic model, fitted on all data.
    lr = models["logistic_regression"].fit(X, y)
    names = lr.named_steps["prep"].get_feature_names_out()
    effects = pd.DataFrame({
        "feature": [n.split("__", 1)[1] for n in names],
        "coefficient": lr.named_steps["clf"].coef_[0],
    })
    effects["odds_ratio_per_unit"] = np.exp(effects["coefficient"])
    effects = effects.reindex(effects["coefficient"].abs().sort_values(ascending=False).index)

    con.execute("create schema if not exists ml")
    for tbl, frame in {"pd_scores": scores, "model_metrics": metrics, "model_validation": validation,
                       "decile_table": dec, "feature_effects": effects}.items():
        con.register("tmp_df", frame)
        con.execute(f"create or replace table ml.{tbl} as select * from tmp_df")
        con.unregister("tmp_df")
    con.close()
    print(f"\nChampion: {champion}. Top 2 deciles capture {dec['cum_capture'].iloc[1]:.0%} of defaults.")


if __name__ == "__main__":
    main()
