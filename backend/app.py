"""CardioCheck backend — Flask API serving the saved scikit-learn pipeline.

Run locally:  python backend/app.py          (PORT env var optional, default 5000)
Production :  gunicorn --chdir backend app:app
"""
import json
import os
import sys
from pathlib import Path

import joblib
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))            # lets joblib import heart_features (used when the pipeline was trained)
from routes.api import api                    # noqa: E402


def create_app():
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    root = BASE_DIR.parent
    model_path = Path(os.getenv("MODEL_PATH", root / "models" / "model_pipeline.joblib"))
    meta_path = Path(os.getenv("METADATA_PATH", root / "models" / "model_metadata.json"))
    app.config["MODEL"] = joblib.load(model_path)             # loaded ONCE at start-up, never retrained
    app.config["META"] = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))
    app.register_blueprint(api)

    @app.errorhandler(413)
    def report_too_large(_error):
        return jsonify(error="Uploaded reports must be 10 MB or smaller."), 413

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
