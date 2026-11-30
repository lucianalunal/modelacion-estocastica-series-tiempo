/*
  Réplica numérica exacta de `main.py` y `server.py` en JavaScript puro.
  Permite que la aplicación funcione de forma idéntica en sitios estáticos como GitHub Pages
  cuando el servidor local de Python (`server.py`) no está presente.
*/

const PI_APROX = 3.14;
const Z_CRIT_95 = 1.959963984540054; // scipy.stats.norm.ppf(0.975)

export const SERIE_HIDROLOGICA_18 = [
  2304.3, 3388.5, 3244.0, 3291.4, 2385.4, 4415.9,
  3234.8, 3748.6, 4027.1, 2454.4, 2536.1, 2698.1,
  3348.6, 3070.1, 2875.8, 3623.6, 3909.1, 2768.5,
];
export const SERIE_PRUEBA_6 = [18.0, 23.0, 14.0, 30.0, 25.0, 16.0];

function safeFloat(v) {
  if (v === null || v === undefined) return null;
  const f = Number(v);
  return Number.isFinite(f) ? f : null;
}

function mean(arr) {
  let s = 0;
  for (let i = 0; i < arr.length; i++) s += arr[i];
  return s / arr.length;
}

function variance(arr, ddof = 0) {
  if (arr.length <= ddof) return 0.0;
  const m = mean(arr);
  let s = 0;
  for (let i = 0; i < arr.length; i++) {
    const d = arr[i] - m;
    s += d * d;
  }
  return s / (arr.length - ddof);
}

function std(arr, ddof = 0) {
  return Math.sqrt(variance(arr, ddof));
}

