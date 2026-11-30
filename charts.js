/*
  Motor propio de gráficas científicas en SVG interactivo para series de tiempo Box-Jenkins.
  Usa directamente los tokens CSS del sistema (--ink, --muted, --accent, --crit, --line, --sheet)
  sin depender de librerías pesadas ni estilos prefabricados. Zero violeta/lavanda.
*/

const SIM_PALETTE = [
  "#1f2de6", // cobalto primario
  "#0f766e", // verde petróleo
  "#b45309", // ocre tostado
  "#1d6f42", // verde bosque
  "#b42318", // bermellón técnico
  "#335c67", // pizarra marina
  "#9a3412", // terracota
  "#0369a1", // azul cerúleo
  "#4d7c0f", // oliva técnico
  "#78350f", // siena
];

function fmtNum(v, dec = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return Number(v).toLocaleString("es-MX", {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  });
}

function niceTicks(minVal, maxVal, count = 5) {
  if (!Number.isFinite(minVal) || !Number.isFinite(maxVal)) return [0, 1];
  if (Math.abs(maxVal - minVal) < 1e-12) {
    const pad = Math.abs(minVal) * 0.1 || 1;
    minVal -= pad;
    maxVal += pad;
  }
  const span = maxVal - minVal;
  const rawStep = span / Math.max(count - 1, 1);
  const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const residual = rawStep / mag;
  let step;
  if (residual <= 1.5) step = 1 * mag;
  else if (residual <= 3.2) step = 2 * mag;
  else if (residual <= 7.5) step = 5 * mag;
  else step = 10 * mag;

  const niceMin = Math.floor(minVal / step) * step;
  const niceMax = Math.ceil(maxVal / step) * step;
  const ticks = [];
  for (let v = niceMin; v <= niceMax + step * 0.5; v += step) {
    ticks.push(Number(v.toPrecision(12)));
    if (ticks.length > 14) break;
  }
  return ticks;
}

function createSvgEl(tag, attrs = {}) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) el.setAttribute(k, String(v));
  }
  return el;
}

function ensureTooltip(host) {
  let tip = host.querySelector(".chart-tooltip");
  if (!tip) {
    tip = document.createElement("div");
    tip.className = "chart-tooltip";
    host.appendChild(tip);
  }
  return tip;
}

function positionTooltip(host, tip, clientX, clientY) {
  const rect = host.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  const tipW = tip.offsetWidth || 160;
  const tipH = tip.offsetHeight || 54;
  let left = x + 14;
  if (left + tipW > rect.width - 8) {
    left = Math.max(8, x - tipW - 14);
  }
  let top = Math.max(8, Math.min(rect.height - tipH - 8, y - tipH / 2));
  tip.style.left = `${left}px`;
  tip.style.top = `${top}px`;
}

