import {
  exportSvgElement,
  renderCorrelogramChart,
  renderDualNormChart,
  renderForecastChart,
  renderHistoricalChart,
  renderSimulationChart,
} from "./charts.js";
import { ejecutarAnalisisLocal, parsearArchivoLocal } from "./engine.js";

const NORM_NAMES = {
  ninguna: "Escala original",
  log: "Logaritmo natural ln(X)",
  "box-cox": "Box-Cox",
  doble_potencia: "Doble potencia Box-Cox (TSPT)",
};

const state = {
  preset: "hidrologica_18",
  uploadedFile: null, // { filename, columns, time_labels, selectedColumn }
  norm_type: "doble_potencia",
  norm_mode: "auto",
  lambda_manual: -0.2,
  gamma_manual: 0.83,
  families: ["AR(p)", "MA(q)", "ARMA(p,q)"],
  max_p: 3,
  max_q: 3,
  max_lags: 8,
  n_forecast: 5,
  n_sinteticas: 4,
  sim_seed: 42,
  active_model: null, // null = usar óptimo AIC
  inspected_model: null,
  currentStage: 1,
  notebookMode: false,
  lastData: null,
};

function fmt(v, dec = 4) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return Number(v).toLocaleString("es-MX", {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  });
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function downloadCsv(filename, content) {
  if (!content) return;
  const blob = new Blob(["\uFEFF" + content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ---------------------------------------------------------------- Indicador deslizante de pestañas */
function syncTabIndicator() {
  const activeBtn = document.querySelector(`.tab-btn[data-stage="${state.currentStage}"]`);
  const ind = document.getElementById("tabs-indicator");
  if (!activeBtn || !ind) return;
  ind.style.setProperty("--ind-x", `${activeBtn.offsetLeft}px`);
  ind.style.setProperty("--ind-w", `${activeBtn.offsetWidth}px`);
}

function setStage(stageNum) {
  state.currentStage = Number(stageNum);
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    const isSel = Number(btn.dataset.stage) === state.currentStage;
    btn.setAttribute("aria-selected", isSel ? "true" : "false");
  });

  for (let i = 1; i <= 6; i++) {
    const panel = document.getElementById(`panel-${i}`);
    if (panel) {
      panel.hidden = !state.notebookMode && i !== state.currentStage;
    }
  }
  syncTabIndicator();
  if (state.lastData) {
    renderChartsForVisiblePanels(state.lastData);
  }
}

/* ---------------------------------------------------------------- Visibilidad de controles de normalización */
function syncNormControlsVisibility() {
  const hasParams = state.norm_type === "box-cox" || state.norm_type === "doble_potencia";
  document.getElementById("norm-mode-wrap").hidden = !hasParams;
  const showManual = hasParams && state.norm_mode === "manual";
  document.getElementById("manual-lambda-wrap").hidden = !showManual;
  document.getElementById("manual-gamma-wrap").hidden = !(showManual && state.norm_type === "doble_potencia");

  document.querySelectorAll("[data-norm-mode]").forEach((btn) => {
    btn.setAttribute("aria-pressed", btn.dataset.normMode === state.norm_mode ? "true" : "false");
  });
}

/* ---------------------------------------------------------------- Petición al servidor Python o motor estático (GitHub Pages) */
let useStaticEngine = null; // null = autodetectar en primera llamada
let fetchTimer = null;
function scheduleAnalyze(immediate = false) {
  clearTimeout(fetchTimer);
  fetchTimer = setTimeout(runAnalyze, immediate ? 0 : 90);
}

async function runAnalyze() {
  const errBanner = document.getElementById("error-banner");
  errBanner.hidden = true;

  const payload = {
    preset: state.preset,
    norm_type: state.norm_type,
    norm_mode: state.norm_mode,
    lambda_manual: state.lambda_manual,
    gamma_manual: state.gamma_manual,
    families: state.families,
    max_p: state.max_p,
    max_q: state.max_q,
    max_lags: state.max_lags,
    n_forecast: state.n_forecast,
    n_sinteticas: state.n_sinteticas,
    sim_seed: state.sim_seed,
    active_model: state.active_model,
  };

  if (state.uploadedFile) {
    const col = state.uploadedFile.selectedColumn;
    payload.series = state.uploadedFile.columns[col];
    payload.time_labels = state.uploadedFile.time_labels;
    payload.source_label = `${state.uploadedFile.filename} · ${col} (${payload.series.length} datos)`;
  }

  try {
    let data;
    if (useStaticEngine === true) {
      data = ejecutarAnalisisLocal(payload);
    } else {
      try {
        const resp = await fetch("./api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const ct = resp.headers.get("content-type") || "";
        if (!resp.ok || !ct.includes("application/json")) {
          throw new Error("Modo estático");
        }
        data = await resp.json();
        if (data.error) throw new Error(data.error);
        useStaticEngine = false;
      } catch (apiErr) {
        if (useStaticEngine === false) throw apiErr;
        useStaticEngine = true;
        data = ejecutarAnalisisLocal(payload);
      }
    }
    state.lastData = data;
    renderAll(data);
  } catch (err) {
    errBanner.textContent = `No se pudo completar el análisis: ${err.message}`;
    errBanner.hidden = false;
  }
}

/* ---------------------------------------------------------------- Renderizado completo del banco de trabajo */
function renderAll(data) {
  const { meta, stats, normalization, correlogram, models, forecast, simulation } = data;

  // Ajustar topes dinámicos de sliders según tamaño muestral N
  const rMaxP = document.getElementById("range-max-p");
  const rMaxQ = document.getElementById("range-max-q");
  const rLags = document.getElementById("range-lags");
  rMaxP.max = String(meta.max_orden_posible);
  rMaxQ.max = String(meta.max_orden_posible);
  rLags.max = String(meta.max_posible_lags);
  if (state.max_p > meta.max_orden_posible) {
    state.max_p = meta.max_orden_posible;
    rMaxP.value = String(state.max_p);
    document.getElementById("val-max-p").textContent = String(state.max_p);
  }
  if (state.max_q > meta.max_orden_posible) {
    state.max_q = meta.max_orden_posible;
    rMaxQ.value = String(state.max_q);
    document.getElementById("val-max-q").textContent = String(state.max_q);
  }
  if (state.max_lags > meta.max_posible_lags) {
    state.max_lags = meta.max_posible_lags;
    rLags.value = String(state.max_lags);
    document.getElementById("val-lags").textContent = String(state.max_lags);
  }

  document.getElementById("active-source-label").textContent = meta.source_label;

  // Parámetros resueltos en el riel lateral
  const solvedBox = document.getElementById("rail-solved-params");
  const pEntries = Object.entries(normalization.params || {});
  if (pEntries.length === 0) {
    solvedBox.innerHTML = `<div style="grid-column:1/-1"><span class="muted">Sin transformación</span><span>Xₜ directo</span></div>`;
  } else {
    const mapNames = { lambda: "λ", y_media: "ȳ", gamma: "γ", c: "Despl. c" };
    solvedBox.innerHTML = pEntries
      .map(([k, v]) => `<div><span class="muted">${mapNames[k] || k}</span><span>${fmt(v, 4)}</span></div>`)
      .join("");
  }

  // Hallazgos principales (5 celdas)
  const statMapOrig = Object.fromEntries(stats.original.map((s) => [s.key, s.value]));
  const statMapTrans = Object.fromEntries(stats.transformada.map((s) => [s.key, s.value]));
  const activeModObj = models.find((m) => m.nombre === meta.modelo_activo) || models[0];
  const isOptimalActive = meta.modelo_activo === meta.mejor_modelo;

  document.getElementById("kpi-model").textContent = activeModObj.nombre;
  document.getElementById("kpi-model-badge").textContent = isOptimalActive ? "Óptimo AIC" : `Óptimo: ${meta.mejor_modelo}`;
  document.getElementById("kpi-model-meta").textContent = `AIC ${fmt(activeModObj.aic, 1)} · σ² ${fmt(activeModObj.sigma2, 3)}`;
  document.getElementById("btn-use-optimal").hidden = isOptimalActive;

  document.getElementById("kpi-n").textContent = `n = ${meta.n}`;
  document.getElementById("kpi-mean").textContent = fmt(statMapOrig.media, 2);
  document.getElementById("kpi-range").textContent = `${fmt(statMapOrig.minimo, 1)} a ${fmt(statMapOrig.maximo, 1)}`;

  document.getElementById("kpi-std").textContent = fmt(statMapOrig.std_insesgada, 2);
  document.getElementById("kpi-cv").textContent = `CV = ${statMapOrig.cv !== null ? fmt(statMapOrig.cv, 4) : "—"}`;

  document.getElementById("kpi-skew").textContent = fmt(statMapOrig.asimetria, 4);
  document.getElementById("kpi-skew-trans").textContent = `Norm.: ${fmt(statMapTrans.asimetria, 4)}`;

  document.getElementById("kpi-kurt").textContent = fmt(statMapOrig.curtosis, 4);
  document.getElementById("kpi-kurt-trans").textContent = `Norm.: ${fmt(statMapTrans.curtosis, 4)}`;

  // Etapa 01: Lista de momentos originales
  document.getElementById("stats-orig-list").innerHTML = stats.original
    .map((item) => {
      const valTxt = item.is_int ? String(item.value) : fmt(item.value, 6);
      return `<div class="rows__item">
        <span class="rows__label"><span class="rows__sym">${escapeHtml(item.symbol)}</span><span>${escapeHtml(item.label)}</span></span>
        <span class="rows__val">${valTxt}</span>
      </div>`;
    })
    .join("");

  // Etapa 02: Tabla comparativa Original vs Transformada + Tabla paso a paso
  document.getElementById("norm-method-tag").textContent = NORM_NAMES[meta.norm_type] || meta.norm_type;
  document.getElementById("table-norm-comp").innerHTML = stats.original
    .map((item, idx) => {
      const trItem = stats.transformada[idx];
      const vOrig = item.is_int ? String(item.value) : fmt(item.value, 5);
      const vTr = trItem.is_int ? String(trItem.value) : fmt(trItem.value, 5);
      const highlight = item.key === "asimetria" || item.key === "curtosis";
      return `<tr class="${highlight ? "is-optimal" : ""}">
        <td>${escapeHtml(item.label)} <span class="muted mono">(${escapeHtml(item.symbol)})</span></td>
        <td class="num">${vOrig}</td>
        <td class="num">${vTr}</td>
      </tr>`;
    })
    .join("");

  const stepsTable = document.getElementById("table-norm-steps");
  stepsTable.querySelector("thead").innerHTML = `<tr>${normalization.columns
    .map((c) => `<th class="num">${escapeHtml(c)}</th>`)
    .join("")}</tr>`;
  stepsTable.querySelector("tbody").innerHTML = normalization.rows
    .map(
      (row) =>
        `<tr>${normalization.columns
          .map((c) => {
            const val = row[c];
            const txt = c === "i" || c === "Signo" ? String(val) : fmt(val, 4);
            return `<td class="num">${txt}</td>`;
          })
          .join("")}</tr>`
    )
    .join("");

  // Etapa 03: Tabla de correlogramas y Anderson
  document.getElementById("corr-meta-label").textContent = `k = 0 … ${correlogram.length - 1}`;
  document.getElementById("table-corr-body").innerHTML = correlogram
    .map((r) => {
      let badge = `<span class="muted mono">Base (k=0)</span>`;
      if (r.k > 0) {
        if (r.sig_acf || r.sig_pacf) {
          const which = [r.sig_acf ? "ACF" : "", r.sig_pacf ? "PACF" : ""].filter(Boolean).join(" · ");
          badge = `<span class="badge-mark badge-mark--crit">Excede (${which})</span>`;
        } else {
          badge = `<span class="badge-mark">Ruido blanco 95%</span>`;
        }
      }
      return `<tr>
        <td class="num">${r.k}</td>
        <td class="num">${fmt(r.c_k, 4)}</td>
        <td class="num">${fmt(r.r_k, 4)}</td>
        <td class="num">${fmt(r.pacf, 4)}</td>
        <td class="num">${r.n_menos_k}</td>
        <td class="num">${fmt(r.raiz_n_k_1, 4)}</td>
        <td class="num">${fmt(r.lim_sup, 4)}</td>
        <td class="num">${fmt(r.lim_inf, 4)}</td>
        <td>${badge}</td>
      </tr>`;
    })
    .join("");

  // Etapa 04: Tabla de modelos e inspección interactiva
  if (!state.inspected_model || !models.some((m) => m.nombre === state.inspected_model)) {
    state.inspected_model = meta.modelo_activo;
  }
  document.getElementById("models-count-meta").textContent = `${models.length} modelos calibrados`;
  renderModelsSection(models, meta);

  // Etapa 05: Tabla de pronóstico
  document.getElementById("fc-table-title").textContent = `Pronóstico (${forecast.model_name})`;
  document.getElementById("table-fc-body").innerHTML = forecast.rows
    .map(
      (r) => `<tr>
        <td class="mono">+${r.paso} <span class="muted">(t=${r.t})</span></td>
        <td class="num"><strong>${fmt(r.pronostico, 2)}</strong></td>
        <td class="num">${fmt(r.ic_inf, 2)}</td>
        <td class="num">${fmt(r.ic_sup, 2)}</td>
      </tr>`
    )
    .join("");

  // Etapa 06: Tabla de series sintéticas
  document.getElementById("sim-chart-title").textContent = `${simulation.trajectories.length} trayectorias sintéticas (${simulation.model_name}) · Semilla #${simulation.seed}`;
  const simTable = document.getElementById("table-sim-values");
  const simHeaders = ["t", "Histórica", ...simulation.trajectories.map((_, i) => `Sintética ${i + 1}`)];
  simTable.querySelector("thead").innerHTML = `<tr>${simHeaders.map((h) => `<th class="num">${h}</th>`).join("")}</tr>`;
  simTable.querySelector("tbody").innerHTML = data.series.t
    .map((tv, rowIdx) => {
      const cells = [
        `<td class="num">${tv}</td>`,
        `<td class="num"><strong>${fmt(data.series.original[rowIdx], 2)}</strong></td>`,
        ...simulation.trajectories.map((tr) => `<td class="num">${fmt(tr[rowIdx], 2)}</td>`),
      ];
      return `<tr>${cells.join("")}</tr>`;
    })
    .join("");

  renderChartsForVisiblePanels(data);
}

function renderModelsSection(models, meta) {
  const tbody = document.getElementById("table-models-body");
  tbody.innerHTML = models
    .map((m) => {
      const isSel = m.nombre === state.inspected_model;
      const badges = [];
      if (m.es_mejor) badges.push(`<span class="badge-mark badge-mark--accent">Óptimo AIC</span>`);
      if (m.nombre === meta.modelo_activo && !m.es_mejor) badges.push(`<span class="badge-mark">Activo</span>`);
      return `<tr data-model-row="${escapeHtml(m.nombre)}" class="${isSel ? "is-selected" : ""} ${m.es_mejor ? "is-optimal" : ""}">
        <td>${escapeHtml(m.nombre)} ${badges.join(" ")}</td>
        <td class="mono">${escapeHtml(m.familia)}</td>
        <td class="num">${m.p}</td>
        <td class="num">${m.q}</td>
        <td class="num">${m.parametros}</td>
        <td class="mono">${escapeHtml(m.coeficientes_texto)}</td>
        <td class="num">${fmt(m.sigma2, 6)}</td>
        <td class="num">${fmt(m.aic, 4)}</td>
        <td class="num">${fmt(m.bic, 4)}</td>
        <td class="num">${fmt(m.delta_aic, 4)}</td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("[data-model-row]").forEach((tr) => {
    tr.addEventListener("click", () => {
      state.inspected_model = tr.dataset.modelRow;
      renderModelsSection(models, meta);
    });
  });

  const mInsp = models.find((m) => m.nombre === state.inspected_model) || models[0];
  document.getElementById("insp-model-title").textContent = `Detalle de parámetros · ${mInsp.nombre}`;
  const btnAct = document.getElementById("btn-activate-inspected");
  if (mInsp.nombre === meta.modelo_activo) {
    btnAct.textContent = "Modelo activo actualmente";
    btnAct.disabled = true;
  } else {
    btnAct.textContent = `Usar ${mInsp.nombre} en pronóstico`;
    btnAct.disabled = false;
  }

  const paramRows = [
    { sym: "ȳ", label: "Media muestral en escala de trabajo", val: fmt(mInsp.mu, 6) },
    ...mInsp.phi.map((v, i) => ({ sym: `φ̂_${i + 1}`, label: `Coeficiente autorregresivo AR (${i + 1})`, val: fmt(v, 6) })),
    ...mInsp.theta.map((v, j) => ({ sym: `θ̂_${j + 1}`, label: `Coeficiente promedio móvil MA (${j + 1})`, val: fmt(v, 6) })),
    { sym: "σ̂²ε", label: "Varianza residual estimada", val: fmt(mInsp.sigma2, 6) },
    { sym: "σ̂ε", label: "Desviación estándar del choque aleatorio", val: fmt(mInsp.sigma, 6) },
    { sym: "AIC", label: "Criterio de información de Akaike", val: fmt(mInsp.aic, 4) },
    { sym: "BIC", label: "Criterio bayesiano de Schwarz", val: fmt(mInsp.bic, 4) },
  ];

  document.getElementById("insp-params-list").innerHTML = paramRows
    .map(
      (r) => `<div class="rows__item">
        <span class="rows__label"><span class="rows__sym">${escapeHtml(r.sym)}</span><span>${escapeHtml(r.label)}</span></span>
        <span class="rows__val">${r.val}</span>
      </div>`
    )
    .join("");

  const iterHost = document.getElementById("insp-iter-container");
  if (mInsp.q > 0 && mInsp.historial_ma && mInsp.historial_ma.length > 0) {
    document.getElementById("insp-iter-meta").textContent = `${mInsp.historial_ma.length - 1} iteraciones hasta convergencia`;
    const thCols = Array.from({ length: mInsp.q }, (_, j) => `<th class="num">θ_${j + 1}</th>`).join("");
    const bodyRows = mInsp.historial_ma
      .map(
        (it) => `<tr>
          <td class="num">${it.iter}</td>
          <td class="num">${fmt(it.sigma_eps2, 6)}</td>
          ${it.theta.map((tv) => `<td class="num">${fmt(tv, 6)}</td>`).join("")}
        </tr>`
      )
      .join("");
    iterHost.innerHTML = `<div class="table-scroll">
      <table class="ledger">
        <thead><tr><th class="num">Iteración</th><th class="num">σ²ε</th>${thCols}</tr></thead>
        <tbody>${bodyRows}</tbody>
      </table>
    </div>`;
  } else {
    document.getElementById("insp-iter-meta").textContent = "Resolución directa";
    iterHost.innerHTML = `<p class="muted" style="padding-top:8px">El modelo ${escapeHtml(mInsp.nombre)} es puramente autorregresivo; sus parámetros se resuelven de forma cerrada con las ecuaciones de Yule-Walker sin requerir iteraciones numéricas.</p>`;
  }
}

/* ---------------------------------------------------------------- Renderizado selectivo de gráficas SVG */
function renderChartsForVisiblePanels(data) {
  const isVisible = (n) => state.notebookMode || state.currentStage === n;
  const meanOrig = data.stats.original.find((s) => s.key === "media")?.value ?? 0;

  if (isVisible(1)) {
    renderHistoricalChart(document.getElementById("chart-hist"), {
      t: data.series.t,
      values: data.series.original,
      meanValue: meanOrig,
      yLabel: "X(t)",
    });
  }
  if (isVisible(2)) {
    renderDualNormChart(document.getElementById("chart-norm"), {
      t: data.series.t,
      original: data.series.original,
      transformada: data.series.transformada,
      normLabel: NORM_NAMES[data.meta.norm_type] || data.meta.norm_type,
    });
  }
  if (isVisible(3)) {
    renderCorrelogramChart(document.getElementById("chart-acf"), {
      rows: data.correlogram,
      field: "r_k",
      symbol: "Rₖ",
    });
    renderCorrelogramChart(document.getElementById("chart-pacf"), {
      rows: data.correlogram,
      field: "pacf",
      symbol: "φₖₖ",
    });
  }
  if (isVisible(5)) {
    renderForecastChart(document.getElementById("chart-forecast"), {
      tHist: data.series.t,
      yHist: data.series.original,
      forecastRows: data.forecast.rows,
      modelName: data.forecast.model_name,
    });
  }
  if (isVisible(6)) {
    renderSimulationChart(
      document.getElementById("chart-sim"),
      document.getElementById("legend-sim"),
      {
        t: data.series.t,
        historical: data.series.original,
        trajectories: data.simulation.trajectories,
      }
    );
  }
}

/* ---------------------------------------------------------------- Carga de archivos (.csv, .txt, .xlsx) */
async function handleFileSelected(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = async () => {
    try {
      let parsed;
      if (useStaticEngine === true) {
        parsed = await parsearArchivoLocal(file.name, reader.result);
      } else {
        const bytes = new Uint8Array(reader.result);
        let binary = "";
        const chunk = 0x8000;
        for (let i = 0; i < bytes.length; i += chunk) {
          binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
        }
        const b64 = btoa(binary);
        const resp = await fetch("./api/parse-file", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: file.name, content_base64: b64 }),
        });
        const ct = resp.headers.get("content-type") || "";
        if (!resp.ok || !ct.includes("application/json")) {
          parsed = await parsearArchivoLocal(file.name, reader.result);
        } else {
          parsed = await resp.json();
          if (parsed.error) throw new Error(parsed.error);
        }
      }

      state.uploadedFile = {
        filename: parsed.filename,
        columns: parsed.columns,
        time_labels: parsed.time_labels,
        selectedColumn: parsed.default_column,
      };
      state.active_model = null;

      document.getElementById("dropzone-label").textContent = parsed.filename;
      const colNames = Object.keys(parsed.columns);
      document.getElementById("dropzone-hint").textContent = `${parsed.columns[parsed.default_column].length} observaciones leídas`;
      document.getElementById("btn-reset-series").hidden = false;

      const colWrap = document.getElementById("uploaded-col-wrap");
      const colSel = document.getElementById("select-uploaded-col");
      if (colNames.length > 1) {
        colSel.innerHTML = colNames
          .map((c) => `<option value="${escapeHtml(c)}" ${c === parsed.default_column ? "selected" : ""}>${escapeHtml(c)}</option>`)
          .join("");
        colWrap.hidden = false;
      } else {
        colWrap.hidden = true;
      }

      scheduleAnalyze(true);
    } catch (err) {
      const errBanner = document.getElementById("error-banner");
      errBanner.textContent = `Error al cargar archivo: ${err.message}`;
      errBanner.hidden = false;
    }
  };
  reader.readAsArrayBuffer(file);
}

/* ---------------------------------------------------------------- Eventos e inicialización */
function initEvents() {
  // Pestañas y navegación por teclado
  const tabButtons = Array.from(document.querySelectorAll(".tab-btn"));
  tabButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => setStage(Number(btn.dataset.stage)));
    btn.addEventListener("keydown", (ev) => {
      let nextIdx = null;
      if (ev.key === "ArrowRight") nextIdx = (idx + 1) % tabButtons.length;
      if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + tabButtons.length) % tabButtons.length;
      if (ev.key === "Home") nextIdx = 0;
      if (ev.key === "End") nextIdx = tabButtons.length - 1;
      if (nextIdx !== null) {
        ev.preventDefault();
        tabButtons[nextIdx].focus();
        setStage(Number(tabButtons[nextIdx].dataset.stage));
      }
    });
  });

  // Modo cuaderno completo vs por etapa
  const btnViewMode = document.getElementById("btn-view-mode");
  btnViewMode.addEventListener("click", () => {
    state.notebookMode = !state.notebookMode;
    btnViewMode.setAttribute("aria-pressed", state.notebookMode ? "true" : "false");
    btnViewMode.textContent = state.notebookMode ? "Vista por etapa" : "Ver cuaderno completo";
    document.getElementById("stage-nav").hidden = state.notebookMode;
    setStage(state.currentStage);
  });

  // Tema claro / oscuro
  const btnTheme = document.getElementById("btn-theme");
  btnTheme.addEventListener("click", () => {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    if (isDark) {
      document.documentElement.removeAttribute("data-theme");
      btnTheme.textContent = "Oscuro";
    } else {
      document.documentElement.setAttribute("data-theme", "dark");
      btnTheme.textContent = "Claro";
    }
    if (state.lastData) renderChartsForVisiblePanels(state.lastData);
  });

  // Riel móvil
  const rail = document.getElementById("control-rail");
  const backdrop = document.getElementById("rail-backdrop");
  const btnMobileRail = document.getElementById("btn-mobile-rail");
  function toggleMobileRail(forceOpen) {
    const open = forceOpen !== undefined ? forceOpen : !rail.classList.contains("is-open");
    rail.classList.toggle("is-open", open);
    backdrop.hidden = !open;
    btnMobileRail.setAttribute("aria-expanded", open ? "true" : "false");
  }
  btnMobileRail.addEventListener("click", () => toggleMobileRail());
  backdrop.addEventListener("click", () => toggleMobileRail(false));

  // Carga de archivos y drag & drop
  const fileInput = document.getElementById("file-input");
  const dropzone = document.getElementById("file-dropzone");
  fileInput.addEventListener("change", () => {
    if (fileInput.files?.[0]) handleFileSelected(fileInput.files[0]);
  });
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("is-dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("is-dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("is-dragover");
    if (e.dataTransfer?.files?.[0]) handleFileSelected(e.dataTransfer.files[0]);
  });

  document.getElementById("select-uploaded-col").addEventListener("change", (e) => {
    if (state.uploadedFile) {
      state.uploadedFile.selectedColumn = e.target.value;
      state.active_model = null;
      scheduleAnalyze(true);
    }
  });

  document.getElementById("btn-reset-series").addEventListener("click", () => {
    state.uploadedFile = null;
    state.active_model = null;
    fileInput.value = "";
    document.getElementById("dropzone-label").textContent = "Cargar archivo .csv, .txt o .xlsx";
    document.getElementById("dropzone-hint").textContent = "O arrastra una tabla con columna numérica";
    document.getElementById("uploaded-col-wrap").hidden = true;
    document.getElementById("btn-reset-series").hidden = true;
    scheduleAnalyze(true);
  });

  document.getElementById("select-preset").addEventListener("change", (e) => {
    state.preset = e.target.value;
    state.uploadedFile = null;
    state.active_model = null;
    document.getElementById("uploaded-col-wrap").hidden = true;
    document.getElementById("btn-reset-series").hidden = true;
    document.getElementById("dropzone-label").textContent = "Cargar archivo .csv, .txt o .xlsx";
    scheduleAnalyze(true);
  });

  // Normalización
  document.querySelectorAll('input[name="norm_type"]').forEach((r) => {
    r.addEventListener("change", () => {
      if (r.checked) {
        state.norm_type = r.value;
        state.active_model = null;
        syncNormControlsVisibility();
        scheduleAnalyze(true);
      }
    });
  });

  document.querySelectorAll("[data-norm-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.norm_mode = btn.dataset.normMode;
      syncNormControlsVisibility();
      scheduleAnalyze(true);
    });
  });

  document.getElementById("input-lambda").addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if (!Number.isNaN(v)) {
      state.lambda_manual = v;
      scheduleAnalyze();
    }
  });

  document.getElementById("input-gamma").addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    if (!Number.isNaN(v)) {
      state.gamma_manual = v;
      scheduleAnalyze();
    }
  });

  // Familias de modelos
  document.querySelectorAll('input[name="family"]').forEach((chk) => {
    chk.addEventListener("change", () => {
      const checked = Array.from(document.querySelectorAll('input[name="family"]:checked')).map((c) => c.value);
      if (checked.length === 0) {
        chk.checked = true;
        return;
      }
      state.families = checked;
      state.active_model = null;
      scheduleAnalyze(true);
    });
  });

  // Sliders
  const bindSlider = (id, valId, key) => {
    const el = document.getElementById(id);
    const out = document.getElementById(valId);
    el.addEventListener("input", () => {
      state[key] = Number(el.value);
      out.textContent = el.value;
      scheduleAnalyze();
    });
  };
  bindSlider("range-max-p", "val-max-p", "max_p");
  bindSlider("range-max-q", "val-max-q", "max_q");
  bindSlider("range-lags", "val-lags", "max_lags");
  bindSlider("range-forecast", "val-forecast", "n_forecast");
  bindSlider("range-sim", "val-sim", "n_sinteticas");

  // Semilla Box-Muller
  const reseed = () => {
    state.sim_seed = Math.floor(100 + Math.random() * 90000);
    scheduleAnalyze(true);
  };
  document.getElementById("btn-reseed").addEventListener("click", reseed);
  document.getElementById("btn-reseed-stage").addEventListener("click", reseed);

  // Selección de modelo activo desde Etapa 04
  document.getElementById("btn-activate-inspected").addEventListener("click", () => {
    if (state.inspected_model) {
      state.active_model = state.inspected_model;
      scheduleAnalyze(true);
    }
  });
  document.getElementById("btn-use-optimal").addEventListener("click", () => {
    state.active_model = null;
    state.inspected_model = null;
    scheduleAnalyze(true);
  });

  // Exportaciones CSV individuales y globales
  document.querySelectorAll("[data-export-csv]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const fname = btn.dataset.exportCsv;
      if (state.lastData?.csv?.[fname]) {
        downloadCsv(fname, state.lastData.csv[fname]);
      }
    });
  });

  document.getElementById("btn-download-all").addEventListener("click", () => {
    if (!state.lastData?.csv) return;
    Object.entries(state.lastData.csv).forEach(([fname, content], idx) => {
      setTimeout(() => downloadCsv(fname, content), idx * 140);
    });
  });

  // Exportaciones SVG de gráficas
  document.querySelectorAll("[data-svg-export]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const host = document.getElementById(btn.dataset.svgExport);
      const svg = host?.querySelector("svg");
      if (svg) exportSvgElement(svg, btn.dataset.svgName || "grafica.svg");
    });
  });

  // Redimensionamiento limpio
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    syncTabIndicator();
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (state.lastData) renderChartsForVisiblePanels(state.lastData);
    }, 120);
  });
}

window.addEventListener("DOMContentLoaded", () => {
  const params = new URLSearchParams(window.location.search);
  if (params.get("theme") === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("btn-theme").textContent = "Claro";
  }
  if (params.get("notebook") === "1") {
    state.notebookMode = true;
    const btnViewMode = document.getElementById("btn-view-mode");
    btnViewMode.setAttribute("aria-pressed", "true");
    btnViewMode.textContent = "Vista por etapa";
    document.getElementById("stage-nav").hidden = true;
  } else if (params.get("stage")) {
    state.currentStage = Math.max(1, Math.min(6, Number(params.get("stage")) || 1));
  }

  syncNormControlsVisibility();
  initEvents();
  setStage(state.currentStage);
  runAnalyze();

  // Renderizar ecuaciones KaTeX cuando cargue el script defer
  const tryKatex = (attempts = 0) => {
    if (window.renderMathInElement) {
      window.renderMathInElement(document.body, {
        delimiters: [
          { left: "$$", right: "$$", display: true },
          { left: "$", right: "$", display: false },
        ],
        throwOnError: false,
      });
    } else if (attempts < 15) {
      setTimeout(() => tryKatex(attempts + 1), 150);
    }
  };
  tryKatex();
});
