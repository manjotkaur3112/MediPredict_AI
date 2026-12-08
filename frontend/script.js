const API = '';
let modelCatalog = {};

function metricValue(metrics, names) {
  for (const name of names) {
    const value = metrics?.[name];
    if (value != null && Number.isFinite(Number(value))) return Number(value);
  }
  return null;
}

function showModelMetrics(modelId) {
  const selected = modelCatalog[modelId];
  const metrics = selected?.test_metrics || {};
  const accuracy = metricValue(metrics, ['accuracy', 'Accuracy']);
  const recall = metricValue(metrics, ['recall', 'Recall']);
  const auc = metricValue(metrics, ['roc_auc', 'ROC_AUC', 'roc_auc_score', 'ROC-AUC']);
  document.getElementById('model-performance').textContent = selected
    ? `Held-out test · Accuracy ${accuracy == null ? '—' : `${(accuracy * 100).toFixed(1)}%`} · Recall ${recall == null ? '—' : `${(recall * 100).toFixed(1)}%`} · ROC-AUC ${auc == null ? '—' : auc.toFixed(3)}`
    : 'Model details are unavailable.';
  document.getElementById('model-name').textContent = selected?.name || 'Configured model';
  if (auc != null) document.getElementById('auc').textContent = auc.toFixed(3);
  if (accuracy != null) document.getElementById('accuracy').textContent = `${(accuracy * 100).toFixed(1)}%`;
  if (recall != null) document.getElementById('recall').textContent = `${(recall * 100).toFixed(1)}%`;
}

const fields = [
  ['age', 'Age', 'number', '1', '120', 'Age in years'],
  ['sex', 'Sex', 'select', '', '', '0 = female · 1 = male', [['0', 'Female'], ['1', 'Male']]],
  ['cp', 'Chest pain type', 'select', '', '', 'Encoded category', [['0', 'Typical angina (0)'], ['1', 'Atypical angina (1)'], ['2', 'Non-anginal (2)'], ['3', 'Asymptomatic (3)']]],
  ['trestbps', 'Resting blood pressure', 'number', '50', '300', 'mm Hg'],
  ['chol', 'Serum cholesterol', 'number', '100', '700', 'mg/dl'],
  ['fbs', 'Fasting blood sugar > 120', 'select', '', '', '0 = no · 1 = yes', [['0', 'No (0)'], ['1', 'Yes (1)']]],
  ['restecg', 'Resting ECG', 'select', '', '', 'Encoded category', [['0', 'Normal (0)'], ['1', 'ST-T abnormality (1)'], ['2', 'LV hypertrophy (2)']]],
  ['thalach', 'Max heart rate', 'number', '40', '250', 'bpm'],
  ['exang', 'Exercise-induced angina', 'select', '', '', '0 = no · 1 = yes', [['0', 'No (0)'], ['1', 'Yes (1)']]],
  ['oldpeak', 'ST depression (oldpeak)', 'number', '0', '10', 'Numeric value'],
  ['slope', 'Slope of peak ST segment', 'select', '', '', 'Encoded category', [['0', 'Upsloping (0)'], ['1', 'Flat (1)'], ['2', 'Downsloping (2)']]],
  ['ca', 'Major vessels (ca)', 'select', '', '', '0 through 3', [['0', '0'], ['1', '1'], ['2', '2'], ['3', '3']]],
  ['thal', 'Thal', 'select', '', '', 'Encoded category', [['1', 'Normal (1)'], ['2', 'Fixed defect (2)'], ['3', 'Reversible defect (3)']]],
];

const form = document.getElementById('predict-form');
const modelSelect = document.getElementById('model-select');
const fieldsEl = document.getElementById('fields');
fields.forEach(([key, labelText, type, min, max, hint, options]) => {
  const wrap = document.createElement('div');
  wrap.className = 'field';
  const label = document.createElement('label');
  label.htmlFor = key;
  label.textContent = labelText;
  let input;
  if (type === 'select') {
    input = document.createElement('select');
    input.innerHTML = '<option value="">Choose value…</option>' +
      options.map(([value, text]) => `<option value="${value}">${text}</option>`).join('');
  } else {
    input = document.createElement('input');
    input.type = 'number';
    input.step = ['oldpeak', 'trestbps', 'chol', 'thalach'].includes(key) ? 'any' : '1';
    input.min = min;
    input.max = max;
    input.placeholder = `Enter ${labelText.toLowerCase()}`;
  }
  input.required = true;
  input.id = key;
  input.name = key;
  const hintEl = document.createElement('small');
  hintEl.textContent = hint;
  wrap.append(label, input, hintEl);
  fieldsEl.append(wrap);
});

