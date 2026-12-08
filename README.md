# MediPredict AI — Flask + HTML/CSS/JavaScript

Educational heart-risk prediction prototype. Flask serves the plain HTML/CSS/JavaScript frontend and scikit-learn API.

## Run locally (Windows)

1. Install Python 3.10–3.12 and open a terminal in the project root.
2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install application and notebook dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Start Flask and open `http://127.0.0.1:5000`:

   ```powershell
   python backend/app.py
   ```

## Model training

Run all cells in `notebooks/train.ipynb` from the project root to train Logistic Regression, Decision Tree, and Random Forest. The notebook saves their pipelines in `models/model_bundle.joblib` and test metrics/references in `models/model_selection_metadata.json`. Restart Flask after training to load the updated artifacts. The default model is the highest ROC-AUC model on the notebook's held-out test split.

## API

- `GET /health` — server/model health
- `GET /model-info` — available models and held-out metrics
- `POST /predict` — prediction for 13 input features; optional `model_id` selects `logistic_regression`, `decision_tree`, or `random_forest`
- `POST /compare` — predictions from all trained models for the same 13 features

## Frontend

- Overview dashboard and model performance snapshot
- Risk assessment form with model selection and matching prediction results
- Model comparison page for held-out metrics and current-input estimates across models
- Demo profile quick-fill, feature influence explanation, responsive layout, and dark theme

This is an educational prototype, not a medical device or diagnostic service. Its output must not be used as a substitute for qualified medical advice, diagnosis, or treatment.
