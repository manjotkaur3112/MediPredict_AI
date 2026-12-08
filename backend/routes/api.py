"""API routes: /health, /model-info, /predict, and /compare."""
import math
import numbers

import pandas as pd
from flask import Blueprint, current_app, jsonify, request

api = Blueprint("api", __name__)

# name -> (allowed values or None, min, max, integer_only)
SCHEMA = {
    "age":      (None, 1, 120, True),
    "sex":      ({0, 1}, None, None, True),
    "cp":       ({0, 1, 2, 3}, None, None, True),
    "trestbps": (None, 50, 300, False),
    "chol":     (None, 100, 700, False),
    "fbs":      ({0, 1}, None, None, True),
    "restecg":  ({0, 1, 2}, None, None, True),
    "thalach":  (None, 40, 250, False),
    "exang":    ({0, 1}, None, None, True),
    "oldpeak":  (None, 0, 10, False),
    "slope":    ({0, 1, 2}, None, None, True),
    "ca":       ({0, 1, 2, 3}, None, None, True),
    "thal":     ({1, 2, 3}, None, None, True),
}
DISCLAIMER = "Educational decision-support prototype. Not a medical device; does not replace clinical judgement."


def validate(payload):
    """Return (clean_row_dict, errors)."""
    if not isinstance(payload, dict):
        return None, ["Request body must be a JSON object."]
    errors, row = [], {}
    for name, (allowed, lo, hi, int_only) in SCHEMA.items():
        if name not in payload:
            errors.append(f"'{name}' is required.")
            continue
        value = payload[name]
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            errors.append(f"'{name}' must be a number.")
            continue
        if int_only and float(value) != int(value):
            errors.append(f"'{name}' must be a whole number.")
            continue
        if allowed is not None and value not in allowed:
            errors.append(f"'{name}' must be one of {sorted(allowed)}.")
            continue
        if lo is not None and not (lo <= value <= hi):
            errors.append(f"'{name}' must be between {lo} and {hi}.")
            continue
        row[name] = float(value)
    extra = sorted(set(payload) - set(SCHEMA))
    if extra:
        errors.append(f"Unknown field(s): {extra}.")
    return (row if not errors else None), errors


def _logit(probability):
    probability = min(max(probability, 1e-6), 1 - 1e-6)
    return math.log(probability / (1 - probability))


def explain(model, row, probability, reference, top=5):
    """Estimate feature influence by replacing one value with its typical value."""
    if not reference:
        return []
    rows = []
    for name in SCHEMA:
        alternative = dict(row)
        alternative[name] = float(reference[name])
        rows.append(alternative)
    comparison_probabilities = model.predict_proba(pd.DataFrame(rows))[:, 1]
    raw = [
        (name, _logit(probability) - _logit(float(value)))
        for name, value in zip(SCHEMA, comparison_probabilities)
    ]
    total = sum(abs(value) for _, value in raw) or 1.0
    items = [
        {
            "feature": name,
            "value": row[name],
            "typical_value": float(reference[name]),
            "impact": round(value, 3),
            "share": round(abs(value) / total, 3),
            "direction": "raises risk" if value > 0 else "lowers risk",
        }
        for name, value in raw
        if abs(value) / total >= 0.03
    ]
    return sorted(items, key=lambda item: -abs(item["impact"]))[:top]


def risk_band(probability):
    return "low" if probability < 0.35 else "moderate" if probability < 0.65 else "high"


def _prediction_for_model(model_id, row):
    meta = current_app.config["META"]
    model = current_app.config["MODELS"][model_id]
    detail = current_app.config["MODEL_DETAILS"].get(model_id, {})
    probability = float(model.predict_proba(pd.DataFrame([row]))[0, 1])
    threshold = float(detail.get("threshold", meta.get("threshold", 0.5)))
    prediction = int(probability >= threshold)
    name = detail.get("name", meta.get("model_name", model_id.replace("_", " ").title()))
    return {
        "prediction": prediction,
        "label": "Heart disease likely" if prediction else "Heart disease unlikely",
        "probability_disease": round(probability, 4),
        "probability_no_disease": round(1 - probability, 4),
        "risk_level": risk_band(probability),
        "threshold": threshold,
        "explanation": explain(
            model, row, probability, detail.get("reference", meta.get("reference"))
        ),
        "model": {
            "id": model_id,
            "name": name,
            "version": detail.get("version", meta.get("model_version")),
            "test_metrics": detail.get("test_metrics", meta.get("test_metrics", {})),
        },
        "disclaimer": DISCLAIMER,
    }


@api.get("/api")
def index():
    return jsonify(
        service="MediPredict AI API",
        endpoints=["GET /health", "GET /model-info", "POST /predict", "POST /compare"],
    )


@api.get("/health")
def health():
    meta = current_app.config["META"]
    model_id = current_app.config["DEFAULT_MODEL_ID"]
    detail = current_app.config["MODEL_DETAILS"].get(model_id, {})
    return jsonify(
        status="ok",
        model_loaded=current_app.config.get("MODEL") is not None,
        model=detail.get("name", meta.get("model_name")),
        version=detail.get("version", meta.get("model_version")),
    )


@api.get("/model-info")
def model_info():
    meta = current_app.config["META"]
    details = current_app.config["MODEL_DETAILS"]
    default_id = current_app.config["DEFAULT_MODEL_ID"]
    default_detail = details.get(default_id, {})
    models = []
    for model_id in current_app.config["MODELS"]:
        detail = details.get(model_id, {})
        models.append({
            "id": model_id,
            "name": detail.get("name", model_id.replace("_", " ").title()),
            "test_metrics": detail.get("test_metrics", meta.get("test_metrics", {})),
        })
    response = {**meta, "default_model_id": default_id, "models": models}
    response.setdefault("model_name", default_detail.get("name", meta.get("model_name")))
    response.setdefault("test_metrics", default_detail.get("test_metrics", meta.get("test_metrics", {})))
    return jsonify(response)


@api.post("/predict")
def predict():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify(error="Invalid or missing JSON body.",
                       errors=["Send a JSON object with the 13 patient features."]), 400
    if not isinstance(payload, dict):
        return jsonify(error="Validation failed.",
                       errors=["Request body must be a JSON object."]), 400
    model_id = payload.get("model_id", current_app.config["DEFAULT_MODEL_ID"])
    if not isinstance(model_id, str) or model_id not in current_app.config["MODELS"]:
        return jsonify(error="Validation failed.",
                       errors=["Select one of the available models."]), 400
    row, errors = validate({key: value for key, value in payload.items() if key != "model_id"})
    if errors:
        return jsonify(error="Validation failed.", errors=errors), 400
    try:
        return jsonify(_prediction_for_model(model_id, row))
    except Exception as exc:
        current_app.logger.exception("prediction failed")
        return jsonify(error="Prediction failed.", detail=str(exc)), 500


@api.post("/compare")
def compare():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify(error="Invalid or missing JSON body.",
                       errors=["Send a JSON object with the 13 patient features."]), 400
    row, errors = validate(payload)
    if errors:
        return jsonify(error="Validation failed.", errors=errors), 400
    try:
        results = [
            _prediction_for_model(model_id, row)
            for model_id in current_app.config["MODELS"]
        ]
        return jsonify(results=results, disclaimer=DISCLAIMER)
    except Exception as exc:
        current_app.logger.exception("model comparison failed")
        return jsonify(error="Model comparison failed.", detail=str(exc)), 500