function median(arr) {
  const sorted = [...arr].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

export function calcularAsimetria(datos) {
  const n = datos.length;
  const s0 = std(datos, 0);
  if (n < 3 || s0 < 1e-12) return 0.0;
  const m = mean(datos);
  let m2 = 0;
  let m3 = 0;
  for (let i = 0; i < n; i++) {
    const d = datos[i] - m;
    const d2 = d * d;
    m2 += d2;
    m3 += d2 * d;
  }
  m2 /= n;
  m3 /= n;
  const g1 = m3 / Math.pow(m2, 1.5);
  return (Math.sqrt(n * (n - 1)) / (n - 2)) * g1;
}

export function calcularCurtosis(datos) {
  const n = datos.length;
  const s0 = std(datos, 0);
  if (n < 4 || s0 < 1e-12) return [0.0, 3.0];
  const m = mean(datos);
  let m2 = 0;
  let m4 = 0;
  for (let i = 0; i < n; i++) {
    const d = datos[i] - m;
    const d2 = d * d;
    m2 += d2;
    m4 += d2 * d2;
  }
  m2 /= n;
  m4 /= n;
  const exceso = ((n - 1) / ((n - 2) * (n - 3))) * ((n + 1) * (m4 / (m2 * m2)) - 3 * (n - 1));
  return [exceso, exceso + 3.0];
}

/* Minimización acotada de Brent (equivalente a scipy.optimize.minimize_scalar(..., method="bounded")) */
function minimizeScalarBounded(fn, lower, upper, xatol = 1e-6, maxIter = 500) {
  const golden = 0.3819660112501051;
  let a = lower;
  let b = upper;
  let x = a + golden * (b - a);
  let w = x;
  let v = x;
  let fx = fn(x);
  let fw = fx;
  let fv = fx;
  let d = 0.0;
  let e = 0.0;

  for (let iter = 0; iter < maxIter; iter++) {
    const xm = 0.5 * (a + b);
    const tol1 = xatol * Math.abs(x) + 1e-10;
    const tol2 = 2.0 * tol1;
    if (Math.abs(x - xm) <= tol2 - 0.5 * (b - a)) break;

    let rat = 0.0;
    let useGolden = true;
    if (Math.abs(e) > tol1) {
      const r = (x - w) * (fx - fv);
      let q = (x - v) * (fx - fw);
      let p = (x - v) * q - (x - w) * r;
      q = 2.0 * (q - r);
      if (q > 0.0) p = -p;
      q = Math.abs(q);
      const etemp = e;
      e = d;
      if (Math.abs(p) < Math.abs(0.5 * q * etemp) && p > q * (a - x) && p < q * (b - x)) {
        d = p / q;
        const uTmp = x + d;
        if (uTmp - a < tol2 || b - uTmp < tol2) {
          d = xm - x >= 0 ? tol1 : -tol1;
        }
        useGolden = false;
      }
    }
    if (useGolden) {
      e = (x >= xm ? a : b) - x;
      d = golden * e;
    }

    const u = Math.abs(d) >= tol1 ? x + d : x + (d >= 0 ? tol1 : -tol1);
    const fu = fn(u);

    if (fu <= fx) {
      if (u >= x) a = x;
      else b = x;
      v = w; fv = fw;
      w = x; fw = fx;
      x = u; fx = fu;
    } else {
      if (u < x) a = u;
      else b = u;
      if (fu <= fw || w === x) {
        v = w; fv = fw;
        w = u; fw = fu;
      } else if (fu <= fv || v === x || v === w) {
        v = u; fv = fu;
      }
    }
    void rat;
  }
  return x;
}

class TransformadorJS {
  constructor(tipo = "ninguna", lmbdaManual = null, gammaManual = null) {
    this.tipo = tipo.toLowerCase();
    this.lmbdaManual = lmbdaManual;
    this.gammaManual = gammaManual;
    this.params = {};
    this.columns = [];
    this.rows = [];
  }

  static boxcoxDirecto(xAdj, lmbda) {
    if (Math.abs(lmbda) < 1e-8) return xAdj.map((v) => Math.log(v));
    return xAdj.map((v) => (Math.pow(v, lmbda) - 1.0) / lmbda);
  }

  static boxcoxInverso(yArr, lmbda, c = 0.0) {
    if (Math.abs(lmbda) < 1e-8) return yArr.map((v) => Math.exp(v) - c);
    return yArr.map((v) => Math.pow(Math.max(v * lmbda + 1.0, 1e-12), 1.0 / lmbda) - c);
  }

  optimizarLambda(xAdj) {
    return minimizeScalarBounded((lmbda) => {
      const yBc = TransformadorJS.boxcoxDirecto(xAdj, lmbda);
      if (yBc.some((v) => !Number.isFinite(v)) || std(yBc, 0) < 1e-12) return 1e6;
      const g = calcularAsimetria(yBc);
      return g * g;
    }, -3.0, 3.0);
  }

  optimizarGamma(yCentrado, cuBoxcox) {
    if (Math.abs(cuBoxcox - 3.0) < 1e-12) return 1.0;
    const [lo, hi] = cuBoxcox < 3.0 ? [0.05, 0.999] : [1.001, 5.0];
    return minimizeScalarBounded((gamma) => {
      const tVal = yCentrado.map((yc) => (yc >= 0 ? 1.0 : -1.0) * Math.pow(Math.abs(yc), gamma));
      if (tVal.some((v) => !Number.isFinite(v)) || std(tVal, 0) < 1e-12) return 1e6;
      const [, cu] = calcularCurtosis(tVal);
      return (cu - 3.0) * (cu - 3.0);
    }, lo, hi);
  }

  transformar(x) {
    const minX = Math.min(...x);
    const c = minX <= 0 ? Math.abs(minX) + 1.0 : 0.0;
    const xAdj = x.map((v) => v + c);

    if (this.tipo === "ninguna") {
      this.params = {};
      this.columns = ["i", "X (Original)", "Dato Transformado"];
      this.rows = x.map((v, idx) => ({
        i: idx + 1,
        "X (Original)": safeFloat(v),
        "Dato Transformado": safeFloat(v),
      }));
      return [...x];
    }

    if (this.tipo === "log") {
      const yLog = xAdj.map((v) => Math.log(v));
      const yBar = mean(yLog);
      this.params = { c, y_media: yBar };
      const inv = this.invertir(yLog);
      this.columns = ["i", "X (Original)", "Y = ln(X)", "Y - Y_media (Centrado)", "X Desnormalizado"];
      this.rows = x.map((v, idx) => ({
        i: idx + 1,
        "X (Original)": safeFloat(v),
        "Y = ln(X)": safeFloat(yLog[idx]),
        "Y - Y_media (Centrado)": safeFloat(yLog[idx] - yBar),
        "X Desnormalizado": safeFloat(inv[idx]),
      }));
      return yLog;
    }

    if (this.tipo === "box-cox") {
      const lmbda = this.lmbdaManual !== null ? Number(this.lmbdaManual) : this.optimizarLambda(xAdj);
      const y1 = TransformadorJS.boxcoxDirecto(xAdj, lmbda);
      const yBar = mean(y1);
      this.params = { lambda: lmbda, y_media: yBar, c };
      const inv = this.invertir(y1);
      this.columns = ["i", "X (Dato original)", "Y1 (Box-Cox)", "Y_i - Y_media (Centrado)", "X Desnormalizado"];
      this.rows = x.map((v, idx) => ({
        i: idx + 1,
        "X (Dato original)": safeFloat(v),
        "Y1 (Box-Cox)": safeFloat(y1[idx]),
        "Y_i - Y_media (Centrado)": safeFloat(y1[idx] - yBar),
        "X Desnormalizado": safeFloat(inv[idx]),
      }));
      return y1;
    }

    // doble_potencia (TSPT)
    const lmbda = this.lmbdaManual !== null ? Number(this.lmbdaManual) : this.optimizarLambda(xAdj);
    const y1 = TransformadorJS.boxcoxDirecto(xAdj, lmbda);
    const yBar = mean(y1);
    const yCentrado = y1.map((v) => v - yBar);
    const [, cuBc] = calcularCurtosis(y1);
    const gamma = this.gammaManual !== null ? Number(this.gammaManual) : this.optimizarGamma(yCentrado, cuBc);

    const signo = yCentrado.map((yc) => (yc >= 0 ? 1 : -1));
    const absPot = yCentrado.map((yc) => Math.pow(Math.abs(yc), gamma));
    const tFinal = absPot.map((ap, i) => signo[i] * ap);

    this.params = { lambda: lmbda, y_media: yBar, gamma, c };
    const inv = this.invertir(tFinal);
    this.columns = [
      "i",
      "X (Dato original)",
      "Y1 (Box-Cox)",
      "Y_i - Y_media (Centrado)",
      "Signo",
      "|Y_i - Y_media|^gamma",
      "T_i (Doble Potencia)",
      "X Desnormalizado",
    ];
    this.rows = x.map((v, idx) => ({
      i: idx + 1,
      "X (Dato original)": safeFloat(v),
      "Y1 (Box-Cox)": safeFloat(y1[idx]),
      "Y_i - Y_media (Centrado)": safeFloat(yCentrado[idx]),
      Signo: signo[idx],
      "|Y_i - Y_media|^gamma": safeFloat(absPot[idx]),
      "T_i (Doble Potencia)": safeFloat(tFinal[idx]),
      "X Desnormalizado": safeFloat(inv[idx]),
    }));
    return tFinal;
  }

  invertir(yTrans) {
    if (this.tipo === "ninguna") return [...yTrans];
    if (this.tipo === "log") {
      const c = this.params.c ?? 0.0;
      return yTrans.map((v) => Math.exp(v) - c);
    }
    if (this.tipo === "box-cox") {
      return TransformadorJS.boxcoxInverso(yTrans, this.params.lambda ?? 1.0, this.params.c ?? 0.0);
    }
    const lmbda = this.params.lambda ?? 1.0;
    const yBar = this.params.y_media ?? 0.0;
    const gamma = this.params.gamma ?? 1.0;
    const c = this.params.c ?? 0.0;
    const yBcRec = yTrans.map((vt) => (vt >= 0 ? 1.0 : -1.0) * Math.pow(Math.abs(vt), 1.0 / gamma) + yBar);
    return TransformadorJS.boxcoxInverso(yBcRec, lmbda, c);
  }
}

function solveLinear(A, b) {
  const n = b.length;
  const M = A.map((row, i) => [...row, b[i]]);
  for (let col = 0; col < n; col++) {
    let maxRow = col;
    for (let r = col + 1; r < n; r++) {
      if (Math.abs(M[r][col]) > Math.abs(M[maxRow][col])) maxRow = r;
    }
    [M[col], M[maxRow]] = [M[maxRow], M[col]];
    if (Math.abs(M[col][col]) < 1e-12) return new Array(n).fill(0);
    for (let r = col + 1; r < n; r++) {
      const factor = M[r][col] / M[col][col];
      for (let c = col; c <= n; c++) M[r][c] -= factor * M[col][c];
    }
  }
  const x = new Array(n).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    let s = M[i][n];
    for (let j = i + 1; j < n; j++) s -= M[i][j] * x[j];
    x[i] = s / M[i][i];
  }
  return x;
}

