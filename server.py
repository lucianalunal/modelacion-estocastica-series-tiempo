"""
Servidor web ligero para la interfaz interactiva de Modelación Estocástica (Box-Jenkins).

Conecta directamente con las rutinas numéricas de `main.py` sin requerir frameworks
externos adicionales (usa `http.server` de la biblioteca estándar + `numpy`/`pandas`/`scipy`).

Uso:
    .\\.venv\\Scripts\\python.exe server.py
    (Abre http://127.0.0.1:8505 en el navegador)
"""

from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import sys
import traceback
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd

from main import (
    PI_APROX,
    ModeloBoxJenkins,
    Transformador,
    calcular_asimetria,
    calcular_autocovarianza_y_autocorrelacion,
    calcular_bandas_anderson,
    calcular_curtosis,
    calcular_pacf_yule_walker,
    generador_box_muller,
)

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

SERIE_HIDROLOGICA_18 = [
    2304.3, 3388.5, 3244.0, 3291.4, 2385.4, 4415.9,
    3234.8, 3748.6, 4027.1, 2454.4, 2536.1, 2698.1,
    3348.6, 3070.1, 2875.8, 3623.6, 3909.1, 2768.5,
]
SERIE_PRUEBA_6 = [18.0, 23.0, 14.0, 30.0, 25.0, 16.0]


def _safe_float(v):
    if v is None:
        return None
    f = float(v)
    if np.isnan(f) or np.isinf(f):
        return None
    return f


def obtener_resumen_estadistico(d: np.ndarray) -> list[dict]:
    d = np.asarray(d, dtype=float)
    n = int(len(d))
    m = float(np.mean(d))
    s_insesgada = float(np.std(d, ddof=1)) if n > 1 else 0.0
    var_insesgada = float(np.var(d, ddof=1)) if n > 1 else 0.0
    s_sesgada = float(np.std(d, ddof=0))
    var_sesgada = float(np.var(d, ddof=0))
    exceso_curt, curtosis_cu = calcular_curtosis(d)
    asimetria_g = calcular_asimetria(d)
    cv = (s_insesgada / m) if abs(m) > 1e-12 else None

    return [
        {"key": "n", "label": "Muestra (n)", "symbol": "n", "value": n, "is_int": True},
        {"key": "media", "label": "Media muestral", "symbol": "ȳ", "value": _safe_float(m)},
        {"key": "mediana", "label": "Mediana", "symbol": "Me", "value": _safe_float(np.median(d))},
        {"key": "std_insesgada", "label": "Desv. estándar insesgada", "symbol": "S", "value": _safe_float(s_insesgada)},
        {"key": "var_insesgada", "label": "Varianza insesgada", "symbol": "S²", "value": _safe_float(var_insesgada)},
        {"key": "std_sesgada", "label": "Desv. estándar sesgada", "symbol": "Sₛ", "value": _safe_float(s_sesgada)},
        {"key": "var_sesgada", "label": "Varianza sesgada", "symbol": "Sₛ²", "value": _safe_float(var_sesgada)},
        {"key": "cv", "label": "Coeficiente de variación", "symbol": "CV", "value": _safe_float(cv)},
        {"key": "asimetria", "label": "Asimetría muestral", "symbol": "g", "value": _safe_float(asimetria_g), "target": 0.0},
        {"key": "exceso_curtosis", "label": "Exceso de curtosis", "symbol": "Cu − 3", "value": _safe_float(exceso_curt), "target": 0.0},
        {"key": "curtosis", "label": "Curtosis total", "symbol": "Cu", "value": _safe_float(curtosis_cu), "target": 3.0},
        {"key": "minimo", "label": "Mínimo", "symbol": "Xₘᵢₙ", "value": _safe_float(np.min(d))},
        {"key": "maximo", "label": "Máximo", "symbol": "Xₘₐₓ", "value": _safe_float(np.max(d))},
    ]


