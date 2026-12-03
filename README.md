# MediPredict AI — Flask + HTML/CSS/JavaScript

Professional heart-risk prediction educational prototype. The project is organized into two main folders: `frontend` (plain HTML, CSS and JavaScript) and `backend` (Flask API and model inference). No Node.js or React/Vite is required.

## Project structure

```text
MediPredict_AI/
├── frontend/
│   ├── index.html       # Dashboard, assessment, about views
│   ├── style.css        # Responsive professional UI + theme styles
│   └── script.js        # Navigation, form, API calls, result UI, export
├── backend/
│   ├── app.py           # Flask app; serves frontend and API
│   ├── routes/
│   │   └── api.py       # /health, /model-info, /predict
│   ├── heart_features.py
│   ├── test_api.py
│   └── requirements.txt
├── models/
│   ├── model_pipeline.joblib
│   └── model_metadata.json
├── dataset/heart.csv
├── notebooks/final_ml_project.ipynb
├── report/
└── requirements.txt
```

## Run locally (Windows)

1. Install Python 3.10–3.12.
2. Open terminal inside the `MediPredict_AI` root folder.
3. Create and activate virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

4. Install requirements:

```powershell
pip install -r requirements.txt
```

5. Start Flask:

```powershell
python backend/app.py
```

6. Open `http://127.0.0.1:5000` in a browser. Flask serves the HTML/CSS/JS frontend and model API together.

## API endpoints

- `GET /health` — server/model health
- `GET /model-info` — model metadata and metrics
- `POST /predict` — prediction from the 13 input features
- `POST /extract-report` — extract labeled numeric measurements from an uploaded report (`report` form field)

## Frontend capabilities

- Overview dashboard and model metric snapshot
- Patient parameter form with completion progress
- Demo profile quick-fill
- Probability display and risk band visualization
- Feature influence explanation from backend
- Export prediction as JSON
- Upload PDF, TXT, CSV, JSON, or image reports to extract supported labeled measurements
- Print a prediction summary or save it as PDF from the browser
- Report-aware chatbot for questions about extracted measurements, plus offline help for app usage
- Responsive mobile layout and dark theme toggle

Report extraction accepts text-based PDFs and labeled numeric values; scanned PDFs may not be readable. PNG, JPG, TIFF, BMP, and WEBP images are OCR-processed with Tesseract. Install Tesseract OCR on the host; on Windows, install it with `winget install --id UB-Mannheim.TesseractOCR -e`. The backend auto-detects the standard `Program Files` install location. If installed elsewhere, set `TESSERACT_CMD` to the executable path (for example, `C:\Program Files\Tesseract-OCR\tesseract.exe`). Restart Flask after installing or changing this setting. Extracted values are checked against supported input ranges, but must be reviewed by the user before prediction. Uploads are limited to 10 MB and images to 25 megapixels, and files are not saved to a patient database. The generated report summarizes entered patient measurements and model feature influences, with questions for a clinician to discuss; it does not diagnose or prescribe. The chatbot can answer questions about extracted numeric report fields using rule-based responses in the browser session; it does not provide medical advice or prescriptions.

## Important

This is an educational prototype, not a medical device or diagnostic service. Its output must not be used as a substitute for qualified medical advice, diagnosis, or treatment.
