"""CardioCheck backend — Flask API serving the saved scikit-learn pipeline.

Run locally:  python backend/app.py          (PORT env var optional, default 5000)
Production :  gunicorn --chdir backend app:app
"""

from flask import Flask

app = Flask(__name__)
import json
import os
import sys
from pathlib import Path

import joblib
from flask import Flask, send_from_directory
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))            # lets joblib import heart_features (used when the pipeline was trained)
from routes.api import api                    # noqa: E402


def create_app():
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    app = Flask(__name__)
    root = BASE_DIR.parent
    model_path = Path(os.getenv("MODEL_PATH", root / "models" / "model_pipeline.joblib"))
    bundle_path = Path(os.getenv("MODEL_BUNDLE_PATH", root / "models" / "model_bundle.joblib"))
    default_meta_path = root / "models" / "model_selection_metadata.json"
    if not default_meta_path.exists():
        default_meta_path = root / "models" / "model_metadata.json"
    meta_path = Path(os.getenv("METADATA_PATH", default_meta_path))
    if bundle_path.exists() and "MODEL_PATH" not in os.environ:
        models = joblib.load(bundle_path)
        if not isinstance(models, dict) or not models:
            raise ValueError(f"Model bundle must contain a non-empty model mapping: {bundle_path}")
    else:
        models = {"logistic_regression": joblib.load(model_path)}
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    model_details = meta.get("models", {})
    if isinstance(model_details, list):
        model_details = {item["id"]: item for item in model_details}
    if not isinstance(model_details, dict):
        model_details = {}
    default_model_id = meta.get("default_model_id")
    if default_model_id not in models:
        default_model_id = next(iter(models))
    app.config["MODELS"] = models
    app.config["DEFAULT_MODEL_ID"] = default_model_id
    app.config["MODEL"] = models[default_model_id]
    app.config["MODEL_DETAILS"] = model_details
    app.config["META"] = meta
    CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))
    app.register_blueprint(api)

    @app.get("/")
    def frontend_home():
        return send_from_directory(frontend_dir, "index.html")

    @app.get("/<path:asset>")
    def frontend_assets(asset):
        # Keep API routes handled by the blueprint; serve frontend files from its folder.
        candidate = frontend_dir / asset
        if candidate.is_file():
            return send_from_directory(frontend_dir, asset)
        return send_from_directory(frontend_dir, "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