def parsear_archivo_subido(nombre_archivo: str, raw_bytes: bytes) -> dict:
    nombre_lower = nombre_archivo.lower()
    if nombre_lower.endswith((".xlsx", ".xls")):
        df_in = pd.read_excel(io.BytesIO(raw_bytes))
    else:
        try:
            texto = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = raw_bytes.decode("latin-1")

        lineas_limpias = []
        for lin in texto.splitlines():
            lin = lin.strip()
            if lin.startswith('"') and lin.endswith('"'):
                lin = lin[1:-1].strip()
            if lin:
                lineas_limpias.append(lin)
        texto_csv = "\n".join(lineas_limpias)

        df_in = None
        for sep in [",", ";", r"\s+"]:
            try:
                df_temp = pd.read_csv(io.StringIO(texto_csv), sep=sep)
                cols_ok = [
                    c for c in df_temp.columns
                    if pd.to_numeric(df_temp[c], errors="coerce").notnull().sum() >= 2
                ]
                if cols_ok:
                    df_in = df_temp
                    break
            except Exception:
                continue

        if df_in is None:
            # Soportar una sola columna de números sin encabezado
            df_in = pd.read_csv(io.StringIO(texto_csv), header=None, names=["Serie"])

    # Si el encabezado mismo parece ser un número (archivo sin cabecera), recargar con header=None
    if len(df_in.columns) == 1:
        col0 = str(df_in.columns[0]).strip().replace(",", ".")
        try:
            val_header = float(col0)
            vals_rest = pd.to_numeric(df_in.iloc[:, 0].astype(str).str.replace(",", "."), errors="coerce").dropna().tolist()
            df_in = pd.DataFrame({"Serie": [val_header] + vals_rest})
        except ValueError:
            pass

    for col in df_in.columns:
        try:
            df_in[col] = pd.to_numeric(df_in[col])
        except Exception:
            pass

    cols_num = df_in.select_dtypes(include=[np.number]).columns.tolist()
    if not cols_num:
        for col in df_in.columns:
            conv = pd.to_numeric(df_in[col].astype(str).str.replace(",", "."), errors="coerce")
            if conv.notnull().sum() > max(1, len(df_in) // 2):
                df_in[col] = conv
        cols_num = df_in.select_dtypes(include=[np.number]).columns.tolist()

    if not cols_num:
        raise ValueError("No se encontraron columnas numéricas válidas en el archivo.")

    idx_defecto = 0
    col_tiempo = None
    if len(cols_num) > 1:
        nombres_baja = [str(c).lower() for c in cols_num]
        for i, n in enumerate(nombres_baja):
            if any(k in n for k in ["año", "ano", "year", "tiempo", "fecha", "t"]):
                col_tiempo = str(cols_num[i])
                break
        candidatos = [
            i for i, n in enumerate(nombres_baja)
            if any(k in n for k in ["vol", "val", "caudal", "serie", "gasto", "precip"])
        ]
        if candidatos:
            idx_defecto = candidatos[0]
        else:
            no_anios = [
                i for i, c in enumerate(cols_num)
                if not any(k in str(c).lower() for k in ["año", "ano", "year"])
            ]
            idx_defecto = no_anios[-1] if no_anios else (len(cols_num) - 1)

    columnas_dict = {}
    for c in cols_num:
        vals = df_in[c].dropna().astype(float).tolist()
        if len(vals) >= 4:
            columnas_dict[str(c)] = [_safe_float(v) for v in vals]

    if not columnas_dict:
        raise ValueError("La serie debe contener al menos 4 observaciones numéricas.")

    default_col = str(cols_num[idx_defecto])
    if default_col not in columnas_dict:
        default_col = next(iter(columnas_dict.keys()))

    time_labels = None
    if col_tiempo and col_tiempo != default_col and col_tiempo in df_in.columns:
        sub = df_in[[col_tiempo, default_col]].dropna()
        if len(sub) == len(columnas_dict[default_col]):
            raw_t = sub[col_tiempo].tolist()
            time_labels = [int(v) if float(v).is_integer() else v for v in raw_t]

    return {
        "filename": nombre_archivo,
        "columns": columnas_dict,
        "default_column": default_col,
        "time_labels": time_labels,
    }


def ejecutar_analisis(payload: dict) -> dict:
    preset = payload.get("preset", "hidrologica_18")
    custom_series = payload.get("series")
    time_labels = payload.get("time_labels")

    if custom_series and isinstance(custom_series, list) and len(custom_series) >= 4:
        datos_orig = np.array([float(x) for x in custom_series], dtype=float)
        source_label = payload.get("source_label") or f"Archivo cargado ({len(datos_orig)} obs.)"
    elif preset == "prueba_6":
        datos_orig = np.array(SERIE_PRUEBA_6, dtype=float)
        source_label = "Serie de prueba (6 observaciones)"
        time_labels = None
    else:
        datos_orig = np.array(SERIE_HIDROLOGICA_18, dtype=float)
        source_label = "Serie hidrológica anual (18 observaciones)"
        time_labels = None

    n_obs = len(datos_orig)
    if not time_labels or len(time_labels) != n_obs:
        t_axis = list(range(1, n_obs + 1))
    else:
        t_axis = time_labels

    tipo_norm = str(payload.get("norm_type", "doble_potencia")).lower()
    if tipo_norm not in ("ninguna", "log", "box-cox", "doble_potencia"):
        tipo_norm = "ninguna"

    norm_mode = str(payload.get("norm_mode", "auto")).lower()
    lmbda_manual = None
    gamma_manual = None
    if norm_mode == "manual":
        if tipo_norm in ("box-cox", "doble_potencia") and payload.get("lambda_manual") is not None:
            lmbda_manual = float(payload["lambda_manual"])
        if tipo_norm == "doble_potencia" and payload.get("gamma_manual") is not None:
            gamma_manual = max(0.05, min(5.0, float(payload["gamma_manual"])))

    transf = Transformador(tipo=tipo_norm, lmbda_manual=lmbda_manual, gamma_manual=gamma_manual)
    datos_trabajo = transf.transformar(datos_orig)

    est_orig = obtener_resumen_estadistico(datos_orig)
    est_trabajo = obtener_resumen_estadistico(datos_trabajo)

    max_posible_lags = max(1, min(15, n_obs - 1))
    max_lags = int(payload.get("max_lags", min(8, max_posible_lags)))
    max_lags = max(1, min(max_lags, max_posible_lags))

    acov_vals, acf_vals = calcular_autocovarianza_y_autocorrelacion(datos_trabajo, max_lags=max_lags)
    pacf_vals = calcular_pacf_yule_walker(acf_vals, max_lags=max_lags)
    lags = np.arange(len(acov_vals))
    lim_sup_anderson, lim_inf_anderson, n_menos_k, raiz_n_k_1 = calcular_bandas_anderson(
        len(datos_trabajo), max_lags=len(lags) - 1
    )

    df_corr = pd.DataFrame({
        "k": lags,
        "C_k": acov_vals,
        "R_k": acf_vals,
        "PACF (phi_kk)": pacf_vals,
        "N - k": n_menos_k,
        "sqrt(N - k - 1)": raiz_n_k_1,
        "L+ (95%)": lim_sup_anderson,
        "L- (95%)": lim_inf_anderson,
    })

    corr_rows = []
    for i in range(len(lags)):
        rk = float(acf_vals[i])
        pk = float(pacf_vals[i])
        ls = float(lim_sup_anderson[i])
        li = float(lim_inf_anderson[i])
        corr_rows.append({
            "k": int(lags[i]),
            "c_k": _safe_float(acov_vals[i]),
            "r_k": _safe_float(rk),
            "pacf": _safe_float(pk),
            "n_menos_k": int(n_menos_k[i]),
            "raiz_n_k_1": _safe_float(raiz_n_k_1[i]),
            "lim_sup": _safe_float(ls),
            "lim_inf": _safe_float(li),
            "sig_acf": bool(i > 0 and (rk > ls or rk < li)),
            "sig_pacf": bool(i > 0 and (pk > ls or pk < li)),
        })

    familias = payload.get("families") or ["AR(p)", "MA(q)", "ARMA(p,q)"]
    if not familias:
        familias = ["AR(p)"]

    max_orden_posible = max(1, min(3, n_obs - 2))
    max_p = max(1, min(int(payload.get("max_p", min(3, max_orden_posible))), max_orden_posible))
    max_q = max(1, min(int(payload.get("max_q", min(3, max_orden_posible))), max_orden_posible))

    candidatos_orden = []
    if "AR(p)" in familias:
        for p in range(1, max_p + 1):
            candidatos_orden.append((p, 0))
    if "MA(q)" in familias:
        for q in range(1, max_q + 1):
            candidatos_orden.append((0, q))
    if "ARMA(p,q)" in familias:
        for p in range(1, max_p + 1):
            for q in range(1, max_q + 1):
                candidatos_orden.append((p, q))

    if not candidatos_orden:
        candidatos_orden = [(1, 0)]

    modelos_raw = []
    modelos_ajustados = {}
    for p, q in candidatos_orden:
        mod = ModeloBoxJenkins(p=p, q=q).fit(datos_trabajo)
        nom = mod.nombre
        modelos_raw.append({
            "Modelo": nom,
            "Familia": mod.familia,
            "p": p,
            "q": q,
            "Parámetros": p + q + 1,
            "Coeficientes": mod.resumen_coeficientes(),
            "Varianza residual (σ²_ε)": mod.sigma2,
            "AIC": mod.aic,
            "BIC": mod.bic,
        })
        modelos_ajustados[nom] = mod

    df_modelos = pd.DataFrame(modelos_raw).sort_values(["AIC", "Parámetros"]).reset_index(drop=True)
    aic_min = float(df_modelos.iloc[0]["AIC"])
    mejor_nombre = str(df_modelos.iloc[0]["Modelo"])

    modelo_activo_nombre = payload.get("active_model")
    if not modelo_activo_nombre or modelo_activo_nombre not in modelos_ajustados:
        modelo_activo_nombre = mejor_nombre
    modelo_activo = modelos_ajustados[modelo_activo_nombre]

    modelos_detalle = []
    for _, row in df_modelos.iterrows():
        nom = str(row["Modelo"])
        m_obj = modelos_ajustados[nom]
        it_list = []
        for h_it in m_obj.historial_ma:
            it_list.append({
                "iter": int(h_it["iter"]),
                "sigma_eps2": _safe_float(h_it["sigma_eps2"]),
                "theta": [_safe_float(th) for th in h_it["theta"]],
            })
        modelos_detalle.append({
            "nombre": nom,
            "familia": str(row["Familia"]),
            "p": int(row["p"]),
            "q": int(row["q"]),
            "parametros": int(row["Parámetros"]),
            "coeficientes_texto": str(row["Coeficientes"]),
            "phi": [_safe_float(v) for v in m_obj.phi],
            "theta": [_safe_float(v) for v in m_obj.theta],
            "mu": _safe_float(m_obj.mu),
            "sigma2": _safe_float(m_obj.sigma2),
            "sigma": _safe_float(np.sqrt(max(m_obj.sigma2, 0.0))),
            "aic": _safe_float(m_obj.aic),
            "bic": _safe_float(m_obj.bic),
            "delta_aic": _safe_float(float(m_obj.aic) - aic_min),
            "es_mejor": bool(nom == mejor_nombre),
            "historial_ma": it_list,
        })

    n_forecast = max(1, min(20, int(payload.get("n_forecast", 5))))
    pred_t, ic_inf_t, ic_sup_t = modelo_activo.pronosticar(pasos=n_forecast, alpha=0.05)
    pred_orig = transf.invertir(pred_t)
    ic_inf_raw = transf.invertir(ic_inf_t)
    ic_sup_raw = transf.invertir(ic_sup_t)
    ic_inf_orig = np.minimum(ic_inf_raw, ic_sup_raw)
    ic_sup_orig = np.maximum(ic_inf_raw, ic_sup_raw)

    # Eje temporal futuro continuo
    if len(t_axis) >= 2 and all(isinstance(v, (int, np.integer)) for v in t_axis):
        step_t = int(t_axis[-1]) - int(t_axis[-2])
        if step_t <= 0:
            step_t = 1
        t_future = [int(t_axis[-1]) + step_t * h for h in range(1, n_forecast + 1)]
    else:
        t_future = [len(datos_orig) + h for h in range(1, n_forecast + 1)]

    df_pronostico = pd.DataFrame({
        "Paso": np.arange(1, n_forecast + 1),
        "Tiempo": t_future,
        "Pronostico": pred_orig,
        "IC_Inferior_95%": ic_inf_orig,
        "IC_Superior_95%": ic_sup_orig,
    })

    forecast_rows = []
    for idx in range(n_forecast):
        forecast_rows.append({
            "paso": idx + 1,
            "t": t_future[idx],
            "pronostico": _safe_float(pred_orig[idx]),
            "ic_inf": _safe_float(ic_inf_orig[idx]),
            "ic_sup": _safe_float(ic_sup_orig[idx]),
        })

    # Simulación Box-Muller con semilla reproducible opcional
    n_sinteticas = max(1, min(15, int(payload.get("n_sinteticas", 4))))
    sim_seed = int(payload.get("sim_seed", 42))
    rng_state = np.random.get_state()
    try:
        np.random.seed(sim_seed % (2**31 - 1))
        longitud_sim = len(datos_trabajo)
        sim_series = []
        p_len = modelo_activo.p
        q_len = modelo_activo.q
        phi_b = modelo_activo.phi
        theta_b = modelo_activo.theta
        mu_b = modelo_activo.mu
        sigma_b = np.sqrt(max(modelo_activo.sigma2, 1e-10))
        burn_in = 50

        for _ in range(n_sinteticas):
            w_bm = generador_box_muller(longitud_sim + burn_in, usar_pi_aprox=True)
            eps_sim = sigma_b * w_bm
            z_sim = np.zeros(longitud_sim + burn_in)
            inicio_sim = max(p_len, q_len, 1)
            for t in range(inicio_sim, longitud_sim + burn_in):
                ar_val = sum(phi_b[i] * z_sim[t - 1 - i] for i in range(p_len)) if p_len > 0 else 0.0
                ma_val = sum(theta_b[j] * eps_sim[t - 1 - j] for j in range(q_len)) if q_len > 0 else 0.0
                z_sim[t] = ar_val + eps_sim[t] - ma_val
            y_final = transf.invertir(mu_b + z_sim[burn_in:])
            sim_series.append([_safe_float(v) for v in y_final])
    finally:
        np.random.set_state(rng_state)

    df_sinteticas = pd.DataFrame(
        np.array(sim_series, dtype=float).T,
        columns=[f"Sintetica_{i+1}" for i in range(n_sinteticas)],
    )

    # Tabla paso a paso de normalización
    pasos_cols = []
    pasos_rows = []
    if transf.tabla_pasos is not None:
        pasos_cols = ["i"] + list(transf.tabla_pasos.columns)
        for idx_r, r_vals in transf.tabla_pasos.iterrows():
            fila_dict = {"i": int(idx_r) + 1}
            for cname in transf.tabla_pasos.columns:
                val = r_vals[cname]
                if cname == "Signo":
                    fila_dict[cname] = int(val)
                else:
                    fila_dict[cname] = _safe_float(val)
            pasos_rows.append(fila_dict)

    # Exportaciones CSV listas para descarga inmediata
    df_est_csv = pd.DataFrame([
        {"Estadistico": item["label"], "Original": item["value"], "Transformada": est_trabajo[idx]["value"]}
        for idx, item in enumerate(est_orig)
    ])

    csv_exports = {
        "estadisticos.csv": df_est_csv.to_csv(index=False),
        "autocorrelacion.csv": df_corr.to_csv(index=False),
        "modelos_evaluados.csv": df_modelos.to_csv(index=False),
        "pronostico.csv": df_pronostico.to_csv(index=False),
        "series_sinteticas.csv": df_sinteticas.to_csv(index=False),
    }

    return {
        "meta": {
            "source_label": source_label,
            "n": n_obs,
            "pi_aprox": PI_APROX,
            "norm_type": tipo_norm,
            "norm_mode": norm_mode,
            "max_orden_posible": max_orden_posible,
            "max_posible_lags": max_posible_lags,
            "mejor_modelo": mejor_nombre,
            "modelo_activo": modelo_activo_nombre,
        },
        "series": {
            "t": t_axis,
            "original": [_safe_float(x) for x in datos_orig],
            "transformada": [_safe_float(x) for x in datos_trabajo],
        },
        "stats": {
            "original": est_orig,
            "transformada": est_trabajo,
        },
        "normalization": {
            "params": {k: _safe_float(v) for k, v in transf.params.items()},
            "columns": pasos_cols,
            "rows": pasos_rows,
        },
        "correlogram": corr_rows,
        "models": modelos_detalle,
        "forecast": {
            "model_name": modelo_activo_nombre,
            "rows": forecast_rows,
        },
        "simulation": {
            "model_name": modelo_activo_nombre,
            "seed": sim_seed,
            "trajectories": sim_series,
        },
        "csv": csv_exports,
    }


class BoxJenkinsRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stdout.write(f"[server] {self.address_string()} - {fmt % args}\n")

    def _send_json(self, status: int, data: dict):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        req_path = parsed.path
        if req_path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if req_path == "/":
            req_path = "/index.html"

        target = (WEB_DIR / req_path.lstrip("/")).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Recurso no encontrado")
            return

        ctype, _ = mimetypes.guess_type(str(target))
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith(("text/", "application/javascript", "application/json", "image/svg")):
            ctype = f"{ctype}; charset=utf-8"

        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body_bytes = self.rfile.read(length) if length > 0 else b"{}"

        try:
            payload = json.loads(body_bytes.decode("utf-8"))
        except Exception:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON inválido en la solicitud."})
            return

        try:
            if parsed.path == "/api/analyze":
                result = ejecutar_analisis(payload)
                self._send_json(HTTPStatus.OK, result)
            elif parsed.path == "/api/parse-file":
                filename = str(payload.get("filename", "datos.csv"))
                b64 = payload.get("content_base64", "")
                raw_bytes = base64.b64decode(b64)
                parsed_info = parsear_archivo_subido(filename, raw_bytes)
                self._send_json(HTTPStatus.OK, parsed_info)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta de API desconocida."})
        except Exception as exc:
            traceback.print_exc()
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def main():
    port = int(os.environ.get("PORT", "8505"))
    host = os.environ.get("HOST", "127.0.0.1")
    open_browser = os.environ.get("NO_BROWSER", "0") != "1"

    server = ThreadingHTTPServer((host, port), BoxJenkinsRequestHandler)
    url = f"http://{host}:{port}"
    print(f"Laboratorio Box-Jenkins activo en {url}")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