function progress() {
  const count = fields.filter(([key]) => form.elements[key]?.value !== '').length;
  document.getElementById('progress-text').textContent = `${count} / 13 completed`;
  document.getElementById('progress-bar').style.width = `${count / 13 * 100}%`;
}

function navigate(view) {
  document.querySelectorAll('.view').forEach(section => section.classList.add('hidden'));
  document.getElementById(`${view}-view`).classList.remove('hidden');
  document.querySelectorAll('.nav-link').forEach(link => link.classList.toggle('active', link.dataset.view === view));
  document.getElementById('page-title').textContent = {
    dashboard: 'Overview',
    predict: 'Risk assessment',
    compare: 'Model comparison',
    about: 'About the model',
  }[view];
  document.getElementById('crumb').textContent = view.toUpperCase();
  window.location.hash = view;
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

document.querySelectorAll('[data-view]').forEach(link => link.addEventListener('click', event => {
  event.preventDefault();
  navigate(link.dataset.view);
}));
document.querySelectorAll('[data-go]').forEach(button => button.addEventListener('click', () => navigate(button.dataset.go)));
if (['predict', 'compare', 'about'].includes(location.hash.slice(1))) navigate(location.hash.slice(1));
form.addEventListener('input', progress);
form.addEventListener('change', progress);
modelSelect.addEventListener('change', () => showModelMetrics(modelSelect.value));

document.getElementById('theme-toggle').addEventListener('click', () => {
  document.body.classList.toggle('dark');
  document.getElementById('theme-toggle').textContent = document.body.classList.contains('dark') ? '☀' : '☾';
});

document.getElementById('demo-fill').addEventListener('click', () => {
  const demo = { age: 58, sex: 1, cp: 0, trestbps: 140, chol: 230, fbs: 0, restecg: 1, thalach: 120, exang: 1, oldpeak: 2.5, slope: 1, ca: 2, thal: 3 };
  Object.entries(demo).forEach(([key, value]) => { form.elements[key].value = value; });
  progress();
});

function showEmpty() {
  document.getElementById('result-panel').innerHTML = '<div class="result-empty"><div class="result-symbol">♡</div><h3>Your assessment</h3><p>Complete the patient parameters and run an analysis to see the model output here.</p><div class="result-steps"><span>01</span> Input data <span>→</span> <span>02</span> Model insights</div></div>';
}

function niceName(value) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, char => char.toUpperCase());
}