export function exportSvgElement(svgEl, filename = "grafica.svg") {
  if (!svgEl) return;
  const clone = svgEl.cloneNode(true);
  const rootStyle = getComputedStyle(document.documentElement);
  const vars = ["--bg", "--sheet", "--ink", "--muted", "--accent", "--crit", "--line", "--line-strong", "--font-mono", "--font-text"];
  const stylePairs = vars.map((v) => `${v}:${rootStyle.getPropertyValue(v).trim()};`).join("");
  clone.setAttribute("style", `${stylePairs}background:${rootStyle.getPropertyValue("--sheet").trim()};`);
  const serializer = new XMLSerializer();
  const source = '<?xml version="1.0" encoding="UTF-8"?>\n' + serializer.serializeToString(clone);
  const blob = new Blob([source], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ---------------------------------------------------------------- 1. Serie histórica */
export function renderHistoricalChart(host, { t, values, meanValue, yLabel = "X(t)" }) {
  host.innerHTML = "";
  const tip = ensureTooltip(host);
  const W = Math.max(host.clientWidth || 680, 320);
  const H = W < 480 ? 280 : 360;
  const pad = { top: 20, right: 20, bottom: 38, left: 64 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const minY = Math.min(...values, meanValue);
  const maxY = Math.max(...values, meanValue);
  const yTicks = niceTicks(minY, maxY, 5);
  const y0 = yTicks[0];
  const y1 = yTicks[yTicks.length - 1];

  const xScale = (i) => pad.left + (values.length <= 1 ? plotW / 2 : (i / (values.length - 1)) * plotW);
  const yScale = (v) => pad.top + plotH - ((v - y0) / (y1 - y0 || 1)) * plotH;

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": `Gráfica temporal de ${values.length} observaciones`,
  });

  // Líneas horizontales de retícula
  for (const tick of yTicks) {
    const yy = yScale(tick);
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: yy, x2: W - pad.right, y2: yy,
      stroke: "var(--line)", "stroke-width": 1,
    }));
    const lbl = createSvgEl("text", {
      x: pad.left - 10, y: yy + 4,
      "text-anchor": "end",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    lbl.textContent = fmtNum(tick, Math.abs(tick) >= 100 ? 0 : 2);
    svg.appendChild(lbl);
  }

  // Línea de media muestral
  const yMean = yScale(meanValue);
  svg.appendChild(createSvgEl("line", {
    x1: pad.left, y1: yMean, x2: W - pad.right, y2: yMean,
    stroke: "var(--muted)", "stroke-width": 1, "stroke-dasharray": "4 4",
  }));

  // Eje X
  svg.appendChild(createSvgEl("line", {
    x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH,
    stroke: "var(--line-strong)", "stroke-width": 1,
  }));

  const xStep = Math.max(1, Math.ceil(t.length / (W < 520 ? 6 : 12)));
  t.forEach((tv, idx) => {
    if (idx % xStep !== 0 && idx !== t.length - 1) return;
    const xx = xScale(idx);
    svg.appendChild(createSvgEl("line", {
      x1: xx, y1: pad.top + plotH, x2: xx, y2: pad.top + plotH + 5,
      stroke: "var(--line-strong)",
    }));
    const tx = createSvgEl("text", {
      x: xx, y: H - 10,
      "text-anchor": "middle",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    tx.textContent = String(tv);
    svg.appendChild(tx);
  });

  // Área sutil bajo la curva
  const pts = values.map((v, i) => `${xScale(i).toFixed(1)},${yScale(v).toFixed(1)}`).join(" ");
  const areaPath = `M ${xScale(0).toFixed(1)},${(pad.top + plotH).toFixed(1)} L ${pts.replace(/ /g, " L ")} L ${xScale(values.length - 1).toFixed(1)},${(pad.top + plotH).toFixed(1)} Z`;
  svg.appendChild(createSvgEl("path", {
    d: areaPath,
    fill: "var(--accent)",
    "fill-opacity": "0.06",
  }));

  // Polilínea principal
  svg.appendChild(createSvgEl("polyline", {
    points: pts,
    fill: "none",
    stroke: "var(--accent)",
    "stroke-width": "2",
    "stroke-linejoin": "round",
    "stroke-linecap": "round",
  }));

  // Cursor vertical interactivo
  const crossLine = createSvgEl("line", {
    x1: 0, y1: pad.top, x2: 0, y2: pad.top + plotH,
    stroke: "var(--ink)", "stroke-width": 1, "stroke-dasharray": "2 2",
    opacity: "0",
  });
  svg.appendChild(crossLine);

  const dots = values.map((v, i) => {
    const c = createSvgEl("circle", {
      cx: xScale(i), cy: yScale(v), r: 3.8,
      fill: "var(--sheet)", stroke: "var(--accent)", "stroke-width": "1.8",
    });
    svg.appendChild(c);
    return c;
  });

  // Capa de captura de puntero
  const hit = createSvgEl("rect", {
    x: pad.left, y: pad.top, width: plotW, height: plotH,
    fill: "transparent", style: "cursor: crosshair;",
  });
  hit.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((ev.clientX - rect.left) / rect.width) * W - pad.left;
    const idx = Math.max(0, Math.min(values.length - 1, Math.round((relX / (plotW || 1)) * (values.length - 1))));
    const cx = xScale(idx);
    crossLine.setAttribute("x1", cx);
    crossLine.setAttribute("x2", cx);
    crossLine.setAttribute("opacity", "0.5");
    dots.forEach((d, j) => {
      d.setAttribute("r", j === idx ? "5.5" : "3.8");
      d.setAttribute("fill", j === idx ? "var(--accent)" : "var(--sheet)");
    });
    const diff = values[idx] - meanValue;
    tip.innerHTML = `t = ${t[idx]}<br>${yLabel} = ${fmtNum(values[idx], 3)}<br>Δȳ = ${diff >= 0 ? "+" : ""}${fmtNum(diff, 3)}`;
    tip.classList.add("is-visible");
    positionTooltip(host, tip, ev.clientX, ev.clientY);
  });
  hit.addEventListener("mouseleave", () => {
    crossLine.setAttribute("opacity", "0");
    dots.forEach((d) => {
      d.setAttribute("r", "3.8");
      d.setAttribute("fill", "var(--sheet)");
    });
    tip.classList.remove("is-visible");
  });
  svg.appendChild(hit);
  host.appendChild(svg);
  return svg;
}