function calcularAutocovYAutocorr(datos, maxLags = 8) {
  const N = datos.length;
  const xBar = mean(datos);
  const mLags = Math.min(maxLags, N - 1);
  const cK = new Array(mLags + 1).fill(0);
  for (let k = 0; k <= mLags; k++) {
    let suma = 0;
    for (let t = 0; t < N - k; t++) {
      suma += (datos[t] - xBar) * (datos[t + k] - xBar);
    }
    cK[k] = suma / N;
  }
  const c0 = cK[0];
  const rK = c0 > 0 ? cK.map((v) => v / c0) : new Array(mLags + 1).fill(0);
  return [cK, rK];
}

function calcularPacfYuleWalker(rK, maxLags = 8) {
  const mLags = Math.min(maxLags, rK.length - 1);
  const pacf = new Array(mLags + 1).fill(0);
  pacf[0] = 1.0;
  for (let k = 1; k <= mLags; k++) {
    if (k === 1) {
      pacf[1] = rK[1];
    } else if (k === 2) {
      const denom = 1.0 - rK[1] * rK[1];
      pacf[2] = Math.abs(denom) > 1e-8 ? (rK[2] - rK[1] * rK[1]) / denom : 0.0;
    } else if (k === 3) {
      const [r1, r2, r3] = [rK[1], rK[2], rK[3]];
      const denom = (1.0 - r2) * (1.0 - 2.0 * r1 * r1 + r2);
      pacf[3] = Math.abs(denom) > 1e-8
        ? ((r1 - r3) * (r1 * r1 - r2) - (1.0 - r2) * (r1 * r2 - r3)) / denom
        : 0.0;
    } else {
      const R = Array.from({ length: k }, (_, i) =>
        Array.from({ length: k }, (__, j) => rK[Math.abs(i - j)])
      );
      const phiK = solveLinear(R, rK.slice(1, k + 1));
      pacf[k] = phiK[phiK.length - 1];
    }
  }
  return pacf;
}

function calcularBandasAnderson(N, maxLags = 8) {
  const limSup = [];
  const limInf = [];
  const nMenosK = [];
  const raizNK1 = [];
  for (let k = 0; k <= maxLags; k++) {
    const denom = N - k;
    const rad = N - k - 1;
    nMenosK.push(denom);
    if (rad >= 0 && denom > 0) {
      const rz = Math.sqrt(rad);
      raizNK1.push(rz);
      limSup.push((-1.0 + 1.96 * rz) / denom);
      limInf.push((-1.0 - 1.96 * rz) / denom);
    } else {
      raizNK1.push(0.0);
      limSup.push(1.96 / Math.sqrt(N));
      limInf.push(-1.96 / Math.sqrt(N));
    }
  }
  return [limSup, limInf, nMenosK, raizNK1];
}

