"""API routes: /health, /model-info, /predict."""
import csv
import io
import json
import math
import numbers
import os
import re
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, jsonify, request
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
import pytesseract

tesseract_cmd = os.getenv("TESSERACT_CMD")
if not tesseract_cmd and os.name == "nt":
    tesseract_paths = (
        Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
    )
    tesseract_cmd = next((str(path) for path in tesseract_paths if path.is_file()), None)
if tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

api = Blueprint("api", __name__)
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "tif", "tiff", "webp"}
MAX_IMAGE_PIXELS = 25_000_000


class ReportOcrUnavailable(Exception):
    """Raised when image OCR is requested but Tesseract is not installed."""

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
REPORT_ALIASES = {
    "age": ("age", "patient age", "age years"),
    "sex": ("sex", "gender"),
    "cp": ("cp", "chest pain type", "chest pain"),
    "trestbps": ("trestbps", "resting blood pressure", "resting bp", "blood pressure", "systolic blood pressure", "bp"),
    "chol": ("chol", "cholesterol", "serum cholesterol", "total cholesterol", "cholesterol total"),
    "fbs": ("fbs", "fasting blood sugar", "fasting glucose", "glucose"),
    "restecg": ("restecg", "resting ecg", "resting electrocardiographic"),
    "thalach": ("thalach", "maximum heart rate", "max heart rate"),
    "exang": ("exang", "exercise induced angina", "exercise-induced angina"),
    "oldpeak": ("oldpeak", "st depression", "st depression oldpeak"),
    "slope": ("slope", "slope of peak st segment"),
    "ca": ("ca", "major vessels"),
    "thal": ("thal", "thalassemia"),
}
REPORT_ALIAS_LOOKUP = {
    re.sub(r"[^a-z0-9]", "", alias.lower()): name
    for name, aliases in REPORT_ALIASES.items()
    for alias in aliases
}
REPORT_TEXT_PATTERNS = []
for field, aliases in REPORT_ALIASES.items():
    for alias in aliases:
        words = re.findall(r"[a-z0-9]+", alias.lower())
        label = r"[\s._/-]+".join(map(re.escape, words))
        REPORT_TEXT_PATTERNS.append((
            field,
            re.compile(
                rf"(?<![a-z0-9]){label}(?![a-z0-9])"
                r"(?:\s*\([^)\r\n]{1,32}\)|\s+(?:mg\s*/\s*dl|mm\s*hg|bpm|years?|yrs?))?"
                r"\s*(?::|=|[-–—]|\.{2,}|\s)\s*([+-]?\d+(?:\.\d+)?)\b",
                re.IGNORECASE,
            ),
        ))


def validate(payload):
    """Return (clean_row_dict, errors)."""
    if not isinstance(payload, dict):
        return None, ["Request body must be a JSON object."]
    errors, row = [], {}
    for name, (allowed, lo, hi, int_only) in SCHEMA.items():
        if name not in payload:
            errors.append(f"'{name}' is required.")
            continue
        v = payload[name]
        if isinstance(v, bool) or not isinstance(v, numbers.Real):
            errors.append(f"'{name}' must be a number.")
            continue
        if int_only and float(v) != int(v):
            errors.append(f"'{name}' must be a whole number.")
            continue
        if allowed is not None and v not in allowed:
            errors.append(f"'{name}' must be one of {sorted(allowed)}.")
            continue
        if lo is not None and not (lo <= v <= hi):
            errors.append(f"'{name}' must be between {lo} and {hi}.")
            continue
        row[name] = float(v)
    extra = sorted(set(payload) - set(SCHEMA))
    if extra:
        errors.append(f"Unknown field(s): {extra}.")
    return (row if not errors else None), errors


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def explain(model, row, p, reference, top=5):
    """Occlusion-style insight: set one input at a time to the typical (reference) patient value and
    measure the change in log-odds of disease. Positive impact = this value pushes the risk up."""
    if not reference:
        return []
    rows = []
    for name in SCHEMA:
        alt = dict(row)
        alt[name] = float(reference[name])
        rows.append(alt)
    q = model.predict_proba(pd.DataFrame(rows))[:, 1]
    raw = [(n, _logit(p) - _logit(float(qi))) for n, qi in zip(SCHEMA, q)]
    total = sum(abs(v) for _, v in raw) or 1.0
    items = [{"feature": n, "value": row[n], "typical_value": float(reference[n]), "impact": round(v, 3),
              "share": round(abs(v) / total, 3), "direction": "raises risk" if v > 0 else "lowers risk"}
             for n, v in raw if abs(v) / total >= 0.03]
    return sorted(items, key=lambda i: -abs(i["impact"]))[:top]


def risk_band(p):
    return "low" if p < 0.35 else "moderate" if p < 0.65 else "high"


def _normalized_label(label):
    return re.sub(r"[^a-z0-9]", "", str(label).lower())