/* ---------------------------------------------------------------- 2. Comparativa Original vs Normalizada */
export function renderDualNormChart(host, { t, original, transformada, normLabel }) {
  host.innerHTML = "";
  const tip = ensureTooltip(host);
  const W = Math.max(host.clientWidth || 680, 320);
  const H = W < 480 ? 370 : 420;
  const padL = 66;
  const padR = 20;
  const plotW = W - padL - padR;
  const panelH = (H - 76) / 2;
  const top1 = 22;
  const top2 = top1 + panelH + 34;

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": "Comparación entre serie original y serie transformada",
  });

  const xScale = (i) => padL + (t.length <= 1 ? plotW / 2 : (i / (t.length - 1)) * plotW);

  function drawPanel(vals, yTop, titleText, strokeColor, decDigits) {
    const ticks = niceTicks(Math.min(...vals), Math.max(...vals), 4);
    const v0 = ticks[0];
    const v1 = ticks[ticks.length - 1];
    const yScale = (v) => yTop + panelH - ((v - v0) / (v1 - v0 || 1)) * panelH;

    const head = createSvgEl("text", {
      x: padL, y: yTop - 8,
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    head.textContent = titleText;
    svg.appendChild(head);

    for (const tk of ticks) {
      const yy = yScale(tk);
      svg.appendChild(createSvgEl("line", {
        x1: padL, y1: yy, x2: W - padR, y2: yy,
        stroke: "var(--line)", "stroke-width": 1,
      }));
      const lbl = createSvgEl("text", {
        x: padL - 10, y: yy + 4,
        "text-anchor": "end",
        fill: "var(--muted)",
        "font-family": "var(--font-mono)",
        "font-size": "11.5",
      });
      lbl.textContent = fmtNum(tk, decDigits);
      svg.appendChild(lbl);
    }

    svg.appendChild(createSvgEl("line", {
      x1: padL, y1: yTop + panelH, x2: W - padR, y2: yTop + panelH,
      stroke: "var(--line-strong)",
    }));

    const pts = vals.map((v, i) => `${xScale(i).toFixed(1)},${yScale(v).toFixed(1)}`).join(" ");
    svg.appendChild(createSvgEl("polyline", {
      points: pts,
      fill: "none",
      stroke: strokeColor,
      "stroke-width": "2",
      "stroke-linejoin": "round",
    }));

    const circles = vals.map((v, i) => {
      const c = createSvgEl("circle", {
        cx: xScale(i), cy: yScale(v), r: 3.4,
        fill: "var(--sheet)", stroke: strokeColor, "stroke-width": "1.6",
      });
      svg.appendChild(c);
      return c;
    });

    return circles;
  }

  const dots1 = drawPanel(original, top1, "Muestra original X(t)", "var(--ink)", 1);
  const dots2 = drawPanel(transformada, top2, `Serie transformada · ${normLabel}`, "var(--accent)", 3);

  const xStep = Math.max(1, Math.ceil(t.length / (W < 520 ? 6 : 12)));
  t.forEach((tv, idx) => {
    if (idx % xStep !== 0 && idx !== t.length - 1) return;
    const tx = createSvgEl("text", {
      x: xScale(idx), y: H - 6,
      "text-anchor": "middle",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    tx.textContent = String(tv);
    svg.appendChild(tx);
  });

  const cross = createSvgEl("line", {
    x1: 0, y1: top1, x2: 0, y2: top2 + panelH,
    stroke: "var(--ink)", "stroke-dasharray": "2 2", opacity: "0",
  });
  svg.appendChild(cross);

  const hit = createSvgEl("rect", {
    x: padL, y: top1, width: plotW, height: top2 + panelH - top1,
    fill: "transparent", style: "cursor: crosshair;",
  });
  hit.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((ev.clientX - rect.left) / rect.width) * W - padL;
    const idx = Math.max(0, Math.min(t.length - 1, Math.round((relX / (plotW || 1)) * (t.length - 1))));
    const cx = xScale(idx);
    cross.setAttribute("x1", cx);
    cross.setAttribute("x2", cx);
    cross.setAttribute("opacity", "0.45");
    dots1.forEach((c, j) => c.setAttribute("r", j === idx ? "5" : "3.4"));
    dots2.forEach((c, j) => c.setAttribute("r", j === idx ? "5" : "3.4"));
    tip.innerHTML = `t = ${t[idx]}<br>Original: ${fmtNum(original[idx], 3)}<br>Transformada: ${fmtNum(transformada[idx], 4)}`;
    tip.classList.add("is-visible");
    positionTooltip(host, tip, ev.clientX, ev.clientY);
  });
  hit.addEventListener("mouseleave", () => {
    cross.setAttribute("opacity", "0");
    dots1.forEach((c) => c.setAttribute("r", "3.4"));
    dots2.forEach((c) => c.setAttribute("r", "3.4"));
    tip.classList.remove("is-visible");
  });
  svg.appendChild(hit);
  host.appendChild(svg);
  return svg;
}

/* ---------------------------------------------------------------- 3. Correlograma ACF / PACF con bandas de Anderson */
export function renderCorrelogramChart(host, { rows, field = "r_k", symbol = "Rₖ" }) {
  host.innerHTML = "";
  const tip = ensureTooltip(host);
  const W = Math.max(host.clientWidth || 520, 300);
  const H = 310;
  const pad = { top: 18, right: 18, bottom: 38, left: 54 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const vals = rows.map((r) => r[field]);
  const sup = rows.map((r) => r.lim_sup);
  const inf = rows.map((r) => r.lim_inf);
  const minAll = Math.min(-1.0, ...vals, ...inf);
  const maxAll = Math.max(1.0, ...vals, ...sup);
  const yTicks = [-1, -0.5, 0, 0.5, 1];
  const yMin = Math.min(minAll, -1.05);
  const yMax = Math.max(maxAll, 1.05);

  const xScale = (i) => pad.left + (rows.length <= 1 ? plotW / 2 : (i / (rows.length - 1)) * (plotW - 24) + 12);
  const yScale = (v) => pad.top + plotH - ((v - yMin) / (yMax - yMin)) * plotH;

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": `Correlograma ${symbol} con límites de Anderson al 95%`,
  });

  // Banda sombreada de aceptación Anderson 95%
  const topBand = rows.map((r, i) => `${xScale(i).toFixed(1)},${yScale(r.lim_sup).toFixed(1)}`);
  const botBand = [...rows].reverse().map((r, revIdx) => {
    const i = rows.length - 1 - revIdx;
    return `${xScale(i).toFixed(1)},${yScale(r.lim_inf).toFixed(1)}`;
  });
  svg.appendChild(createSvgEl("polygon", {
    points: [...topBand, ...botBand].join(" "),
    fill: "var(--crit)",
    "fill-opacity": "0.05",
  }));

  for (const tk of yTicks) {
    const yy = yScale(tk);
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: yy, x2: W - pad.right, y2: yy,
      stroke: tk === 0 ? "var(--line-strong)" : "var(--line)",
      "stroke-width": tk === 0 ? 1.2 : 1,
    }));
    const lbl = createSvgEl("text", {
      x: pad.left - 8, y: yy + 4,
      "text-anchor": "end",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "11.5",
    });
    lbl.textContent = tk.toFixed(1);
    svg.appendChild(lbl);
  }

  // Curvas Anderson L+ y L-
  svg.appendChild(createSvgEl("polyline", {
    points: topBand.join(" "),
    fill: "none",
    stroke: "var(--crit)",
    "stroke-width": "1.4",
    "stroke-dasharray": "5 4",
  }));
  svg.appendChild(createSvgEl("polyline", {
    points: botBand.reverse().join(" "),
    fill: "none",
    stroke: "var(--crit)",
    "stroke-width": "1.4",
    "stroke-dasharray": "5 4",
  }));

  const yZero = yScale(0);
  const markers = [];
  rows.forEach((r, i) => {
    const xx = xScale(i);
    const val = r[field];
    const yy = yScale(val);
    const isSig = i > 0 && (val > r.lim_sup || val < r.lim_inf);
    const stemColor = isSig ? "var(--crit)" : "var(--accent)";

    svg.appendChild(createSvgEl("line", {
      x1: xx, y1: yZero, x2: xx, y2: yy,
      stroke: stemColor, "stroke-width": "2.2",
    }));

    const dot = createSvgEl("circle", {
      cx: xx, cy: yy, r: isSig ? 4.8 : 4,
      fill: isSig ? "var(--crit)" : "var(--accent)",
      stroke: "var(--sheet)", "stroke-width": "1.4",
    });
    svg.appendChild(dot);
    markers.push(dot);

    const tx = createSvgEl("text", {
      x: xx, y: H - 10,
      "text-anchor": "middle",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    tx.textContent = String(r.k);
    svg.appendChild(tx);
  });

  const hit = createSvgEl("rect", {
    x: pad.left, y: pad.top, width: plotW, height: plotH,
    fill: "transparent", style: "cursor: crosshair;",
  });
  hit.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((ev.clientX - rect.left) / rect.width) * W - pad.left - 12;
    const idx = Math.max(0, Math.min(rows.length - 1, Math.round((relX / Math.max(plotW - 24, 1)) * (rows.length - 1))));
    const r = rows[idx];
    const val = r[field];
    const isSig = idx > 0 && (val > r.lim_sup || val < r.lim_inf);
    markers.forEach((m, j) => m.setAttribute("r", j === idx ? "6.2" : (j > 0 && (rows[j][field] > rows[j].lim_sup || rows[j][field] < rows[j].lim_inf) ? "4.8" : "4")));
    tip.innerHTML = `k = ${r.k}<br>${symbol} = ${fmtNum(val, 4)}<br>L⁺ = ${fmtNum(r.lim_sup, 4)} · L⁻ = ${fmtNum(r.lim_inf, 4)}${idx > 0 ? `<br>${isSig ? "Fuera de banda (significativo)" : "Dentro de banda 95%"}` : ""}`;
    tip.classList.add("is-visible");
    positionTooltip(host, tip, ev.clientX, ev.clientY);
  });
  hit.addEventListener("mouseleave", () => {
    markers.forEach((m, j) => {
      const sig = j > 0 && (rows[j][field] > rows[j].lim_sup || rows[j][field] < rows[j].lim_inf);
      m.setAttribute("r", sig ? "4.8" : "4");
    });
    tip.classList.remove("is-visible");
  });
  svg.appendChild(hit);
  host.appendChild(svg);
  return svg;
}