function estimarAr(z, p) {
  if (p <= 0) return [[], [...z]];
  const N = z.length;
  const [, rK] = calcularAutocovYAutocorr(z, Math.max(p + 1, 4));
  const r1 = rK[1] ?? 0;
  const r2 = rK[2] ?? 0;
  const r3 = rK[3] ?? 0;
  let phi = [];

  if (p === 1) {
    phi = [r1];
  } else if (p === 2) {
    const denom = 1.0 - r1 * r1;
    phi = Math.abs(denom) > 1e-8 ? [(r1 * (1.0 - r2)) / denom, (r2 - r1 * r1) / denom] : [r1, 0.0];
  } else if (p === 3) {
    const denom = (1.0 - r2) * (1.0 - 2.0 * r1 * r1 + r2);
    if (Math.abs(denom) > 1e-8) {
      phi = [
        ((1.0 - r1 * r1) * (r1 - r3) - (1.0 - r2) * (r1 * r2 - r3)) / denom,
        ((1.0 - r2) * (r2 + r2 * r2 - r1 * r1 - r1 * r3)) / denom,
        ((r1 - r3) * (r1 * r1 - r2) - (1.0 - r2) * (r1 * r2 - r3)) / denom,
      ];
    } else {
      phi = [r1, 0.0, 0.0];
    }
  } else {
    const R = Array.from({ length: p }, (_, i) =>
      Array.from({ length: p }, (__, j) => rK[Math.abs(i - j)])
    );
    phi = solveLinear(R, rK.slice(1, p + 1));
  }

  const eps = new Array(N).fill(0);
  for (let t = p; t < N; t++) {
    let arSum = 0;
    for (let i = 0; i < p; i++) arSum += phi[i] * z[t - 1 - i];
    eps[t] = z[t] - arSum;
  }
  return [phi, eps];
}

function estimarMaBoxJenkins(serieBase, q, maxIter = 50, tol = 1e-6) {
  if (q <= 0) {
    const [cK] = calcularAutocovYAutocorr(serieBase, 1);
    return [[], cK[0], []];
  }
  const [cK] = calcularAutocovYAutocorr(serieBase, q);
  const C0 = cK[0];
  if (C0 <= 1e-12) return [new Array(q).fill(0), 1e-8, []];

  let theta = new Array(q).fill(0);
  let sigma2 = C0;
  const historial = [{ iter: 0, sigma_eps2: sigma2, theta: [...theta] }];

  let mejorTheta = [...theta];
  let mejorSigma2 = sigma2;

  for (let it = 1; it <= maxIter; it++) {
    const thetaPrev = [...theta];
    const sigma2Prev = sigma2;
    let thetaNuevo = new Array(q).fill(0);

    for (let j = 1; j <= q; j++) {
      let sumaProd = 0;
      for (let m = 1; m <= q - j; m++) {
        sumaProd += thetaPrev[m - 1] * thetaPrev[m + j - 1];
      }
      thetaNuevo[j - 1] = -(cK[j] / sigma2Prev - sumaProd);
    }

    const sumSq = thetaNuevo.reduce((a, b) => a + b * b, 0);
    if (thetaNuevo.some((v) => !Number.isFinite(v)) || sumSq > 4.0) {
      const norma = Math.sqrt(sumSq);
      if (norma > 0.99) {
        thetaNuevo = thetaNuevo.map((v) => v * (0.95 / norma));
      }
      const sumSq2 = thetaNuevo.reduce((a, b) => a + b * b, 0);
      const sigma2Nuevo = C0 / (1.0 + sumSq2);
      mejorTheta = thetaNuevo;
      mejorSigma2 = sigma2Nuevo;
      historial.push({ iter: it, sigma_eps2: sigma2Nuevo, theta: [...thetaNuevo] });
      break;
    }

    const sigma2Nuevo = C0 / (1.0 + sumSq);
    theta = thetaNuevo;
    sigma2 = sigma2Nuevo;
    mejorTheta = [...theta];
    mejorSigma2 = sigma2;
    historial.push({ iter: it, sigma_eps2: sigma2, theta: [...theta] });

    if (Math.abs(sigma2 - sigma2Prev) < tol) break;
  }

  return [mejorTheta, mejorSigma2, historial];
}

class ModeloBoxJenkinsJS {
  constructor(p = 0, q = 0) {
    this.p = p;
    this.q = q;
    this.mu = 0;
    this.phi = [];
    this.theta = [];
    this.sigma2 = 0;
    this.aic = 0;
    this.bic = 0;
    this.datos = [];
    this.historial_ma = [];
  }

  get nombre() {
    if (this.p > 0 && this.q === 0) return `AR(${this.p})`;
    if (this.p === 0 && this.q > 0) return `MA(${this.q})`;
    return `ARMA(${this.p},${this.q})`;
  }

  get familia() {
    if (this.p > 0 && this.q === 0) return "AR(p)";
    if (this.p === 0 && this.q > 0) return "MA(q)";
    return "ARMA(p,q)";
  }

