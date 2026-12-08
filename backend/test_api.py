"""Run: pytest backend/test_api.py (from the project root)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import app  # noqa: E402

client = app.test_client()
GOOD = {
    "age": 58, "sex": 1, "cp": 0, "trestbps": 140, "chol": 230, "fbs": 0,
    "restecg": 1, "thalach": 120, "exang": 1, "oldpeak": 2.5, "slope": 1,
    "ca": 2, "thal": 3,
}
MODEL_IDS = {"logistic_regression", "decision_tree", "random_forest"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok" and response.json["model_loaded"]


def test_predict_uses_default_model():
    response = client.post("/predict", json=GOOD)
    assert response.status_code == 200
    assert response.json["model"]["id"] == client.get("/model-info").json["default_model_id"]
    assert 0 <= response.json["probability_disease"] <= 1
    assert abs(response.json["probability_disease"] + response.json["probability_no_disease"] - 1) < 1e-3


def test_predict_uses_selected_model():
    response = client.post("/predict", json={**GOOD, "model_id": "decision_tree"})
    assert response.status_code == 200
    assert response.json["model"]["id"] == "decision_tree"
    assert response.json["model"]["name"] == "Decision Tree"
    assert 0 <= response.json["probability_disease"] <= 1


def test_predict_rejects_unknown_model():
    response = client.post("/predict", json={**GOOD, "model_id": "unknown"})
    assert response.status_code == 400
    assert "available models" in response.json["errors"][0]


def test_predict_rejects_bad_input():
    assert client.post("/predict", json={**GOOD, "age": 250}).status_code == 400
    assert client.post("/predict", json={**GOOD, "sex": "male"}).status_code == 400
    assert client.post("/predict", json={**GOOD, "thal": 0}).status_code == 400
    assert client.post("/predict", json={key: value for key, value in GOOD.items() if key != "chol"}).status_code == 400
    assert client.post("/predict", data="not json", content_type="application/json").status_code == 400


def test_model_info_lists_all_trained_models():
    response = client.get("/model-info")
    assert response.status_code == 200
    assert "test_metrics" in response.json
    assert {model["id"] for model in response.json["models"]} == MODEL_IDS


def test_compare_returns_each_model_result():
    response = client.post("/compare", json=GOOD)
    assert response.status_code == 200
    results = response.json["results"]
    assert {result["model"]["id"] for result in results} == MODEL_IDS
    assert all(0 <= result["probability_disease"] <= 1 for result in results)


def test_compare_rejects_invalid_input():
    response = client.post("/compare", json={**GOOD, "age": 250})
    assert response.status_code == 400
    assert client.post("/compare", json={**GOOD, "model_id": "decision_tree"}).status_code == 400
