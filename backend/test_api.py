"""Run:  pytest backend/test_api.py   (from the project root)"""
import sys
import io
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import app  # noqa: E402
import routes.api as api_routes  # noqa: E402

client = app.test_client()
GOOD = {"age": 58, "sex": 1, "cp": 0, "trestbps": 140, "chol": 230, "fbs": 0, "restecg": 1,
        "thalach": 120, "exang": 1, "oldpeak": 2.5, "slope": 1, "ca": 2, "thal": 3}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json["status"] == "ok" and r.json["model_loaded"]


def test_predict_ok():
    r = client.post("/predict", json=GOOD)
    assert r.status_code == 200
    assert 0 <= r.json["probability_disease"] <= 1 and r.json["prediction"] in (0, 1)
    assert abs(r.json["probability_disease"] + r.json["probability_no_disease"] - 1) < 1e-3


def test_predict_rejects_bad_input():
    assert client.post("/predict", json={**GOOD, "age": 250}).status_code == 400
    assert client.post("/predict", json={**GOOD, "sex": "male"}).status_code == 400
    assert client.post("/predict", json={**GOOD, "thal": 0}).status_code == 400
    assert client.post("/predict", json={k: v for k, v in GOOD.items() if k != "chol"}).status_code == 400
    assert client.post("/predict", data="not json", content_type="application/json").status_code == 400


def test_model_info():
    r = client.get("/model-info")
    assert r.status_code == 200 and "test_metrics" in r.json


def test_extract_report_text():
    report = b"Age: 58\nSex: 1\nResting blood pressure: 140 mmHg\nCholesterol: 230"
    r = client.post("/extract-report", data={"report": (io.BytesIO(report), "report.txt")})
    assert r.status_code == 200
    assert r.json["extracted"] == {"age": 58, "sex": 1, "trestbps": 140, "chol": 230}


def test_extract_report_json_and_reject_invalid_values():
    report = b'{"inputs":{"age":58,"sex":1,"chol":900}}'
    r = client.post("/extract-report", data={"report": (io.BytesIO(report), "report.json")})
    assert r.status_code == 200
    assert r.json["extracted"] == {"age": 58, "sex": 1}
    assert any("chol" in error for error in r.json["skipped"])


def test_extract_report_csv():
    report = b"Age,Resting blood pressure,Cholesterol\n58,140,230\n"
    r = client.post("/extract-report", data={"report": (io.BytesIO(report), "report.csv")})
    assert r.status_code == 200
    assert r.json["extracted"] == {"age": 58, "trestbps": 140, "chol": 230}


def test_extract_report_image(monkeypatch):
    image = Image.new("RGB", (4, 4), "white")
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")
    monkeypatch.setattr(
        api_routes.pytesseract,
        "image_to_string",
        lambda *_args, **_kwargs: "AGE (years) 58\nTotal Cholesterol 230 mg/dL\nResting BP .... 140 mm Hg",
    )
    r = client.post("/extract-report", data={"report": (io.BytesIO(image_bytes.getvalue()), "report.png")})
    assert r.status_code == 200
    assert r.json["extracted"] == {"age": 58, "chol": 230, "trestbps": 140}


def test_extract_report_image_requires_tesseract(monkeypatch):
    image = Image.new("RGB", (4, 4), "white")
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")

    def missing_tesseract(*_args, **_kwargs):
        raise api_routes.pytesseract.pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(api_routes.pytesseract, "image_to_string", missing_tesseract)
    r = client.post("/extract-report", data={"report": (io.BytesIO(image_bytes.getvalue()), "report.png")})
    assert r.status_code == 503
    assert "Tesseract OCR" in r.json["error"]


def test_extract_report_requires_supported_measurements():
    r = client.post("/extract-report", data={"report": (io.BytesIO(b"no measurements"), "report.txt")})
    assert r.status_code == 422


def test_extract_report_rejects_unsupported_file():
    r = client.post("/extract-report", data={"report": (io.BytesIO(b"anything"), "report.exe")})
    assert r.status_code == 422