  fit(datos) {
    this.datos = [...datos];
    const N = datos.length;
    this.mu = mean(datos);
    const z = datos.map((v) => v - this.mu);

    let epsAr = [...z];
    if (this.p > 0) {
      [this.phi, epsAr] = estimarAr(z, this.p);
    }

    const serieParaMa = this.p > 0 ? epsAr.slice(this.p) : z;
    let sigma2Ma = 0;
    if (this.q > 0) {
      [this.theta, sigma2Ma, this.historial_ma] = estimarMaBoxJenkins(serieParaMa, this.q);
    }

    const eps = new Array(N).fill(0);
    const inicio = this.p > 0 ? Math.max(this.p, 1) : 0;
    const clipLim = 1e6 * (std(z, 0) + 1.0);

    for (let t = inicio; t < N; t++) {
      let arPart = 0;
      for (let i = 0; i < this.p; i++) arPart += this.phi[i] * z[t - 1 - i];
      let maPart = 0;
      for (let j = 0; j < Math.min(this.q, t); j++) maPart += this.theta[j] * eps[t - 1 - j];
      const epsT = z[t] - arPart + maPart;
      eps[t] = Math.max(-clipLim, Math.min(clipLim, epsT));
    }

    const residuos = this.p > 0 ? eps.slice(this.p) : eps;
    const gl = Math.max(residuos.length - this.p - this.q, 1);
    const sigma2Res = residuos.reduce((a, b) => a + b * b, 0) / gl;
    this.sigma2 = this.p === 0 && this.q > 0 && sigma2Ma > 0 ? sigma2Ma : sigma2Res;

    const nParams = this.p + this.q + 1;
    const s2Safe = Math.max(this.sigma2, 1e-10);
    this.aic = N * Math.log(s2Safe) + 2.0 * nParams;
    this.bic = N * Math.log(s2Safe) + nParams * Math.log(N);
    return this;
  }

  resumenCoeficientes() {
    const partes = [];
    this.phi.forEach((v, i) => partes.push(`φ${i + 1}=${v.toFixed(4)}`));
    this.theta.forEach((v, j) => partes.push(`θ${j + 1}=${v.toFixed(4)}`));
    return partes.length ? partes.join(", ") : "-";
  }

  pronosticar(pasos = 5) {
    const z = this.datos.map((v) => v - this.mu);
    const N = z.length;
    const epsHist = new Array(N).fill(0);

    for (let t = this.p; t < N; t++) {
      let arP = 0;
      for (let i = 0; i < this.p; i++) arP += this.phi[i] * z[t - 1 - i];
      let maP = 0;
      for (let j = 0; j < Math.min(this.q, t); j++) maP += this.theta[j] * epsHist[t - 1 - j];
      epsHist[t] = z[t] - arP + maP;
    }
    const epsExt = [...epsHist];

    const psi = new Array(pasos).fill(0);
    psi[0] = 1.0;
    for (let j = 1; j < pasos; j++) {
      let arPsi = 0;
      for (let i = 0; i < Math.min(j, this.p); i++) arPsi += this.phi[i] * psi[j - 1 - i];
      const maPsi = this.q >= j ? -this.theta[j - 1] : 0.0;
      psi[j] = arPsi + maPsi;
    }

    const preds = [];
    for (let h = 1; h <= pasos; h++) {
      let arVal = 0;
      for (let i = 0; i < this.p; i++) arVal += this.phi[i] * z[z.length - 1 - i];
      let maVal = 0;
      for (let j = 0; j < this.q; j++) maVal -= this.theta[j] * epsExt[epsExt.length - 1 - j];
      const zNext = arVal + maVal;
      preds.push(this.mu + zNext);
      z.push(zNext);
      epsExt.push(0.0);
    }

    const icInf = [];
    const icSup = [];
    for (let h = 1; h <= pasos; h++) {
      let sumPsi2 = 0;
      for (let j = 0; j < h; j++) sumPsi2 += psi[j] * psi[j];
      const seH = Math.sqrt(Math.max(this.sigma2 * sumPsi2, 1e-10));
      icInf.push(preds[h - 1] - Z_CRIT_95 * seH);
      icSup.push(preds[h - 1] + Z_CRIT_95 * seH);
    }
    return [preds, icInf, icSup];
  }
}