/* ---------------------------------------------------------------- 4. Pronóstico con abanico de confianza 95% */
export function renderForecastChart(host, { tHist, yHist, forecastRows, modelName }) {
  host.innerHTML = "";
  const tip = ensureTooltip(host);
  const W = Math.max(host.clientWidth || 680, 320);
  const H = W < 480 ? 300 : 380;
  const pad = { top: 20, right: 24, bottom: 38, left: 66 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const allT = [...tHist, ...forecastRows.map((r) => r.t)];
  const allVals = [
    ...yHist,
    ...forecastRows.map((r) => r.pronostico),
    ...forecastRows.map((r) => r.ic_inf),
    ...forecastRows.map((r) => r.ic_sup),
  ];
  const yTicks = niceTicks(Math.min(...allVals), Math.max(...allVals), 5);
  const y0 = yTicks[0];
  const y1 = yTicks[yTicks.length - 1];

  const totalN = allT.length;
  const xScale = (i) => pad.left + (totalN <= 1 ? plotW / 2 : (i / (totalN - 1)) * plotW);
  const yScale = (v) => pad.top + plotH - ((v - y0) / (y1 - y0 || 1)) * plotH;

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": `Histórico y pronóstico ${modelName} con intervalo de confianza al 95%`,
  });

  for (const tk of yTicks) {
    const yy = yScale(tk);
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: yy, x2: W - pad.right, y2: yy,
      stroke: "var(--line)",
    }));
    const lbl = createSvgEl("text", {
      x: pad.left - 10, y: yy + 4,
      "text-anchor": "end",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    lbl.textContent = fmtNum(tk, Math.abs(tk) >= 100 ? 0 : 2);
    svg.appendChild(lbl);
  }

  svg.appendChild(createSvgEl("line", {
    x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH,
    stroke: "var(--line-strong)",
  }));

  const nHist = yHist.length;
  const splitX = (xScale(nHist - 1) + xScale(nHist)) / 2;
  svg.appendChild(createSvgEl("line", {
    x1: splitX, y1: pad.top, x2: splitX, y2: pad.top + plotH,
    stroke: "var(--line-strong)", "stroke-dasharray": "3 3",
  }));

  // Polígono IC 95%
  const supPts = forecastRows.map((r, j) => `${xScale(nHist + j).toFixed(1)},${yScale(r.ic_sup).toFixed(1)}`);
  const infPts = [...forecastRows].reverse().map((r, rev) => {
    const j = forecastRows.length - 1 - rev;
    return `${xScale(nHist + j).toFixed(1)},${yScale(r.ic_inf).toFixed(1)}`;
  });
  svg.appendChild(createSvgEl("polygon", {
    points: [...supPts, ...infPts].join(" "),
    fill: "var(--accent)",
    "fill-opacity": "0.13",
  }));
  svg.appendChild(createSvgEl("polyline", {
    points: supPts.join(" "),
    fill: "none",
    stroke: "var(--accent)",
    "stroke-opacity": "0.45",
    "stroke-width": "1",
    "stroke-dasharray": "3 3",
  }));
  svg.appendChild(createSvgEl("polyline", {
    points: infPts.reverse().join(" "),
    fill: "none",
    stroke: "var(--accent)",
    "stroke-opacity": "0.45",
    "stroke-width": "1",
    "stroke-dasharray": "3 3",
  }));

  // Serie histórica
  const histPts = yHist.map((v, i) => `${xScale(i).toFixed(1)},${yScale(v).toFixed(1)}`).join(" ");
  svg.appendChild(createSvgEl("polyline", {
    points: histPts,
    fill: "none",
    stroke: "var(--ink)",
    "stroke-width": "1.9",
  }));

  // Conector punteado hacia pronóstico
  if (forecastRows.length > 0) {
    svg.appendChild(createSvgEl("line", {
      x1: xScale(nHist - 1), y1: yScale(yHist[nHist - 1]),
      x2: xScale(nHist), y2: yScale(forecastRows[0].pronostico),
      stroke: "var(--accent)", "stroke-width": "1.6", "stroke-dasharray": "3 3",
    }));
  }

  // Línea de pronóstico
  const fcPts = forecastRows.map((r, j) => `${xScale(nHist + j).toFixed(1)},${yScale(r.pronostico).toFixed(1)}`).join(" ");
  svg.appendChild(createSvgEl("polyline", {
    points: fcPts,
    fill: "none",
    stroke: "var(--accent)",
    "stroke-width": "2.5",
  }));

  yHist.forEach((v, i) => {
    svg.appendChild(createSvgEl("circle", {
      cx: xScale(i), cy: yScale(v), r: 3.2,
      fill: "var(--sheet)", stroke: "var(--ink)", "stroke-width": "1.5",
    }));
  });

  forecastRows.forEach((r, j) => {
    svg.appendChild(createSvgEl("circle", {
      cx: xScale(nHist + j), cy: yScale(r.pronostico), r: 4.3,
      fill: "var(--accent)", stroke: "var(--sheet)", "stroke-width": "1.5",
    }));
  });

  const xStep = Math.max(1, Math.ceil(totalN / (W < 520 ? 6 : 12)));
  allT.forEach((tv, idx) => {
    if (idx % xStep !== 0 && idx !== totalN - 1) return;
    const tx = createSvgEl("text", {
      x: xScale(idx), y: H - 10,
      "text-anchor": "middle",
      fill: idx >= nHist ? "var(--accent)" : "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    tx.textContent = String(tv);
    svg.appendChild(tx);
  });

  const cross = createSvgEl("line", {
    x1: 0, y1: pad.top, x2: 0, y2: pad.top + plotH,
    stroke: "var(--ink)", "stroke-dasharray": "2 2", opacity: "0",
  });
  svg.appendChild(cross);

  const hit = createSvgEl("rect", {
    x: pad.left, y: pad.top, width: plotW, height: plotH,
    fill: "transparent", style: "cursor: crosshair;",
  });
  hit.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((ev.clientX - rect.left) / rect.width) * W - pad.left;
    const idx = Math.max(0, Math.min(totalN - 1, Math.round((relX / (plotW || 1)) * (totalN - 1))));
    const cx = xScale(idx);
    cross.setAttribute("x1", cx);
    cross.setAttribute("x2", cx);
    cross.setAttribute("opacity", "0.45");
    if (idx < nHist) {
      tip.innerHTML = `Histórico · t = ${tHist[idx]}<br>X(t) = ${fmtNum(yHist[idx], 2)}`;
    } else {
      const r = forecastRows[idx - nHist];
      tip.innerHTML = `Paso +${r.paso} (t = ${r.t})<br>Pronóstico: ${fmtNum(r.pronostico, 2)}<br>IC 95%: [${fmtNum(r.ic_inf, 2)}, ${fmtNum(r.ic_sup, 2)}]`;
    }
    tip.classList.add("is-visible");
    positionTooltip(host, tip, ev.clientX, ev.clientY);
  });
  hit.addEventListener("mouseleave", () => {
    cross.setAttribute("opacity", "0");
    tip.classList.remove("is-visible");
  });
  svg.appendChild(hit);
  host.appendChild(svg);
  return svg;
}