function renderResult(data) {
  const panel = document.getElementById('result-panel');
  const probability = Math.max(0, Math.min(1, Number(data.probability_disease) || 0));
  const percent = probability * 100;
  const risk = ['low', 'moderate', 'high'].includes(data.risk_level) ? data.risk_level : 'moderate';
  const badge = `badge-${risk}`;
  const inputs = Object.fromEntries(fields.map(([key]) => [key, form.elements[key].value]));
  const explanation = Array.isArray(data.explanation) ? data.explanation : [];
  const featureRows = explanation.slice(0, 5).map(item => {
    const share = Math.max(0, Math.min(1, Number(item.share) || 0)) * 100;
    const direction = item.direction === 'raises risk' ? 'impact-up' : 'impact-down';
    const label = item.direction === 'raises risk' ? 'Increases model estimate' : 'Decreases model estimate';
    return `<div class="impact-row"><div class="impact-label"><b>${niceName(item.feature)}</b><span>${label} · ${Math.round(share)}%</span></div><div class="impact-track"><i class="${direction}" style="width:${share}%"></i></div></div>`;
  }).join('') || '<p class="report-muted">No feature-level influence details were returned for this assessment.</p>';
  const model = data.model || {};
  const metrics = model.test_metrics || {};
  const accuracy = metricValue(metrics, ['accuracy', 'Accuracy']);
  const recall = metricValue(metrics, ['recall', 'Recall']);
  const auc = metricValue(metrics, ['roc_auc', 'ROC_AUC', 'roc_auc_score', 'ROC-AUC']);
  const patientValues = [['Age', `${inputs.age} years`], ['Resting blood pressure', `${inputs.trestbps} mm Hg`], ['Serum cholesterol', `${inputs.chol} mg/dL`], ['Maximum heart rate', `${inputs.thalach} bpm`]];
  const patientInsight = 'This summary reflects the measurements entered for this assessment. It does not include your symptoms, medical history, examination, or full test results; a qualified clinician should interpret these values in that context.';
  const inputSummary = fields.map(([key, label]) => `<div class="report-input"><span>${label}</span><b>${inputs[key]}</b></div>`).join('');
  const recommendations = [
    `Discuss the entered resting blood pressure (${inputs.trestbps} mm Hg) with your clinician and ask whether it should be rechecked.`,
    `Ask your clinician how to interpret the entered cholesterol value (${inputs.chol} mg/dL) alongside a complete lipid profile and your history.`,
    'Bring the original ECG or exercise-test report for context on the encoded ECG, exercise-angina, and ST-depression entries.',
    'Share relevant symptoms, medical and family history, and current medicines so your clinician can review the full picture.',
  ];
  const generatedAt = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date());
  panel.innerHTML = `<div class="result-content report-sheet">
    <header class="report-header"><div><span class="report-kicker">MEDIPREDICT AI · ASSESSMENT SUMMARY</span><h2>Heart Health Assessment</h2><p>Generated ${generatedAt} · ${model.name || 'Selected model'} · Educational use only</p></div><span class="result-badge ${badge}">${risk.toUpperCase()} MODEL BAND</span></header>
    <section class="risk-summary risk-${risk}"><div class="risk-summary-copy"><span class="report-kicker">MODEL ESTIMATE</span><h3>${data.label}</h3><p>This model estimated a <b>${percent.toFixed(1)}%</b> probability for its positive class. It is not a diagnosis or a calibrated clinical risk score.</p><div class="result-badge ${badge}">${risk.toUpperCase()} MODEL BAND</div></div><div class="risk-gauge-wrap"><div class="risk-gauge" style="--risk-progress:${percent}%"><span>${percent.toFixed(0)}<small>%</small></span></div><b>${risk.toUpperCase()} ESTIMATE</b><small>Model output, not a diagnosis</small></div></section>
    <section class="report-section selected-model-card"><div class="report-section-heading"><div><h3>Selected model: ${model.name || 'Configured model'}</h3><small>Performance on the model's held-out test set</small></div></div><div class="model-metric-row"><span>Accuracy <b>${accuracy == null ? '—' : `${(accuracy * 100).toFixed(1)}%`}</b></span><span>Recall <b>${recall == null ? '—' : `${(recall * 100).toFixed(1)}%`}</b></span><span>ROC-AUC <b>${auc == null ? '—' : auc.toFixed(3)}</b></span></div></section>
    <section class="report-section insight-card"><div class="report-section-heading"><span class="insight-icon">✦</span><div><h3>Assessment insight</h3><small>Summary from the values entered · not a diagnosis</small></div></div><p>${patientInsight}</p><div class="patient-vitals">${patientValues.map(([label, value]) => `<div><span>${label}</span><b>${value}</b></div>`).join('')}</div></section>
    <section class="report-section"><div class="report-section-heading"><div><h3>Feature impact</h3><small>Largest model influences for this assessment</small></div></div><div class="impact-chart">${featureRows}</div><div class="impact-legend"><span><i class="legend-up"></i>Increases model estimate</span><span><i class="legend-down"></i>Decreases model estimate</span></div></section>
    <section class="report-section recommendation-card"><div class="report-section-heading"><span class="recommendation-icon">✓</span><div><h3>Clinical follow-up points</h3><small>Discussion points · not a prescription</small></div></div><ul>${recommendations.map(item => `<li>${item}</li>`).join('')}</ul></section>
    <section class="report-section"><div class="report-section-heading"><div><h3>Submitted measurements</h3><small>Values used for this model output</small></div></div><div class="report-input-grid">${inputSummary}</div></section>
    <div class="report-disclaimer"><b>Important</b><p>This educational prototype cannot diagnose or prescribe. Do not start, stop, or change medicines based on this assessment; contact a qualified healthcare professional for personal medical advice. Contact emergency services for urgent symptoms.</p></div>
  </div>`;
}