/* PRNG reproducible Mulberry32 + Box-Muller con pi = 3.14 */
function createRng(seed) {
  let a = (seed >>> 0) || 42;
  return function nextUniform() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function generadorBoxMullerJS(cantidad, rng) {
  const nPares = Math.ceil(cantidad / 2);
  const out = [];
  for (let i = 0; i < nPares; i++) {
    const a1 = Math.max(1e-10, rng());
    const a2 = rng();
    const radio = Math.pow(Math.log(1.0 / a1), 0.5);
    const angulo = 2.0 * PI_APROX * a2;
    out.push(radio * Math.cos(angulo));
    out.push(radio * Math.sin(angulo));
  }
  return out.slice(0, cantidad);
}

function obtenerResumenEstadisticoJS(d) {
  const n = d.length;
  const m = mean(d);
  const sIns = n > 1 ? std(d, 1) : 0.0;
  const vIns = n > 1 ? variance(d, 1) : 0.0;
  const sSes = std(d, 0);
  const vSes = variance(d, 0);
  const [exc, cu] = calcularCurtosis(d);
  const g = calcularAsimetria(d);
  const cv = Math.abs(m) > 1e-12 ? sIns / m : null;

  return [
    { key: "n", label: "Muestra (n)", symbol: "n", value: n, is_int: true },
    { key: "media", label: "Media muestral", symbol: "ȳ", value: safeFloat(m) },
    { key: "mediana", label: "Mediana", symbol: "Me", value: safeFloat(median(d)) },
    { key: "std_insesgada", label: "Desv. estándar insesgada", symbol: "S", value: safeFloat(sIns) },
    { key: "var_insesgada", label: "Varianza insesgada", symbol: "S²", value: safeFloat(vIns) },
    { key: "std_sesgada", label: "Desv. estándar sesgada", symbol: "Sₛ", value: safeFloat(sSes) },
    { key: "var_sesgada", label: "Varianza sesgada", symbol: "Sₛ²", value: safeFloat(vSes) },
    { key: "cv", label: "Coeficiente de variación", symbol: "CV", value: safeFloat(cv) },
    { key: "asimetria", label: "Asimetría muestral", symbol: "g", value: safeFloat(g), target: 0.0 },
    { key: "exceso_curtosis", label: "Exceso de curtosis", symbol: "Cu − 3", value: safeFloat(exc), target: 0.0 },
    { key: "curtosis", label: "Curtosis total", symbol: "Cu", value: safeFloat(cu), target: 3.0 },
    { key: "minimo", label: "Mínimo", symbol: "Xₘᵢₙ", value: safeFloat(Math.min(...d)) },
    { key: "maximo", label: "Máximo", symbol: "Xₘₐₓ", value: safeFloat(Math.max(...d)) },
  ];
}

function rowsToCsv(headers, rows) {
  const esc = (v) => {
    if (v === null || v === undefined) return "";
    const s = String(v);
    return s.includes(",") || s.includes('"') || s.includes("\n") ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [headers.map(esc).join(","), ...rows.map((r) => r.map(esc).join(","))].join("\n") + "\n";
}

export function ejecutarAnalisisLocal(payload) {
  const preset = payload.preset || "hidrologica_18";
  let datosOrig;
  let sourceLabel;
  let timeLabels = payload.time_labels || null;

  if (Array.isArray(payload.series) && payload.series.length >= 4) {
    datosOrig = payload.series.map(Number);
    sourceLabel = payload.source_label || `Archivo cargado (${datosOrig.length} obs.)`;
  } else if (preset === "prueba_6") {
    datosOrig = [...SERIE_PRUEBA_6];
    sourceLabel = "Serie de prueba (6 observaciones)";
    timeLabels = null;
  } else {
    datosOrig = [...SERIE_HIDROLOGICA_18];
    sourceLabel = "Serie hidrológica anual (18 observaciones)";
    timeLabels = null;
  }

  const nObs = datosOrig.length;
  const tAxis = Array.isArray(timeLabels) && timeLabels.length === nObs
    ? timeLabels
    : Array.from({ length: nObs }, (_, i) => i + 1);

  let tipoNorm = String(payload.norm_type || "doble_potencia").toLowerCase();
  if (!["ninguna", "log", "box-cox", "doble_potencia"].includes(tipoNorm)) tipoNorm = "ninguna";

  const normMode = String(payload.norm_mode || "auto").toLowerCase();
  let lmbdaManual = null;
  let gammaManual = null;
  if (normMode === "manual") {
    if (["box-cox", "doble_potencia"].includes(tipoNorm) && payload.lambda_manual != null) {
      lmbdaManual = Number(payload.lambda_manual);
    }
    if (tipoNorm === "doble_potencia" && payload.gamma_manual != null) {
      gammaManual = Math.max(0.05, Math.min(5.0, Number(payload.gamma_manual)));
    }
  }

  const transf = new TransformadorJS(tipoNorm, lmbdaManual, gammaManual);
  const datosTrabajo = transf.transformar(datosOrig);

  const estOrig = obtenerResumenEstadisticoJS(datosOrig);
  const estTrabajo = obtenerResumenEstadisticoJS(datosTrabajo);

  const maxPosibleLags = Math.max(1, Math.min(15, nObs - 1));
  const maxLags = Math.max(1, Math.min(Number(payload.max_lags ?? Math.min(8, maxPosibleLags)), maxPosibleLags));

  const [acovVals, acfVals] = calcularAutocovYAutocorr(datosTrabajo, maxLags);
  const pacfVals = calcularPacfYuleWalker(acfVals, maxLags);
  const [limSup, limInf, nMenosK, raizNK1] = calcularBandasAnderson(datosTrabajo.length, acovVals.length - 1);

  const corrRows = acovVals.map((ck, k) => {
    const rk = acfVals[k];
    const pk = pacfVals[k];
    const ls = limSup[k];
    const li = limInf[k];
    return {
      k,
      c_k: safeFloat(ck),
      r_k: safeFloat(rk),
      pacf: safeFloat(pk),
      n_menos_k: nMenosK[k],
      raiz_n_k_1: safeFloat(raizNK1[k]),
      lim_sup: safeFloat(ls),
      lim_inf: safeFloat(li),
      sig_acf: k > 0 && (rk > ls || rk < li),
      sig_pacf: k > 0 && (pk > ls || pk < li),
    };
  });

  const familias = payload.families?.length ? payload.families : ["AR(p)", "MA(q)", "ARMA(p,q)"];
  const maxOrdenPosible = Math.max(1, Math.min(3, nObs - 2));
  const maxP = Math.max(1, Math.min(Number(payload.max_p ?? Math.min(3, maxOrdenPosible)), maxOrdenPosible));
  const maxQ = Math.max(1, Math.min(Number(payload.max_q ?? Math.min(3, maxOrdenPosible)), maxOrdenPosible));

  const candidatos = [];
  if (familias.includes("AR(p)")) {
    for (let p = 1; p <= maxP; p++) candidatos.push([p, 0]);
  }
  if (familias.includes("MA(q)")) {
    for (let q = 1; q <= maxQ; q++) candidatos.push([0, q]);
  }
  if (familias.includes("ARMA(p,q)")) {
    for (let p = 1; p <= maxP; p++) {
      for (let q = 1; q <= maxQ; q++) candidatos.push([p, q]);
    }
  }
  if (!candidatos.length) candidatos.push([1, 0]);

  const ajustados = candidatos.map(([p, q]) => new ModeloBoxJenkinsJS(p, q).fit(datosTrabajo));
  ajustados.sort((a, b) => (a.aic !== b.aic ? a.aic - b.aic : (a.p + a.q) - (b.p + b.q)));

  const aicMin = ajustados[0].aic;
  const mejorNombre = ajustados[0].nombre;
  const modeloActivo = ajustados.find((m) => m.nombre === payload.active_model) || ajustados[0];

  const modelosDetalle = ajustados.map((m) => ({
    nombre: m.nombre,
    familia: m.familia,
    p: m.p,
    q: m.q,
    parametros: m.p + m.q + 1,
    coeficientes_texto: m.resumenCoeficientes(),
    phi: m.phi.map(safeFloat),
    theta: m.theta.map(safeFloat),
    mu: safeFloat(m.mu),
    sigma2: safeFloat(m.sigma2),
    sigma: safeFloat(Math.sqrt(Math.max(m.sigma2, 0))),
    aic: safeFloat(m.aic),
    bic: safeFloat(m.bic),
    delta_aic: safeFloat(m.aic - aicMin),
    es_mejor: m.nombre === mejorNombre,
    historial_ma: m.historial_ma.map((it) => ({
      iter: it.iter,
      sigma_eps2: safeFloat(it.sigma_eps2),
      theta: it.theta.map(safeFloat),
    })),
  }));

  const nForecast = Math.max(1, Math.min(20, Number(payload.n_forecast ?? 5)));
  const [predT, icInfT, icSupT] = modeloActivo.pronosticar(nForecast);
  const predOrig = transf.invertir(predT);
  const icInfRaw = transf.invertir(icInfT);
  const icSupRaw = transf.invertir(icSupT);
  const icInfOrig = icInfRaw.map((v, i) => Math.min(v, icSupRaw[i]));
  const icSupOrig = icInfRaw.map((v, i) => Math.max(v, icSupRaw[i]));

  let stepT = 1;
  if (tAxis.length >= 2 && tAxis.every((v) => Number.isInteger(v))) {
    stepT = Math.max(1, tAxis[tAxis.length - 1] - tAxis[tAxis.length - 2]);
  }
  const lastT = Number.isInteger(tAxis[tAxis.length - 1]) ? tAxis[tAxis.length - 1] : nObs;
  const forecastRows = Array.from({ length: nForecast }, (_, i) => ({
    paso: i + 1,
    t: lastT + stepT * (i + 1),
    pronostico: safeFloat(predOrig[i]),
    ic_inf: safeFloat(icInfOrig[i]),
    ic_sup: safeFloat(icSupOrig[i]),
  }));

  const nSinteticas = Math.max(1, Math.min(15, Number(payload.n_sinteticas ?? 4)));
  const simSeed = Number(payload.sim_seed ?? 42);
  const rng = createRng(simSeed);
  const burnIn = 50;
  const totalSim = datosTrabajo.length + burnIn;
  const sigmaB = Math.sqrt(Math.max(modeloActivo.sigma2, 1e-10));
  const simSeries = [];

  for (let s = 0; s < nSinteticas; s++) {
    const wBm = generadorBoxMullerJS(totalSim, rng);
    const epsSim = wBm.map((w) => sigmaB * w);
    const zSim = new Array(totalSim).fill(0);
    const inicioSim = Math.max(modeloActivo.p, modeloActivo.q, 1);
    for (let t = inicioSim; t < totalSim; t++) {
      let arVal = 0;
      for (let i = 0; i < modeloActivo.p; i++) arVal += modeloActivo.phi[i] * zSim[t - 1 - i];
      let maVal = 0;
      for (let j = 0; j < modeloActivo.q; j++) maVal += modeloActivo.theta[j] * epsSim[t - 1 - j];
      zSim[t] = arVal + epsSim[t] - maVal;
    }
    const yFinal = transf.invertir(zSim.slice(burnIn).map((z) => modeloActivo.mu + z));
    simSeries.push(yFinal.map(safeFloat));
  }

  const csvExports = {
    "estadisticos.csv": rowsToCsv(
      ["Estadistico", "Original", "Transformada"],
      estOrig.map((it, idx) => [it.label, it.value, estTrabajo[idx].value])
    ),
    "autocorrelacion.csv": rowsToCsv(
      ["k", "C_k", "R_k", "PACF (phi_kk)", "N - k", "sqrt(N - k - 1)", "L+ (95%)", "L- (95%)"],
      corrRows.map((r) => [r.k, r.c_k, r.r_k, r.pacf, r.n_menos_k, r.raiz_n_k_1, r.lim_sup, r.lim_inf])
    ),
    "modelos_evaluados.csv": rowsToCsv(
      ["Modelo", "Familia", "p", "q", "Parámetros", "Coeficientes", "Varianza residual (σ²_ε)", "AIC", "BIC"],
      modelosDetalle.map((m) => [m.nombre, m.familia, m.p, m.q, m.parametros, m.coeficientes_texto, m.sigma2, m.aic, m.bic])
    ),
    "pronostico.csv": rowsToCsv(
      ["Paso", "Tiempo", "Pronostico", "IC_Inferior_95%", "IC_Superior_95%"],
      forecastRows.map((r) => [r.paso, r.t, r.pronostico, r.ic_inf, r.ic_sup])
    ),
    "series_sinteticas.csv": rowsToCsv(
      Array.from({ length: nSinteticas }, (_, i) => `Sintetica_${i + 1}`),
      Array.from({ length: nObs }, (_, tIdx) => simSeries.map((tr) => tr[tIdx]))
    ),
  };

  return {
    meta: {
      source_label: sourceLabel,
      n: nObs,
      pi_aprox: PI_APROX,
      norm_type: tipoNorm,
      norm_mode: normMode,
      max_orden_posible: maxOrdenPosible,
      max_posible_lags: maxPosibleLags,
      mejor_modelo: mejorNombre,
      modelo_activo: modeloActivo.nombre,
    },
    series: {
      t: tAxis,
      original: datosOrig.map(safeFloat),
      transformada: datosTrabajo.map(safeFloat),
    },
    stats: {
      original: estOrig,
      transformada: estTrabajo,
    },
    normalization: {
      params: Object.fromEntries(Object.entries(transf.params).map(([k, v]) => [k, safeFloat(v)])),
      columns: transf.columns,
      rows: transf.rows,
    },
    correlogram: corrRows,
    models: modelosDetalle,
    forecast: {
      model_name: modeloActivo.nombre,
      rows: forecastRows,
    },
    simulation: {
      model_name: modeloActivo.nombre,
      seed: simSeed,
      trajectories: simSeries,
    },
    csv: csvExports,
  };
}

export async function parsearArchivoLocal(filename, arrayBuffer) {
  const lower = filename.toLowerCase();
  let rowsMatrix = [];

  if (lower.endsWith(".xlsx") || lower.endsWith(".xls")) {
    const XLSX = await import("https://cdn.jsdelivr.net/npm/xlsx@0.18.5/+esm");
    const wb = XLSX.read(arrayBuffer, { type: "array" });
    const sheet = wb.Sheets[wb.SheetNames[0]];
    rowsMatrix = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: "" });
  } else {
    let text;
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(arrayBuffer);
    } catch {
      text = new TextDecoder("iso-8859-1").decode(arrayBuffer);
    }
    const cleanLines = text
      .split(/\r?\n/)
      .map((l) => {
        let s = l.trim();
        if (s.startsWith('"') && s.endsWith('"')) s = s.slice(1, -1).trim();
        return s;
      })
      .filter(Boolean);

    let sep = ",";
    if (cleanLines[0]?.includes(";")) sep = ";";
    else if (!cleanLines[0]?.includes(",") && /\s+/.test(cleanLines[0] || "")) sep = /\s+/;
    rowsMatrix = cleanLines.map((line) => line.split(sep).map((c) => c.trim()));
  }

  if (rowsMatrix.length < 4) {
    throw new Error("El archivo debe contener al menos 4 observaciones.");
  }

  const firstRow = rowsMatrix[0];
  const firstIsNumeric = firstRow.every((cell) => cell !== "" && !Number.isNaN(Number(String(cell).replace(",", "."))));
  const headers = firstIsNumeric
    ? firstRow.map((_, i) => (firstRow.length === 1 ? "Serie" : `Col_${i + 1}`))
    : firstRow.map((h, i) => String(h || `Col_${i + 1}`));
  const dataRows = firstIsNumeric ? rowsMatrix : rowsMatrix.slice(1);

  const columns = {};
  headers.forEach((h, cIdx) => {
    const nums = dataRows
      .map((r) => Number(String(r[cIdx] ?? "").replace(",", ".")))
      .filter((v) => Number.isFinite(v));
    if (nums.length >= 4) columns[h] = nums;
  });

  const colNames = Object.keys(columns);
  if (!colNames.length) {
    throw new Error("No se encontraron columnas numéricas válidas.");
  }

  let colTiempo = null;
  let defaultCol = colNames[0];
  if (colNames.length > 1) {
    colTiempo = colNames.find((c) => /año|ano|year|tiempo|fecha|^t$/i.test(c)) || null;
    const prefer = colNames.find((c) => /vol|val|caudal|serie|gasto|precip/i.test(c));
    if (prefer) defaultCol = prefer;
    else {
      const nonYear = colNames.filter((c) => !/año|ano|year/i.test(c));
      defaultCol = nonYear[nonYear.length - 1] || colNames[colNames.length - 1];
    }
  }

  let timeLabels = null;
  if (colTiempo && colTiempo !== defaultCol && columns[colTiempo]?.length === columns[defaultCol]?.length) {
    timeLabels = columns[colTiempo].map((v) => (Number.isInteger(v) ? v : Number(v)));
  }

  return {
    filename,
    columns,
    default_column: defaultCol,
    time_labels: timeLabels,
  };
}
