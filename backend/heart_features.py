"""Shared feature-engineering + preprocessing code.

This module is imported by BOTH the training notebook and the Flask API, so the
saved ``model_pipeline.joblib`` can be un-pickled and the exact same
preprocessing is applied at training time and inference time.
"""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

RAW_FEATURES = ["age", "sex", "cp", "trestbps", "chol", "fbs", "restecg",
                "thalach", "exang", "oldpeak", "slope", "ca", "thal"]

CONTINUOUS = ["age", "trestbps", "chol", "thalach", "oldpeak", "ca", "hr_pct_max"]
NOMINAL = ["cp", "restecg", "slope", "thal"]
BINARY = ["sex", "fbs", "exang", "chol_high", "bp_high", "st_depressed"]


class HeartFeatureEngineer(BaseEstimator, TransformerMixin):
    """Fix invalid codes, derive features, optionally drop columns."""

    def __init__(self, add_features=True, drop_cols=None):
        self.add_features = add_features
        self.drop_cols = drop_cols

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = pd.DataFrame(X).copy()
        # Invalid codes in this dataset version: ca == 4 and thal == 0 are placeholders for "missing".
        X["ca"] = X["ca"].where(X["ca"] <= 3, np.nan)
        X["thal"] = X["thal"].where(X["thal"] != 0, np.nan)
        if self.add_features:
            X["hr_pct_max"] = X["thalach"] / (220 - X["age"])      # fraction of age-predicted max HR achieved
            X["chol_high"] = (X["chol"] >= 240).astype(float)       # high cholesterol flag
            X["bp_high"] = (X["trestbps"] >= 140).astype(float)     # resting BP in hypertensive range
            X["st_depressed"] = (X["oldpeak"] > 0).astype(float)    # any exercise-induced ST depression
        if self.drop_cols:
            X = X.drop(columns=list(self.drop_cols), errors="ignore")
        return X


def build_pipeline(estimator, drop_cols=None, add_features=True):
    """Full pipeline: feature engineering -> imputation/encoding/scaling -> estimator."""
    drop = set(drop_cols or [])
    derived = {"hr_pct_max", "chol_high", "bp_high", "st_depressed"}
    keep = lambda c: c not in drop and (add_features or c not in derived)
    pre = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]),
         [c for c in CONTINUOUS if keep(c)]),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                          ("oh", OneHotEncoder(handle_unknown="ignore"))]),
         [c for c in NOMINAL if keep(c)]),
        ("bin", SimpleImputer(strategy="most_frequent"), [c for c in BINARY if keep(c)]),
    ], verbose_feature_names_out=False)
    return Pipeline([("fe", HeartFeatureEngineer(add_features=add_features, drop_cols=list(drop))),
                     ("pre", pre), ("model", estimator)])