def _extract_report_values(file):
    filename = file.filename or ""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    content = file.read()
    if not content:
        return None, ["The uploaded report is empty."]
    if extension == "pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                return None, ["Password-protected PDF reports are not supported."]
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            current_app.logger.info("Unable to read uploaded PDF report: %s", exc)
            return None, ["Could not read the PDF. Try a text-based PDF or upload a TXT, CSV, or JSON report."]
    elif extension in {"txt", "csv", "json"}:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None, ["The report must be UTF-8 encoded."]
    elif extension in IMAGE_EXTENSIONS:
        try:
            with Image.open(io.BytesIO(content)) as source:
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    return None, ["The image dimensions are too large. Use an image under 25 megapixels."]
                image = ImageOps.exif_transpose(source).convert("RGB")
            text = pytesseract.image_to_string(image, lang="eng")
        except pytesseract.pytesseract.TesseractNotFoundError as exc:
            current_app.logger.error("Tesseract OCR is not installed or is not on PATH.")
            raise ReportOcrUnavailable from exc
        except pytesseract.pytesseract.TesseractError as exc:
            current_app.logger.warning("Unable to OCR uploaded report image: %s", exc)
            return None, ["Could not extract text from the image. Try a clearer image or enter the values manually."]
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            return None, ["The uploaded file is not a readable image."]
    else:
        return None, ["Supported report formats are PDF, TXT, CSV, JSON, PNG, JPG, TIFF, BMP, and WEBP."]

    if extension == "json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None, ["The JSON report is invalid."]
        if not isinstance(data, dict):
            return None, ["The JSON report must contain an object of measurements."]
        source = data.get("inputs", data)
        if not isinstance(source, dict):
            return None, ["The JSON report's 'inputs' value must be an object."]
        candidates = {
            REPORT_ALIAS_LOOKUP[_normalized_label(key)]: value
            for key, value in source.items()
            if _normalized_label(key) in REPORT_ALIAS_LOOKUP
        }
    elif extension == "csv":
        try:
            rows = csv.DictReader(io.StringIO(text))
            first_row = next(rows, None)
        except csv.Error:
            return None, ["The CSV report could not be read."]
        if not first_row:
            return None, ["The CSV report must include column headers and one data row."]
        candidates = {
            REPORT_ALIAS_LOOKUP[_normalized_label(key)]: value
            for key, value in first_row.items()
            if key and _normalized_label(key) in REPORT_ALIAS_LOOKUP
        }
    else:
        candidates = {}
        for line in text.splitlines():
            for field, pattern in REPORT_TEXT_PATTERNS:
                match = pattern.search(line)
                if match:
                    candidates[field] = match.group(1)

    extracted, errors = {}, []
    for name, value in candidates.items():
        if isinstance(value, bool):
            errors.append(f"'{name}' was skipped because its value is not numeric.")
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            errors.append(f"'{name}' was skipped because its value is not numeric.")
            continue
        allowed, lo, hi, int_only = SCHEMA[name]
        if not math.isfinite(number):
            errors.append(f"'{name}' was skipped because its value is not finite.")
        elif int_only and number != int(number):
            errors.append(f"'{name}' was skipped because it must be a whole number.")
        elif allowed is not None and number not in allowed:
            errors.append(f"'{name}' was skipped because it is outside the supported categories.")
        elif lo is not None and not lo <= number <= hi:
            errors.append(f"'{name}' was skipped because it is outside the supported range.")
        else:
            extracted[name] = number
    if not extracted:
        errors.append("No supported numeric measurements were found. This extractor recognizes labeled model inputs such as age, blood pressure, cholesterol, and heart rate; check the report labels and image clarity.")
    return extracted, errors


@api.get("/api")
def index():
    return jsonify(service="MediPredict AI API", endpoints=["GET /health", "GET /model-info", "POST /predict", "POST /extract-report"])


@api.get("/health")
def health():
    meta = current_app.config["META"]
    return jsonify(status="ok", model_loaded=current_app.config.get("MODEL") is not None,
                   model=meta.get("model_name"), version=meta.get("model_version"))


@api.get("/model-info")
def model_info():
    return jsonify(current_app.config["META"])


@api.post("/extract-report")
def extract_report():
    report = request.files.get("report")
    if report is None:
        return jsonify(error="Report file is required."), 400
    try:
        extracted, errors = _extract_report_values(report)
    except ReportOcrUnavailable:
        return jsonify(error="Image OCR is not configured. Install Tesseract OCR or upload a text-based report."), 503
    if not extracted:
        return jsonify(error="No supported measurements could be extracted.", errors=errors), 422
    return jsonify(extracted=extracted, skipped=errors,
                   message="Review every extracted value and complete missing fields before predicting.")


@api.post("/predict")
def predict():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify(error="Invalid or missing JSON body.", errors=["Send a JSON object with the 13 patient features."]), 400
    row, errors = validate(payload)
    if errors:
        return jsonify(error="Validation failed.", errors=errors), 400
    try:
        meta = current_app.config["META"]
        p = float(current_app.config["MODEL"].predict_proba(pd.DataFrame([row]))[0, 1])
        thr = float(meta.get("threshold", 0.5))
        pred = int(p >= thr)
        return jsonify(prediction=pred,
                       label="Heart disease likely" if pred else "Heart disease unlikely",
                       probability_disease=round(p, 4), probability_no_disease=round(1 - p, 4),
                       risk_level=risk_band(p), threshold=thr,
                       explanation=explain(current_app.config["MODEL"], row, p, meta.get("reference")),
                       model={"name": meta.get("model_name"), "version": meta.get("model_version")},
                       disclaimer=DISCLAIMER)
    except Exception as exc:                                    # unexpected failure -> structured 500
        current_app.logger.exception("prediction failed")
        return jsonify(error="Prediction failed.", detail=str(exc)), 500