form.addEventListener('reset', () => setTimeout(() => { progress(); showEmpty(); }, 0));
form.addEventListener('submit', async event => {
  event.preventDefault();
  const button = document.getElementById('submit-btn');
  button.disabled = true;
  button.textContent = 'Analyzing…';
  const payload = { model_id: modelSelect.value };
  fields.forEach(([key]) => { payload[key] = Number(form.elements[key].value); });
  try {
    const response = await fetch(`${API}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error((data.errors || [data.error || 'Prediction request failed']).join('\n'));
    renderResult(data);
  } catch (error) {
    document.getElementById('result-panel').innerHTML = `<div class="result-empty"><div class="result-symbol" style="background:#ffeded;color:#c65b61">!</div><h3>Unable to analyze</h3><p>${error.message}</p><p>Confirm the Flask server is running, then try again.</p></div>`;
  } finally {
    button.disabled = false;
    button.innerHTML = 'Analyze risk <span>→</span>';
  }
});

function formatMetric(value, percentage = false) {
  return value == null ? '—' : percentage ? `${(value * 100).toFixed(1)}%` : value.toFixed(3);
}

function renderModelMetrics(models) {
  const body = document.getElementById('model-metrics-body');
  body.replaceChildren(...models.map(model => {
    const metrics = model.test_metrics || {};
    const row = document.createElement('tr');
    const values = [
      model.name,
      formatMetric(metricValue(metrics, ['accuracy', 'Accuracy']), true),
      formatMetric(metricValue(metrics, ['precision', 'Precision']), true),
      formatMetric(metricValue(metrics, ['recall', 'Recall']), true),
      formatMetric(metricValue(metrics, ['f1', 'F1', 'F1 Score']), true),
      formatMetric(metricValue(metrics, ['roc_auc', 'ROC_AUC', 'roc_auc_score', 'ROC-AUC'])),
    ];
    values.forEach(value => {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    });
    return row;
  }));
}

function renderComparisonResults(results) {
  const container = document.getElementById('comparison-results');
  const table = document.createElement('table');
  table.className = 'comparison-table prediction-comparison';
  const head = document.createElement('thead');
  const headingRow = document.createElement('tr');
  ['Model', 'Prediction', 'Disease probability', 'Model band'].forEach(label => {
    const cell = document.createElement('th');
    cell.textContent = label;
    headingRow.append(cell);
  });
  head.append(headingRow);
  const body = document.createElement('tbody');
  results.forEach(result => {
    const row = document.createElement('tr');
    [result.model.name, result.label, `${(result.probability_disease * 100).toFixed(1)}%`, result.risk_level.toUpperCase()].forEach(value => {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
  table.append(head, body);
  container.replaceChildren(table);
}

document.getElementById('compare-current').addEventListener('click', async () => {
  const status = document.getElementById('compare-status');
  const missing = fields.some(([key]) => form.elements[key].value === '');
  if (missing) {
    status.textContent = 'Complete all 13 measurements in Risk assessment first.';
    navigate('predict');
    return;
  }
  const button = document.getElementById('compare-current');
  button.disabled = true;
  status.textContent = 'Comparing the selected measurements with all trained models…';
  const payload = {};
  fields.forEach(([key]) => { payload[key] = Number(form.elements[key].value); });
  try {
    const response = await fetch(`${API}/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error((data.errors || [data.error || 'Model comparison failed']).join('\n'));
    renderComparisonResults(data.results || []);
    status.textContent = 'Comparison uses the current assessment inputs. These are educational model estimates, not diagnoses.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

async function loadModelInfo() {
  try {
    const [healthResponse, infoResponse] = await Promise.all([fetch('/health'), fetch('/model-info')]);
    if (!healthResponse.ok || !infoResponse.ok) throw new Error('Model service request failed.');
    const [health, info] = await Promise.all([healthResponse.json(), infoResponse.json()]);
    document.getElementById('service-status').textContent = health.status === 'ok' && health.model_loaded ? 'Online' : 'Unavailable';
    document.getElementById('model-version').textContent = info.model_version || health.version || '—';
    const models = info.models || [];
    modelCatalog = Object.fromEntries(models.map(model => [model.id, model]));
    const defaultModelId = info.default_model_id || models[0]?.id || '';
    modelSelect.replaceChildren(...models.map(model => {
      const option = document.createElement('option');
      option.value = model.id;
      option.textContent = model.name;
      option.selected = model.id === defaultModelId;
      return option;
    }));
    modelSelect.value = defaultModelId;
    showModelMetrics(modelSelect.value);
    renderModelMetrics(models);
  } catch (error) {
    document.getElementById('service-status').textContent = 'Offline';
    document.getElementById('model-performance').textContent = 'Unable to load model choices. Refresh after the server is available.';
    document.getElementById('model-metrics-body').innerHTML = '<tr><td colspan="6">Model metrics are unavailable.</td></tr>';
  }
}

loadModelInfo();
