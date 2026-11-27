"""
Interfaz web interactiva con Streamlit para análisis, modelación y simulación
estocástica de series de tiempo bajo la metodología Box-Jenkins.

Reutiliza las funciones numéricas definidas en main.py para ejecutar:
  - Carga de series desde .csv, .txt o .xlsx y cálculo de estadísticos.
  - Normalización (logarítmica, Box-Cox y doble potencia TSPT) y desnormalización.
  - Correlogramas ACF y PACF con bandas de significancia de Anderson al 95%.
  - Calibración y comparación de modelos AR(p), MA(q) y ARMA(p, q) por AIC y BIC.
  - Pronóstico a h pasos con bandas de confianza y simulación por Box-Muller.
  - Descarga directa de cada tabla en formato CSV.
"""

import io
import warnings
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from main import (
    PI_APROX,
    Transformador,
    calcular_asimetria,
    calcular_curtosis,
    calcular_autocovarianza_y_autocorrelacion,
    calcular_pacf_yule_walker,
    calcular_bandas_anderson,
    ModeloBoxJenkins,
    generador_box_muller,
)

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="Modelación Estocástica de Series de Tiempo",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilos de la interfaz
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, .stApp {
            font-family: Inter, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background-color: #FFFFFF;
            color: #0F172A;
        }
        .block-container {
            padding-top: 2.2rem;
            padding-bottom: 4rem;
            max-width: 1320px;
        }
        #MainMenu, footer, [data-testid="stDecoration"], [data-testid="stToolbar"] {
            visibility: hidden;
        }
        [data-testid="stHeader"] { background: transparent; }

        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"] {
            display: flex !important;
            visibility: visible !important;
            color: #2563EB !important;
            background-color: #F8FAFC !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            padding: 4px !important;
            margin: 8px !important;
        }
        .stApp a { color: #2563EB; }

        h2 {
            font-size: 1.22rem; font-weight: 600;
            letter-spacing: -0.01em; color: #0F172A;
            margin-top: 0.2rem;
        }
        h3 {
            font-size: 1.0rem; font-weight: 600;
            color: #0F172A;
        }

        .separador { height: 1px; background-color: #E2E8F0; margin: 1.7rem 0 1.2rem 0; }
        .espacio { height: 1.1rem; }

        .hero-kicker {
            font-size: 0.72rem; font-weight: 700;
            letter-spacing: 0.16em; text-transform: uppercase;
            color: #2563EB; margin-bottom: 0.45rem;
        }
        .hero-titulo {
            font-size: 2.05rem; font-weight: 700;
            letter-spacing: -0.03em; line-height: 1.12;
            color: #0F172A; margin: 0 0 0.55rem 0;
        }
        .hero-sub {
            font-size: 0.95rem; line-height: 1.6;
            color: #64748B; margin: 0; max-width: 820px;
        }

        .chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 1.15rem 0 1.35rem 0; }
        .chip {
            display: inline-flex; align-items: center; gap: 7px;
            font-size: 0.78rem; color: #334155;
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 999px;
            padding: 4px 13px;
        }
        .chip b { color: #0F172A; font-weight: 600; }
        .chip .dot { width: 6px; height: 6px; border-radius: 50%; background-color: #2563EB; }

        [data-testid="stMetric"] {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 18px 10px 18px;
        }
        [data-testid="stMetricLabel"] p {
            font-size: 0.72rem; font-weight: 600;
            letter-spacing: 0.05em; text-transform: uppercase;
            color: #64748B;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.4rem; font-weight: 600; color: #0F172A;
        }

        [data-testid="stSidebar"] {
            background-color: #F8FAFC;
            border-right: 1px solid #E2E8F0;
        }
        [data-testid="stSidebarContent"] { padding-top: 1.35rem; }
        .sb-brand {
            font-size: 0.98rem; font-weight: 700;
            color: #0F172A; letter-spacing: -0.01em;
            margin-bottom: 0.1rem;
        }
        .sb-brand span { color: #2563EB; font-weight: 600; }
        .sb-seccion {
            font-size: 0.68rem; font-weight: 700;
            letter-spacing: 0.11em; text-transform: uppercase;
            color: #94A3B8;
            margin: 1.35rem 0 0.3rem 0;
        }
        [data-testid="stFileUploaderDropzone"] {
            background-color: #FFFFFF;
            border: 1px dashed #CBD5E1;
            border-radius: 8px;
        }
        [data-testid="stFileUploaderDropzone"]:hover { border-color: #2563EB; }

        .stTabs [role="tablist"] {
            gap: 4px;
            border-bottom: 1px solid #E2E8F0;
        }
        .stTabs [data-testid="stTab"] {
            border-radius: 8px 8px 0 0;
            padding: 8px 14px;
            background-color: transparent;
        }
        .stTabs [data-testid="stTab"] p {
            font-size: 0.88rem;
            font-weight: 500;
            color: #64748B;
            margin-bottom: 0;
            line-height: 1.2;
        }
        .stTabs [data-testid="stTab"]:hover p { color: #0F172A; }
        .stTabs [data-testid="stTab"][aria-selected="true"] p {
            color: #2563EB;
            font-weight: 600;
        }

        [data-testid="stDataFrame"] {
            border: 1px solid #E2E8F0;
            border-radius: 8px;
        }

        .banner-info {
            background-color: #EFF6FF;
            border: 1px solid #BFDBFE;
            border-left: 3px solid #2563EB;
            border-radius: 8px;
            padding: 11px 16px;
            font-size: 0.9rem;
            color: #1E3A8A;
            margin: 0.35rem 0 1rem 0;
        }
        .banner-info b { color: #1E40AF; }

        .stDownloadButton > button {
            width: 100%;
            background-color: #FFFFFF;
            color: #2563EB;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            font-weight: 500;
            font-size: 0.85rem;
            padding: 0.45rem 0.6rem;
            box-shadow: none;
        }
        .stDownloadButton > button:hover {
            background-color: #EFF6FF;
            border-color: #93C5FD;
            color: #1D4ED8;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Paleta de colores para las figuras Plotly
COLOR_SERIE = "#2563EB"
COLOR_SECUNDARIO = "#F59E0B"
COLOR_NEUTRO = "#94A3B8"
COLOR_OSCURO = "#0F172A"
COLOR_BANDA = "#E11D48"
PALETA_SIM = [
    "#94A3B8", "#60A5FA", "#FBBF24", "#34D399", "#F87171",
    "#A78BFA", "#38BDF8", "#FB923C", "#4ADE80", "#F472B6",
    "#C084FC", "#2DD4BF", "#FDE047", "#FDBA74", "#86EFAC",
]

NOMBRES_NORM = {
    "ninguna": "Ninguna (escala original)",
    "log": "Logaritmos: Y = ln(X)",
    "box-cox": "Box-Cox: Y = (X^λ - 1)/λ",
    "doble_potencia": "Doble potencia Box-Cox (TSPT): T = sgn(Y - Ȳ)·|Y - Ȳ|^γ",
}


def estilo_figura(fig, altura=380, leyenda=True, hover="unificado",
                  con_cero=False, margen_sup=None):
    """Aplica estilo uniforme de ejes, fuentes y leyenda a una figura Plotly."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, 'Segoe UI', sans-serif", size=12, color="#334155"),
        height=altura,
        margin=dict(l=10, r=16, t=margen_sup or (56 if leyenda else 30), b=10),
        showlegend=leyenda,
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor="#CBD5E1",
            font=dict(family="Inter, 'Segoe UI', sans-serif", size=12, color="#0F172A"),
        ),
    )
    if leyenda:
        fig.update_layout(legend=dict(
            orientation="h", yanchor="bottom", y=1.01, x=0,
            bgcolor="rgba(0,0,0,0)", bordercolor="rgba(0,0,0,0)",
            font=dict(size=11, color="#475569"),
        ))
    if hover == "unificado":
        fig.update_layout(hovermode="x unified")
    elif hover == "closest":
        fig.update_layout(hovermode="closest")
    fig.update_xaxes(
        showgrid=False, zeroline=False, showline=True,
        linecolor="#E2E8F0", linewidth=1,
        ticks="outside", tickwidth=1, tickcolor="#E2E8F0",
        tickfont=dict(size=11, color="#64748B"),
        title_font=dict(size=11.5, color="#475569"),
        automargin=True,
    )
    fig.update_yaxes(
        showgrid=True, gridcolor="rgba(148,163,184,0.16)", gridwidth=1,
        zeroline=con_cero, zerolinecolor="#CBD5E1", zerolinewidth=1,
        showline=False,
        ticks="outside", tickwidth=1, tickcolor="#E2E8F0",
        tickfont=dict(size=11, color="#64748B"),
        title_font=dict(size=11.5, color="#475569"),
        automargin=True,
    )
    return fig


def mostrar_figura(fig):
    """Muestra la figura Plotly ocupando el ancho disponible sin barra flotante."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


# ---------------------------------------------------------------------
# Barra lateral: entrada de datos y parámetros
# ---------------------------------------------------------------------
st.sidebar.markdown(
    '<p class="sb-brand">Series de Tiempo <span>· Box-Jenkins</span></p>',
    unsafe_allow_html=True,
)
st.sidebar.caption("Configuración de serie, transformación y orden de modelos")

serie_hidrologica_18 = [
    2304.3, 3388.5, 3244.0, 3291.4, 2385.4, 4415.9,
    3234.8, 3748.6, 4027.1, 2454.4, 2536.1, 2698.1,
    3348.6, 3070.1, 2875.8, 3623.6, 3909.1, 2768.5,
]
serie_prueba_6 = [18.0, 23.0, 14.0, 30.0, 25.0, 16.0]

st.sidebar.markdown('<p class="sb-seccion">1. Serie de entrada</p>', unsafe_allow_html=True)
archivo_cargado = st.sidebar.file_uploader(
    "Archivo de datos (.csv / .txt / .xlsx)",
    type=["csv", "txt", "xlsx", "xls"],
    help="Sube un archivo con al menos una columna numérica.",
)

if archivo_cargado is not None:
    try:
        nombre_arch = archivo_cargado.name.lower()
        if nombre_arch.endswith((".xlsx", ".xls")):
            df_in = pd.read_excel(archivo_cargado)
        else:
            raw_bytes = archivo_cargado.getvalue()
            try:
                texto = raw_bytes.decode("utf-8")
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

            # Detectar separador más probable entre coma, punto y coma o espacios
            df_in = None
            for sep in [",", ";", r"\s+"]:
                try:
                    df_temp = pd.read_csv(io.StringIO(texto_csv), sep=sep)
                    cols_num = [c for c in df_temp.columns if pd.to_numeric(df_temp[c], errors="coerce").notnull().sum() > 2]
                    if len(cols_num) > 0:
                        df_in = df_temp
                        break
                except Exception:
                    continue
            if df_in is None:
                df_in = pd.read_csv(io.StringIO(texto_csv))

        for col in df_in.columns:
            try:
                df_in[col] = pd.to_numeric(df_in[col])
            except Exception:
                pass

        cols_num = df_in.select_dtypes(include=[np.number]).columns.tolist()
        if not cols_num:
            for col in df_in.columns:
                conv = pd.to_numeric(df_in[col].astype(str).str.replace(",", "."), errors="coerce")
                if conv.notnull().sum() > len(df_in) // 2:
                    df_in[col] = conv
            cols_num = df_in.select_dtypes(include=[np.number]).columns.tolist()

        if not cols_num:
            raise ValueError("No se encontraron columnas numéricas válidas.")

        idx_defecto = 0
        if len(cols_num) > 1:
            nombres_baja = [str(c).lower() for c in cols_num]
            candidatos = [i for i, n in enumerate(nombres_baja) if any(k in n for k in ["vol", "val", "caudal", "serie"])]
            if candidatos:
                idx_defecto = candidatos[0]
            else:
                no_anios = [i for i, c in enumerate(cols_num) if not ("año" in str(c).lower() or "year" in str(c).lower())]
                idx_defecto = no_anios[-1] if no_anios else (len(cols_num) - 1)

            col_seleccionada = st.sidebar.selectbox(
                "Columna de la serie",
                options=cols_num,
                index=idx_defecto,
            )
        else:
            col_seleccionada = cols_num[0]

        datos_orig = df_in[col_seleccionada].dropna().values.astype(float)
        st.sidebar.success(f"Archivo cargado: {len(datos_orig)} datos en '{col_seleccionada}'.")
    except Exception as e:
        st.sidebar.error(f"Error al leer archivo ({e}). Se usa la serie por defecto.")
        datos_orig = np.array(serie_hidrologica_18, dtype=float)
else:
    serie_base_opc = st.sidebar.selectbox(
        "Serie predeterminada",
        options=["hidrologica_18", "prueba_6"],
        format_func=lambda x: (
            "Serie hidrológica anual (18 datos)"
            if x == "hidrologica_18"
            else "Serie de prueba (6 datos: 18, 23, 14, 30, 25, 16)"
        ),
    )
    datos_orig = np.array(
        serie_hidrologica_18 if serie_base_opc == "hidrologica_18" else serie_prueba_6,
        dtype=float,
    )

st.sidebar.markdown('<p class="sb-seccion">2. Transformación</p>', unsafe_allow_html=True)
tipo_norm = st.sidebar.selectbox(
    "Proceso de normalización",
    options=["ninguna", "log", "box-cox", "doble_potencia"],
    format_func=lambda x: NOMBRES_NORM[x],
)

lmbda_manual = None
gamma_manual = None
if tipo_norm in ("box-cox", "doble_potencia"):
    modo_params_norm = st.sidebar.radio(
        "Parámetros de transformación",
        options=["auto", "manual"],
        format_func=lambda m: "Automáticos (g ≈ 0, Cu ≈ 3)" if m == "auto" else "Manuales (ej. λ = -0.2, γ = 0.83)",
        horizontal=True,
    )
    if modo_params_norm == "manual":
        lmbda_manual = st.sidebar.number_input("Parámetro λ (Box-Cox)", value=-0.20, step=0.05, format="%.4f")
        if tipo_norm == "doble_potencia":
            gamma_manual = st.sidebar.number_input("Parámetro γ (Doble Potencia TSPT)", value=0.83, min_value=0.05, max_value=5.0, step=0.01, format="%.4f")

st.sidebar.markdown('<p class="sb-seccion">3. Calibración y simulación</p>', unsafe_allow_html=True)
familias_incluir = st.sidebar.multiselect(
    "Familias de modelos a evaluar",
    options=["AR(p)", "MA(q)", "ARMA(p,q)"],
    default=["AR(p)", "MA(q)", "ARMA(p,q)"],
    help="Selecciona las familias autorregresivas y de promedios móviles a comparar.",
)
if not familias_incluir:
    familias_incluir = ["AR(p)"]

max_orden_posible = max(1, min(3, len(datos_orig) - 2))
max_p = st.sidebar.slider("Orden máximo AR (p)", min_value=1, max_value=max_orden_posible, value=min(3, max_orden_posible))
max_q = st.sidebar.slider("Orden máximo MA (q)", min_value=1, max_value=max_orden_posible, value=min(3, max_orden_posible))

max_posible_lags = max(2, min(15, len(datos_orig) - 1))
val_lags = min(8, max_posible_lags)
max_lags = st.sidebar.slider(
    "Retrasos del correlograma (k)",
    min_value=1, max_value=max_posible_lags, value=val_lags,
)
n_forecast = st.sidebar.slider("Pasos de pronóstico (h)", min_value=1, max_value=20, value=5)
n_sinteticas = st.sidebar.slider("Muestras sintéticas (Box-Muller)", min_value=1, max_value=15, value=4)


# ---------------------------------------------------------------------
# Cálculos del flujo Box-Jenkins
# ---------------------------------------------------------------------
transf = Transformador(tipo=tipo_norm, lmbda_manual=lmbda_manual, gamma_manual=gamma_manual)
datos_trabajo = transf.transformar(datos_orig)


def obtener_resumen_estadistico(d):
    """Construye el diccionario de estadísticos descriptivos de una muestra."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    m = float(np.mean(d))
    s_insesgada = float(np.std(d, ddof=1)) if n > 1 else 0.0
    var_insesgada = float(np.var(d, ddof=1)) if n > 1 else 0.0
    s_sesgada = float(np.std(d, ddof=0))
    var_sesgada = float(np.var(d, ddof=0))
    exceso_curt, curtosis_cu = calcular_curtosis(d)
    asimetria_g = calcular_asimetria(d)

    return {
        "Muestra (n)": n,
        "Media (ȳ)": m,
        "Mediana": float(np.median(d)),
        "Desv. estándar insesgada (S)": s_insesgada,
        "Varianza insesgada (S²)": var_insesgada,
        "Exceso de curtosis (Cu - 3)": exceso_curt,
        "Curtosis (Cu)": curtosis_cu,
        "Asimetría / Sesgo (g)": asimetria_g,
        "Desv. estándar sesgada (Ss)": s_sesgada,
        "Varianza sesgada (Ss²)": var_sesgada,
        "Coef. Variación (CV)": (s_insesgada / m) if abs(m) > 1e-12 else np.nan,
        "Mínimo": float(np.min(d)),
        "Máximo": float(np.max(d)),
    }


est_orig = obtener_resumen_estadistico(datos_orig)
est_trabajo = obtener_resumen_estadistico(datos_trabajo)

# Autocovarianzas, ACF, PACF y límites de Anderson al 95%
acov_vals, acf_vals = calcular_autocovarianza_y_autocorrelacion(datos_trabajo, max_lags=max_lags)
pacf_vals = calcular_pacf_yule_walker(acf_vals, max_lags=max_lags)
lags = np.arange(len(acov_vals))
lim_sup_anderson, lim_inf_anderson, n_menos_k, raiz_n_k_1 = calcular_bandas_anderson(len(datos_trabajo), max_lags=len(lags) - 1)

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

# Calibración de modelos candidatos
candidatos_orden = []
if "AR(p)" in familias_incluir:
    for p in range(1, max_p + 1):
        candidatos_orden.append((p, 0))
if "MA(q)" in familias_incluir:
    for q in range(1, max_q + 1):
        candidatos_orden.append((0, q))
if "ARMA(p,q)" in familias_incluir:
    for p in range(1, max_p + 1):
        for q in range(1, max_q + 1):
            candidatos_orden.append((p, q))

modelos_info = []
modelos_ajustados = {}

for p, q in candidatos_orden:
    mod = ModeloBoxJenkins(p=p, q=q).fit(datos_trabajo)
    nom = mod.nombre
    modelos_info.append({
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

df_modelos = pd.DataFrame(modelos_info).sort_values(["AIC", "Parámetros"]).reset_index(drop=True)
mejor_nombre = df_modelos.iloc[0]["Modelo"]
mejor_mod = modelos_ajustados[mejor_nombre]

# Pronóstico y desnormalización a escala original
pred_t, ic_inf_t, ic_sup_t = mejor_mod.pronosticar(pasos=n_forecast, alpha=0.05)
pred_orig = transf.invertir(pred_t)
ic_inf_raw = transf.invertir(ic_inf_t)
ic_sup_raw = transf.invertir(ic_sup_t)
ic_inf_orig = np.minimum(ic_inf_raw, ic_sup_raw)
ic_sup_orig = np.maximum(ic_inf_raw, ic_sup_raw)

df_pronostico = pd.DataFrame({
    "Paso": np.arange(1, n_forecast + 1),
    "Pronostico": pred_orig,
    "IC_Inferior_95%": ic_inf_orig,
    "IC_Superior_95%": ic_sup_orig,
})

# Generación de trayectorias sintéticas con ruido Box-Muller y periodo de estabilización
longitud_sim = len(datos_trabajo)
sim_series = []
p_len = mejor_mod.p
q_len = mejor_mod.q
phi_best = mejor_mod.phi
theta_best = mejor_mod.theta
mu_best = mejor_mod.mu
sigma_best = np.sqrt(max(mejor_mod.sigma2, 1e-10))
burn_in = 50

for _ in range(n_sinteticas):
    w_boxmuller = generador_box_muller(longitud_sim + burn_in, usar_pi_aprox=True)
    eps_sim = sigma_best * w_boxmuller
    z_sim = np.zeros(longitud_sim + burn_in)
    inicio_sim = max(p_len, q_len, 1)
    for t in range(inicio_sim, longitud_sim + burn_in):
        ar_val = sum(phi_best[i] * z_sim[t - 1 - i] for i in range(p_len)) if p_len > 0 else 0.0
        ma_val = sum(theta_best[j] * eps_sim[t - 1 - j] for j in range(q_len)) if q_len > 0 else 0.0
        z_sim[t] = ar_val + eps_sim[t] - ma_val
    y_final = transf.invertir(mu_best + z_sim[burn_in:])
    sim_series.append(y_final)

df_sinteticas = pd.DataFrame(
    np.array(sim_series).T,
    columns=[f"Sintetica_{i+1}" for i in range(n_sinteticas)],
)

t_axis = list(range(1, len(datos_orig) + 1))


# ---------------------------------------------------------------------
# Encabezado y métricas resumen
# ---------------------------------------------------------------------
st.markdown(
    """
    <div>
      <p class="hero-kicker">Modelación Estocástica · Metodología Box-Jenkins</p>
      <h1 class="hero-titulo">Análisis, modelación y simulación<br>de series de tiempo</h1>
      <p class="hero-sub">Herramienta de análisis estadístico para series temporales: transformaciones Box-Cox y de doble potencia (TSPT)
      con inversión exacta a escala original, correlogramas con límites de Anderson, ajuste de modelos AR(p), MA(q) y ARMA(p, q)
      mediante criterio de Akaike (AIC), pronóstico con bandas de confianza y simulación por Box-Muller.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

aic_mejor = df_modelos.iloc[0]["AIC"]
st.markdown(
    f"""
    <div class="chips">
      <span class="chip"><span class="dot"></span>{len(datos_orig)} observaciones</span>
      <span class="chip">Normalización: <b>{NOMBRES_NORM[tipo_norm]}</b></span>
      <span class="chip">Mejor modelo: <b>{mejor_nombre}</b>&nbsp;·&nbsp;AIC {aic_mejor:,.2f}</span>
      <span class="chip">Pronóstico: <b>{n_forecast} pasos</b></span>
      <span class="chip">Simulación: <b>Box-Muller (π = {PI_APROX})</b></span>
    </div>
    """,
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Media (ȳ)", f"{est_orig['Media (ȳ)']:,.2f}")
k2.metric("Desv. estándar (S)", f"{est_orig['Desv. estándar insesgada (S)']:,.2f}")
k3.metric("Asimetría (g)", f"{est_orig['Asimetría / Sesgo (g)']:.4f}")
k4.metric("Curtosis (Cu)", f"{est_orig['Curtosis (Cu)']:.4f}")

st.markdown('<div class="separador"></div>', unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Datos y estadísticos",
    "Normalización",
    "Correlogramas",
    "Modelos AR, MA y ARMA",
    "Pronóstico",
    "Simulación y exportación",
])


# Pestaña 1: Datos y estadísticos descriptivos
with tab1:
    st.caption("Lectura de la serie de entrada y cálculo de estadísticos descriptivos en escala original")
    col_a, col_b = st.columns([1.05, 1.65], gap="large")

    with col_a:
        st.subheader("Estadísticos de la serie original")
        st.caption("Incluye momentos insesgados ($n-1$), sesgados ($n$), asimetría ($g$, ideal $=0$) y curtosis ($\\text{Cu}$, ideal $=3$).")
        df_est_show = pd.DataFrame([
            {"Estadístico": k, "Valor": f"{v:,.6f}" if isinstance(v, float) else f"{v}"}
            for k, v in est_orig.items()
        ])
        st.dataframe(df_est_show, width="stretch", hide_index=True)

    with col_b:
        st.subheader("Gráfica de la serie histórica")
        fig_hist = go.Figure()
        fig_hist.add_trace(go.Scatter(
            x=t_axis, y=datos_orig, mode="lines+markers",
            name="Serie histórica",
            line=dict(color=COLOR_SERIE, width=2),
            marker=dict(size=6, color="#FFFFFF", line=dict(color=COLOR_SERIE, width=1.8)),
            hovertemplate="t = %{x}<br>X(t) = %{y:,.2f}<extra></extra>",
        ))
        estilo_figura(fig_hist, altura=410, leyenda=False)
        fig_hist.update_xaxes(title_text="Tiempo (t)", dtick=1)
        fig_hist.update_yaxes(title_text="Magnitud X(t)")
        mostrar_figura(fig_hist)


# Pestaña 2: Normalización y desnormalización
with tab2:
    st.caption("Transformación logarítmica, Box-Cox y doble potencia (TSPT) con verificación inversa a escala original")

    st.info(
        "**Expresiones de transformación y desnormalización:**\n"
        "- **Condición de normalidad:** coeficiente de asimetría $g = 0$ y curtosis $\\text{Cu} = 3$.\n"
        "- **Box-Cox:** $Y_1 = \\frac{X^\\lambda - 1}{\\lambda}$ (para $\\lambda \\neq 0$), y serie centrada $Y_i - \\bar{Y}$.\n"
        "- **Doble potencia Box-Cox (TSPT):** $T_i = \\operatorname{sgn}(Y_i - \\bar{Y}) \\cdot |Y_i - \\bar{Y}|^\\gamma$ "
        "(si $\\text{Cu} < 3 \\Rightarrow 0 < \\gamma < 1$; si $\\text{Cu} > 3 \\Rightarrow \\gamma > 1$).\n"
        "- **Desnormalización general:** "
        "$X_i = \\left\\{ \\left[ \\left( \\frac{T_i}{|T_i|} \\cdot |T_i|^{1/\\gamma} \\right) + \\bar{y} \\right] \\lambda + 1 \\right\\}^{1/\\lambda}$."
    )

    c1, c2 = st.columns([1.05, 1.55], gap="large")

    with c1:
        st.subheader("Parámetros de la transformación")
        if transf.params:
            df_params = pd.DataFrame({
                "Parámetro": list(transf.params.keys()),
                "Valor": [f"{float(v):.6f}" for v in transf.params.values()],
            })
            st.dataframe(df_params, width="stretch", hide_index=True)
        else:
            st.caption("Sin transformación activa: la serie se modela en su escala original.")

        st.markdown('<div class="espacio"></div>', unsafe_allow_html=True)
        st.subheader("Comparativa de estadísticos")
        comp_df = pd.DataFrame({
            "Estadístico": list(est_orig.keys()),
            "Original (X)": [f"{v:,.6f}" if isinstance(v, float) else str(v) for v in est_orig.values()],
            "Normalizada": [f"{v:,.6f}" if isinstance(v, float) else str(v) for v in est_trabajo.values()],
        })
        st.dataframe(comp_df, width="stretch", hide_index=True)

    with c2:
        st.subheader("Serie original vs. serie normalizada")
        fig_norm = make_subplots(
            rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
            subplot_titles=("Muestra original (X)", f"Muestra normalizada · {NOMBRES_NORM[tipo_norm]}"),
        )
        fig_norm.add_trace(go.Scatter(
            x=t_axis, y=datos_orig, mode="lines+markers",
            line=dict(color=COLOR_SERIE, width=2),
            marker=dict(size=5, color="#FFFFFF", line=dict(color=COLOR_SERIE, width=1.5)),
            hovertemplate="t = %{x}<br>X = %{y:,.3f}<extra></extra>",
        ), row=1, col=1)
        fig_norm.add_trace(go.Scatter(
            x=t_axis, y=datos_trabajo, mode="lines+markers",
            line=dict(color=COLOR_SECUNDARIO, width=2),
            marker=dict(size=5, color="#FFFFFF", line=dict(color=COLOR_SECUNDARIO, width=1.5)),
            hovertemplate="t = %{x}<br>Transformada = %{y:,.4f}<extra></extra>",
        ), row=2, col=1)
        for an in fig_norm.layout.annotations:
            an.update(font=dict(size=12.5, color="#334155"))
        estilo_figura(fig_norm, altura=430, leyenda=False)
        fig_norm.update_xaxes(title_text="Tiempo (t)", dtick=1)
        mostrar_figura(fig_norm)

    if transf.tabla_pasos is not None:
        st.subheader("Tabla paso a paso de normalización y desnormalización")
        df_pasos_vista = transf.tabla_pasos.copy()
        df_pasos_vista.insert(0, "Índice (i)", np.arange(1, len(df_pasos_vista) + 1))
        st.dataframe(
            df_pasos_vista.style.format({
                c: "{:.4f}" for c in df_pasos_vista.columns if c not in ("Índice (i)", "Signo")
            }).hide(axis="index"),
            width="stretch",
        )


# Pestaña 3: Correlogramas y prueba de Anderson
def figura_correlograma(valores, color, nombre, etiqueta_y):
    """Construye un correlograma con bandas de significancia de Anderson al 95%."""
    fig = go.Figure()
    for lag, val in zip(lags, valores):
        fig.add_trace(go.Scatter(
            x=[lag, lag], y=[0, val], mode="lines",
            line=dict(color=color, width=2),
            hoverinfo="skip", showlegend=False,
        ))
    fig.add_trace(go.Scatter(
        x=lags, y=valores, mode="markers",
        marker=dict(size=7, color=color, line=dict(color="#FFFFFF", width=1)),
        name=nombre,
        hovertemplate="k = %{x}<br>" + etiqueta_y + " = %{y:.4f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=lags, y=lim_sup_anderson, mode="lines",
        line=dict(color=COLOR_BANDA, width=1.4, dash="dash"),
        name="L+ / L- Anderson 95%", hovertemplate="L+ = %{y:.4f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=lags, y=lim_inf_anderson, mode="lines",
        line=dict(color=COLOR_BANDA, width=1.4, dash="dash"),
        showlegend=False, hovertemplate="L- = %{y:.4f}<extra></extra>",
    ))
    estilo_figura(fig, altura=352, leyenda=True, hover="closest", con_cero=True)
    fig.update_xaxes(title_text="Retraso (k)", dtick=1)
    fig.update_yaxes(title_text=etiqueta_y)
    return fig


with tab3:
    st.caption("Función de autocovarianza, autocorrelación simple y parcial con límites de confianza de Anderson al 95%")

    st.info(
        "**Definiciones utilizadas:**\n"
        "- **Autocovarianza:** $C_k = \\frac{1}{N} \\sum_{t=1}^{N-k} (X_t - \\bar{X})(X_{t+k} - \\bar{X})$ con $0 \\le k < N$ "
        "(para $k=0$, $C_0$ es la varianza muestral sesgada).\n"
        "- **Autocorrelación:** $R_k = \\frac{C_k}{C_0}$.\n"
        "- **Prueba de Anderson (95%):** $L(95\\%) = \\frac{-1 \\pm 1.96\\sqrt{N - k - 1}}{N - k}$."
    )

    col_corr1, col_corr2 = st.columns(2, gap="large")

    with col_corr1:
        st.subheader("Correlograma: Autocorrelación (R_k) y límites L+ / L-")
        mostrar_figura(figura_correlograma(acf_vals, COLOR_SERIE, "R_k", "R_k"))

    with col_corr2:
        st.subheader("Correlograma: Autocorrelación parcial (PACF)")
        mostrar_figura(figura_correlograma(pacf_vals, COLOR_SECUNDARIO, "PACF", "φ(k,k)"))

    st.subheader("Tabla de autocovarianza, autocorrelación y límites de Anderson")
    st.dataframe(
        df_corr.style.format({
            "C_k": "{:.4f}",
            "R_k": "{:.4f}",
            "PACF (phi_kk)": "{:.4f}",
            "sqrt(N - k - 1)": "{:.4f}",
            "L+ (95%)": "{:.4f}",
            "L- (95%)": "{:.4f}",
        }).hide(axis="index"),
        width="stretch",
    )


# Pestaña 4: Modelos AR, MA y ARMA
with tab4:
    st.caption("Estimación de coeficientes AR(p), MA(q) y ARMA(p, q) y selección por AIC y principio de parsimonia")
    aic_min = df_modelos.iloc[0]["AIC"]

    st.markdown(
        f'<div class="banner-info">Mejor modelo seleccionado (principio de parsimonia y menor AIC): <b>{mejor_nombre}</b> '
        f'({mejor_mod.familia}) · AIC = <b>{aic_mejor:,.4f}</b> · BIC = {df_modelos.iloc[0]["BIC"]:,.4f} · '
        f'Varianza residual σ²_ε = {mejor_mod.sigma2:.6f}.</div>',
        unsafe_allow_html=True,
    )

    st.subheader("Comparativa de modelos AR(p), MA(q) y ARMA(p, q) ordenados por AIC")
    df_modelos_vista = df_modelos.copy()
    df_modelos_vista["ΔAIC"] = df_modelos_vista["AIC"] - aic_min

    def _resaltar_mejor(fila):
        return ["background-color:#EFF6FF;" if fila["Modelo"] == mejor_nombre else "" for _ in fila]

    st.dataframe(
        df_modelos_vista.style.format({
            "p": "{:.0f}", "q": "{:.0f}", "Parámetros": "{:.0f}",
            "Varianza residual (σ²_ε)": "{:,.6f}", "AIC": "{:,.4f}",
            "BIC": "{:,.4f}", "ΔAIC": "{:,.4f}",
        }).hide(axis="index").apply(_resaltar_mejor, axis=1),
        width="stretch",
    )

    st.subheader("Ecuaciones de estimación")
    col_f1, col_f2 = st.columns(2, gap="large")

    with col_f1:
        st.markdown("**Modelos autorregresivos $\\text{AR}(p)$ (Yule-Walker):**")
        st.latex(r"z_t = \phi_1 z_{t-1} + \dots + \phi_p z_{t-p} + \varepsilon_t")
        st.latex(r"\text{AR}(1): \quad \hat{\phi}_1 = r_1")
        st.latex(r"\text{AR}(2): \quad \hat{\phi}_1 = \frac{r_1(1 - r_2)}{1 - r_1^2}, \quad \hat{\phi}_2 = \frac{r_2 - r_1^2}{1 - r_1^2}")
        st.latex(
            r"\text{AR}(3): \quad \hat{\phi}_1 = \frac{(1 - r_1^2)(r_1 - r_3) - (1 - r_2)(r_1 r_2 - r_3)}{(1 - r_2)(1 - 2r_1^2 + r_2)}"
        )
        st.latex(
            r"\hat{\phi}_2 = \frac{(1 - r_2)(r_2 + r_2^2 - r_1^2 - r_1 r_3)}{(1 - r_2)(1 - 2r_1^2 + r_2)}, \quad "
            r"\hat{\phi}_3 = \frac{(r_1 - r_3)(r_1^2 - r_2) - (1 - r_2)(r_1 r_2 - r_3)}{(1 - r_2)(1 - 2r_1^2 + r_2)}"
        )
        st.caption("Los residuales se obtienen despejando $\\varepsilon_t = z_t - \\sum \\hat{\\phi}_i z_{t-i}$ para calcular $\\hat{\\sigma}_\\varepsilon^2$.")

    with col_f2:
        st.markdown("**Modelos de promedios móviles $\\text{MA}(q)$ y $\\text{ARMA}(p, q)$:**")
        st.latex(r"Z_t = \underbrace{\phi_1 Z_{t-1} + \phi_2 Z_{t-2} + \dots}_{\text{AR}(p)} + \underbrace{\varepsilon_t - \theta_1 \varepsilon_{t-1} - \theta_2 \varepsilon_{t-2} - \dots}_{\text{MA}(q)}")
        st.latex(r"\sigma_\varepsilon^2 = \frac{C_0}{1 + \theta_1^2 + \theta_2^2 + \dots + \theta_q^2}")
        st.latex(r"\theta_j = -\left[ \frac{C_j}{\sigma_\varepsilon^2} - \theta_1\theta_{j+1} - \theta_2\theta_{j+2} - \dots - \theta_{q-j}\theta_q \right]")
        st.latex(r"\text{MA}(2): \ \theta_1 = -\left[\frac{C_1}{\sigma_\varepsilon^2} - \theta_1\theta_2\right], \ \theta_2 = -\left[\frac{C_2}{\sigma_\varepsilon^2}\right]")
        st.latex(r"\text{MA}(3): \ \theta_1 = -\left[\frac{C_1}{\sigma_\varepsilon^2} - \theta_1\theta_2 - \theta_2\theta_3\right], \ \theta_2 = -\left[\frac{C_2}{\sigma_\varepsilon^2} - \theta_1\theta_3\right], \ \theta_3 = -\left[\frac{C_3}{\sigma_\varepsilon^2}\right]")
        st.caption("El proceso iterativo parte de $\\theta = 0$ y se detiene cuando dos valores consecutivos de $\\sigma_\\varepsilon^2$ convergen.")

    st.markdown('<div class="separador"></div>', unsafe_allow_html=True)
    modelo_inspeccion_nom = st.selectbox(
        "Inspeccionar parámetros e iteraciones de un modelo calibrado:",
        options=list(df_modelos["Modelo"]),
        index=0,
    )
    mod_insp = modelos_ajustados[modelo_inspeccion_nom]

    col_d1, col_d2 = st.columns([1, 1.3], gap="large")
    with col_d1:
        st.markdown(f"**Detalle de parámetros · `{mod_insp.nombre}`**")
        st.write(f"- **Media muestral ($\\bar{{y}}$):** `{mod_insp.mu:.6f}`")
        for i, val in enumerate(mod_insp.phi):
            st.write(f"- **Coeficiente AR $\\hat{{\\phi}}_{i+1}$:** `{val:.6f}`")
        for j, val in enumerate(mod_insp.theta):
            st.write(f"- **Coeficiente MA $\\hat{{\\theta}}_{j+1}$:** `{val:.6f}`")
        st.write(f"- **Varianza residual ($\\hat{{\\sigma}}_\\varepsilon^2$):** `{mod_insp.sigma2:.6f}`")
        st.write(f"- **Desviación del error ($\\hat{{\\sigma}}_\\varepsilon$):** `{np.sqrt(mod_insp.sigma2):.6f}`")
        st.write(f"- **Criterio de Akaike (AIC):** `{mod_insp.aic:.4f}`")

    with col_d2:
        if mod_insp.q > 0 and mod_insp.historial_ma:
            st.markdown(f"**Iteraciones de Box-Jenkins para la componente MA({mod_insp.q}):**")
            filas_it = []
            for h_it in mod_insp.historial_ma:
                fila = {"Iteración": h_it["iter"], "σ²_ε": h_it["sigma_eps2"]}
                for j, th_val in enumerate(h_it["theta"]):
                    fila[f"θ_{j+1}"] = th_val
                filas_it.append(fila)
            df_it = pd.DataFrame(filas_it)
            st.dataframe(
                df_it.style.format({c: "{:.6f}" for c in df_it.columns if c != "Iteración"}).hide(axis="index"),
                width="stretch",
            )
        else:
            st.info("Este modelo es puramente autorregresivo AR(p); sus coeficientes se obtienen directamente por Yule-Walker sin iteración.")


# Pestaña 5: Pronóstico
with tab5:
    st.caption("Pronóstico recursivo a h pasos e intervalos de confianza al 95% desnormalizados a la escala original")
    col_p1, col_p2 = st.columns([1, 1.8], gap="large")

    with col_p1:
        st.subheader(f"Pronóstico ({mejor_nombre})")
        df_fc_vista = df_pronostico.rename(columns={
            "Pronostico": "Pronóstico",
            "IC_Inferior_95%": "IC inf. 95%",
            "IC_Superior_95%": "IC sup. 95%",
        })
        st.dataframe(
            df_fc_vista.style.format({
                c: "{:,.2f}" for c in df_fc_vista.columns if c != "Paso"
            }).hide(axis="index"),
            width="stretch",
        )

    with col_p2:
        st.subheader("Serie histórica y pronóstico en escala original")
        fig_fc = go.Figure()
        n_hist = len(datos_orig)
        x_hist = list(range(1, n_hist + 1))
        x_pred = list(range(n_hist + 1, n_hist + n_forecast + 1))

        fig_fc.add_trace(go.Scatter(
            x=x_hist, y=datos_orig, mode="lines+markers", name="Histórico",
            line=dict(color=COLOR_NEUTRO, width=2),
            marker=dict(size=5, color="#FFFFFF", line=dict(color=COLOR_NEUTRO, width=1.4)),
            hovertemplate="t = %{x}<br>valor = %{y:,.2f}<extra></extra>",
        ))
        fig_fc.add_trace(go.Scatter(
            x=[n_hist, n_hist + 1], y=[datos_orig[-1], pred_orig[0]],
            mode="lines", line=dict(color=COLOR_SERIE, width=1.6, dash="dot"),
            hoverinfo="skip", showlegend=False,
        ))
        fig_fc.add_trace(go.Scatter(
            x=x_pred + x_pred[::-1],
            y=list(ic_sup_orig) + list(ic_inf_orig)[::-1],
            fill="toself", fillcolor="rgba(37,99,235,0.12)",
            line=dict(color="rgba(0,0,0,0)"), name="IC 95%",
            hoverinfo="skip",
        ))
        fig_fc.add_trace(go.Scatter(
            x=x_pred, y=list(pred_orig), mode="lines+markers", name=f"Pronóstico ({mejor_nombre})",
            line=dict(color=COLOR_SERIE, width=2.6),
            marker=dict(size=7, color="#FFFFFF", line=dict(color=COLOR_SERIE, width=2)),
            hovertemplate="paso +%{x}<br>pronóstico = %{y:,.2f}<extra></extra>",
        ))
        fig_fc.add_vline(x=n_hist + 0.5, line=dict(color="#CBD5E1", width=1, dash="dot"))
        estilo_figura(fig_fc, altura=422, leyenda=True)
        fig_fc.update_xaxes(
            title_text="Tiempo (t)",
            dtick=1 if (n_hist + n_forecast) <= 24 else 2,
        )
        fig_fc.update_yaxes(title_text="Magnitud")
        mostrar_figura(fig_fc)


# Pestaña 6: Simulación y exportación
with tab6:
    st.caption("Generación de muestras sintéticas mediante el procedimiento de Box-Muller y descarga de tablas en CSV")
    st.subheader(f"Generación de muestras sintéticas · {n_sinteticas} series ({mejor_nombre})")

    st.info(
        "**Procedimiento de Box-Muller:**\n"
        r"$$w_1 = \left(\ln\left(\frac{1}{\alpha_1}\right)\right)^{\frac{1}{2}} \cos(2\pi\alpha_2), \qquad "
        r"w_2 = \left(\ln\left(\frac{1}{\alpha_1}\right)\right)^{\frac{1}{2}} \operatorname{sen}(2\pi\alpha_2), \qquad "
        r"\varepsilon_t = \hat{\sigma}_\varepsilon w_t$$"
        f"\ncon $\\alpha_1, \\alpha_2 \\sim \\text{{Uniforme}}[0, 1]$, usando $\\pi = {PI_APROX}$ y generación por pares."
    )

    fig_sim = go.Figure()
    fig_sim.add_trace(go.Scatter(
        x=t_axis, y=datos_orig, mode="lines", name="Histórica",
        line=dict(color=COLOR_OSCURO, width=2.6),
        hovertemplate="t = %{x}<br>valor = %{y:,.2f}<extra></extra>",
    ))
    for i, col in enumerate(df_sinteticas.columns):
        fig_sim.add_trace(go.Scatter(
            x=t_axis, y=df_sinteticas[col], mode="lines",
            name=f"Sintética {i + 1}",
            line=dict(color=PALETA_SIM[i % len(PALETA_SIM)], width=1.6),
            opacity=0.8,
            hovertemplate="%{y:,.2f}<extra>" + f"Sintética {i + 1}" + "</extra>",
        ))
    margen_t = 62 if n_sinteticas <= 6 else (100 if n_sinteticas <= 12 else 130)
    estilo_figura(fig_sim, altura=452, leyenda=True, hover="closest", margen_sup=margen_t)
    fig_sim.update_xaxes(title_text="Tiempo (t)", dtick=1)
    fig_sim.update_yaxes(title_text="Magnitud")
    mostrar_figura(fig_sim)

    st.markdown('<div class="separador"></div>', unsafe_allow_html=True)
    st.subheader("Descarga de resultados (CSV)")
    st.caption("Descarga cada tabla de resultados directamente en formato CSV.")

    c_d = st.columns(5)

    with c_d[0]:
        st.download_button(
            "Estadísticos",
            data=pd.DataFrame(list(est_orig.items()), columns=["Estadistico", "Valor"]).to_csv(index=False),
            file_name="estadisticos.csv",
            mime="text/csv",
            width="stretch",
        )
    with c_d[1]:
        st.download_button(
            "Autocorrelación",
            data=df_corr.to_csv(index=False),
            file_name="autocorrelacion.csv",
            mime="text/csv",
            width="stretch",
        )
    with c_d[2]:
        st.download_button(
            "Modelos evaluados",
            data=df_modelos.to_csv(index=False),
            file_name="modelos_evaluados.csv",
            mime="text/csv",
            width="stretch",
        )
    with c_d[3]:
        st.download_button(
            "Pronóstico",
            data=df_pronostico.to_csv(index=False),
            file_name="pronostico.csv",
            mime="text/csv",
            width="stretch",
        )
    with c_d[4]:
        st.download_button(
            "Series sintéticas",
            data=df_sinteticas.to_csv(index=False),
            file_name="series_sinteticas.csv",
            mime="text/csv",
            width="stretch",
        )