/* ---------------------------------------------------------------- 5. Trayectorias sintéticas Box-Muller */
export function renderSimulationChart(host, legendHost, { t, historical, trajectories }) {
  host.innerHTML = "";
  if (legendHost) legendHost.innerHTML = "";
  const tip = ensureTooltip(host);
  const W = Math.max(host.clientWidth || 680, 320);
  const H = W < 480 ? 310 : 390;
  const pad = { top: 20, right: 20, bottom: 38, left: 66 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const flatSim = trajectories.flat();
  const allVals = [...historical, ...flatSim];
  const yTicks = niceTicks(Math.min(...allVals), Math.max(...allVals), 5);
  const y0 = yTicks[0];
  const y1 = yTicks[yTicks.length - 1];

  const xScale = (i) => pad.left + (t.length <= 1 ? plotW / 2 : (i / (t.length - 1)) * plotW);
  const yScale = (v) => pad.top + plotH - ((v - y0) / (y1 - y0 || 1)) * plotH;

  const svg = createSvgEl("svg", {
    class: "chart-svg",
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": `Comparación entre serie histórica y ${trajectories.length} muestras sintéticas Box-Muller`,
  });

  for (const tk of yTicks) {
    const yy = yScale(tk);
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: yy, x2: W - pad.right, y2: yy,
      stroke: "var(--line)",
    }));
    const lbl = createSvgEl("text", {
      x: pad.left - 10, y: yy + 4,
      "text-anchor": "end",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    lbl.textContent = fmtNum(tk, Math.abs(tk) >= 100 ? 0 : 2);
    svg.appendChild(lbl);
  }

  svg.appendChild(createSvgEl("line", {
    x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH,
    stroke: "var(--line-strong)",
  }));

  const simLines = trajectories.map((traj, sIdx) => {
    const color = SIM_PALETTE[sIdx % SIM_PALETTE.length];
    const pts = traj.map((v, i) => `${xScale(i).toFixed(1)},${yScale(v).toFixed(1)}`).join(" ");
    const pl = createSvgEl("polyline", {
      points: pts,
      fill: "none",
      stroke: color,
      "stroke-width": "1.5",
      "stroke-opacity": "0.62",
      "stroke-linejoin": "round",
    });
    svg.appendChild(pl);
    return { el: pl, color };
  });

  // Serie histórica firme encima
  const histPts = historical.map((v, i) => `${xScale(i).toFixed(1)},${yScale(v).toFixed(1)}`).join(" ");
  const histLine = createSvgEl("polyline", {
    points: histPts,
    fill: "none",
    stroke: "var(--ink)",
    "stroke-width": "2.6",
    "stroke-linejoin": "round",
  });
  svg.appendChild(histLine);

  const xStep = Math.max(1, Math.ceil(t.length / (W < 520 ? 6 : 12)));
  t.forEach((tv, idx) => {
    if (idx % xStep !== 0 && idx !== t.length - 1) return;
    const tx = createSvgEl("text", {
      x: xScale(idx), y: H - 10,
      "text-anchor": "middle",
      fill: "var(--muted)",
      "font-family": "var(--font-mono)",
      "font-size": "12",
    });
    tx.textContent = String(tv);
    svg.appendChild(tx);
  });

  // Leyenda interactiva para resaltar cada serie sintética
  let pinnedIdx = null;
  function highlightSim(activeIdx) {
    simLines.forEach((item, j) => {
      if (activeIdx === null) {
        item.el.setAttribute("stroke-opacity", "0.62");
        item.el.setAttribute("stroke-width", "1.5");
      } else if (j === activeIdx) {
        item.el.setAttribute("stroke-opacity", "1");
        item.el.setAttribute("stroke-width", "2.6");
      } else {
        item.el.setAttribute("stroke-opacity", "0.14");
        item.el.setAttribute("stroke-width", "1.2");
      }
    });
  }

  if (legendHost) {
    const histTag = document.createElement("span");
    histTag.className = "legend-item";
    histTag.innerHTML = `<span class="legend-swatch" style="background:var(--ink);height:3px"></span>Histórica`;
    legendHost.appendChild(histTag);

    simLines.forEach((item, sIdx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "legend-item";
      btn.innerHTML = `<span class="legend-swatch" style="background:${item.color}"></span>Sintética ${sIdx + 1}`;
      btn.addEventListener("mouseenter", () => {
        if (pinnedIdx === null) highlightSim(sIdx);
      });
      btn.addEventListener("mouseleave", () => {
        if (pinnedIdx === null) highlightSim(null);
      });
      btn.addEventListener("click", () => {
        pinnedIdx = pinnedIdx === sIdx ? null : sIdx;
        highlightSim(pinnedIdx);
      });
      legendHost.appendChild(btn);
    });
  }

  const cross = createSvgEl("line", {
    x1: 0, y1: pad.top, x2: 0, y2: pad.top + plotH,
    stroke: "var(--ink)", "stroke-dasharray": "2 2", opacity: "0",
  });
  svg.appendChild(cross);

  const hit = createSvgEl("rect", {
    x: pad.left, y: pad.top, width: plotW, height: plotH,
    fill: "transparent", style: "cursor: crosshair;",
  });
  hit.addEventListener("mousemove", (ev) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((ev.clientX - rect.left) / rect.width) * W - pad.left;
    const idx = Math.max(0, Math.min(t.length - 1, Math.round((relX / (plotW || 1)) * (t.length - 1))));
    const cx = xScale(idx);
    cross.setAttribute("x1", cx);
    cross.setAttribute("x2", cx);
    cross.setAttribute("opacity", "0.45");

    const simAtT = trajectories.map((tr) => tr[idx]);
    const simMean = simAtT.reduce((a, b) => a + b, 0) / Math.max(simAtT.length, 1);
    const extra = pinnedIdx !== null ? `<br>Sintética ${pinnedIdx + 1}: ${fmtNum(trajectories[pinnedIdx][idx], 2)}` : `<br>Media sintética: ${fmtNum(simMean, 2)}`;
    tip.innerHTML = `t = ${t[idx]}<br>Histórica: ${fmtNum(historical[idx], 2)}${extra}`;
    tip.classList.add("is-visible");
    positionTooltip(host, tip, ev.clientX, ev.clientY);
  });
  hit.addEventListener("mouseleave", () => {
    cross.setAttribute("opacity", "0");
    tip.classList.remove("is-visible");
  });
  svg.appendChild(hit);
  host.appendChild(svg);
  return svg;
}
