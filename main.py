"""
Módulo de análisis, modelación y simulación estocástica de series de tiempo
siguiendo la metodología Box-Jenkins.

Incluye:
  - Lectura de series desde archivos .csv, .txt o .xlsx.
  - Estadísticos descriptivos muestrales (insesgados y sesgados), sesgo y curtosis.
  - Normalización y desnormalización mediante logaritmo natural, Box-Cox y
    transformación de doble potencia (TSPT).
  - Autocovarianza, autocorrelación simple (ACF), autocorrelación parcial (PACF)
    y límites de significancia de Anderson al 95%.
  - Estimación de modelos AR(p), MA(q) y ARMA(p, q), junto con selección por
    criterio de información de Akaike (AIC) y principio de parsimonia.
  - Pronóstico recursivo a h pasos con intervalos de confianza al 95% en escala original.
  - Generación de series sintéticas mediante el procedimiento de Box-Muller.
"""

import os
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from scipy.optimize import minimize_scalar

warnings.filterwarnings("ignore")

# Configuración base de gráficas en matplotlib
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#E2E8F0",
    "axes.labelcolor": "#334155",
    "axes.titlecolor": "#0F172A",
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "grid.color": "#E8EDF3",
    "grid.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": "#64748B",
    "ytick.color": "#64748B",
    "font.size": 10,
})

COLOR_SERIE = "#2563EB"
COLOR_SECUNDARIO = "#F59E0B"
COLOR_BANDA = "#E11D48"

# Valor truncado de pi utilizado en la generación de pares normales por Box-Muller
PI_APROX = 3.14


# ---------------------------------------------------------------------
# 1. Lectura de datos
# ---------------------------------------------------------------------
def cargar_datos(ruta_archivo=None):
    """
    Lee una serie numérica desde un archivo .csv, .txt o .xlsx.
    Si no se indica ruta o el archivo no existe, devuelve la serie hidrológica
    de 18 observaciones por defecto.
    """
    serie_default = [
        2304.3, 3388.5, 3244.0, 3291.4, 2385.4, 4415.9,
        3234.8, 3748.6, 4027.1, 2454.4, 2536.1, 2698.1,
        3348.6, 3070.1, 2875.8, 3623.6, 3909.1, 2768.5
    ]

    if ruta_archivo and os.path.exists(ruta_archivo):
        try:
            if ruta_archivo.lower().endswith(('.xlsx', '.xls')):
                df = pd.read_excel(ruta_archivo)
            else:
                try:
                    df = pd.read_csv(ruta_archivo, encoding='utf-8')
                except UnicodeDecodeError:
                    df = pd.read_csv(ruta_archivo, encoding='latin-1')

            for col in df.columns:
                try:
                    df[col] = pd.to_numeric(df[col])
                except Exception:
                    pass
            cols_num = df.select_dtypes(include=[np.number]).columns.tolist()

            # Si el archivo usa coma decimal en texto, intentar convertir antes de fallar
            if not cols_num:
                for col in df.columns:
                    conv = pd.to_numeric(df[col].astype(str).str.replace(',', '.'), errors='coerce')
                    if conv.notnull().sum() > len(df) // 2:
                        df[col] = conv
                cols_num = df.select_dtypes(include=[np.number]).columns.tolist()

            if not cols_num:
                raise ValueError("No se encontraron columnas numéricas válidas.")

            col_target = cols_num[0]
            if len(cols_num) > 1:
                candidatos = [c for c in cols_num if any(k in str(c).lower() for k in ["vol", "val", "caudal", "serie"])]
                if candidatos:
                    col_target = candidatos[0]
                else:
                    no_anios = [c for c in cols_num if not ("año" in str(c).lower() or "year" in str(c).lower())]
                    col_target = no_anios[-1] if no_anios else cols_num[-1]

            datos = df[col_target].dropna().values
            print(f"Datos cargados desde '{ruta_archivo}', columna '{col_target}' ({len(datos)} observaciones).")
            return np.array(datos, dtype=float)
        except Exception as e:
            print(f"No se pudo leer el archivo ({e}). Se usará la serie por defecto.")

    print(f"Usando serie predeterminada ({len(serie_default)} observaciones).")
    return np.array(serie_default, dtype=float)


# ---------------------------------------------------------------------
# 2. Estadísticos descriptivos
# ---------------------------------------------------------------------
def calcular_curtosis(datos):
    """
    Calcula el exceso de curtosis insesgado (equivalente a CURTOSIS en Excel)
    y la curtosis total Cu = exceso + 3, donde Cu = 3 corresponde a una normal.
    """
    datos = np.asarray(datos, dtype=float)
    if len(datos) < 4 or np.std(datos) < 1e-12:
        return 0.0, 3.0
    exceso = float(stats.kurtosis(datos, fisher=True, bias=False))
    cu = exceso + 3.0
    return exceso, cu


def calcular_asimetria(datos):
    """
    Calcula el coeficiente de asimetría muestral insesgado (g).
    Un valor cercano a 0 indica simetría respecto a la media.
    """
    datos = np.asarray(datos, dtype=float)
    if len(datos) < 3 or np.std(datos) < 1e-12:
        return 0.0
    return float(stats.skew(datos, bias=False))


def calcular_estadisticos(datos, titulo="Serie"):
    """
    Calcula e imprime en consola el resumen estadístico de la serie:
    media, mediana, varianza y desviación estándar insesgadas (n - 1) y
    sesgadas (n), coeficiente de variación, asimetría (g), exceso de curtosis
    (Cu - 3), curtosis (Cu), mínimo y máximo.
    """
    datos = np.asarray(datos, dtype=float)
    n = len(datos)
    media = float(np.mean(datos))
    mediana = float(np.median(datos))
    var_insesgada = float(np.var(datos, ddof=1)) if n > 1 else 0.0
    std_insesgada = float(np.std(datos, ddof=1)) if n > 1 else 0.0
    var_sesgada = float(np.var(datos, ddof=0))
    std_sesgada = float(np.std(datos, ddof=0))
    cv = (std_insesgada / media) if abs(media) > 1e-12 else np.nan
    asimetria_g = calcular_asimetria(datos)
    exceso_curt, curtosis_cu = calcular_curtosis(datos)

    resumen = {
        "Muestra (n)": n,
        "Media (y_barra)": media,
        "Mediana": mediana,
        "Desv. estándar insesgada (S)": std_insesgada,
        "Varianza insesgada (S^2)": var_insesgada,
        "Exceso de curtosis (Cu - 3)": exceso_curt,
        "Curtosis (Cu)": curtosis_cu,
        "Asimetría / Sesgo (g)": asimetria_g,
        "Desv. estándar sesgada (Ss)": std_sesgada,
        "Varianza sesgada (Ss^2)": var_sesgada,
        "Coef. Variación (CV)": cv,
        "Mínimo": float(np.min(datos)),
        "Máximo": float(np.max(datos)),
    }

    print(f"\n--- Estadísticos: {titulo} ---")
    for k, v in resumen.items():
        if isinstance(v, int):
            print(f"  {k:<30}: {v:>12d}")
        else:
            print(f"  {k:<30}: {v:>12.6f}")
    print("-" * 60)
    return resumen


# ---------------------------------------------------------------------
# 3. Normalización y desnormalización
# ---------------------------------------------------------------------
class Transformador:
    """
    Gestiona la normalización de la serie y su transformación inversa a la escala
    original. Soporta cuatro modos:
      - 'ninguna': trabaja directamente sobre X_i.
      - 'log': Y_i = ln(X_i), con inversa X_i = exp(Y_i).
      - 'box-cox': Y_i = (X_i^lambda - 1) / lambda para lambda != 0.
      - 'doble_potencia': transformación de doble potencia (TSPT) en dos etapas:
          1) Box-Cox centrada: Y_i - Y_barra
          2) Potencia con signo: T_i = sgn(Y_i - Y_barra) * |Y_i - Y_barra|^gamma
        e inversa general:
          X_i = { [ ( (T_i / |T_i|) * |T_i|^(1/gamma) ) + Y_barra ] * lambda + 1 }^(1/lambda)
    """

    def __init__(self, tipo="ninguna", lmbda_manual=None, gamma_manual=None):
        self.tipo = tipo.lower()
        self.lmbda_manual = lmbda_manual
        self.gamma_manual = gamma_manual
        self.params = {}
        self.tabla_pasos = None

    @staticmethod
    def _boxcox_directo(x_adj, lmbda):
        if abs(lmbda) < 1e-8:
            return np.log(x_adj)
        return (np.power(x_adj, lmbda) - 1.0) / lmbda

    @staticmethod
    def _boxcox_inverso(y_val, lmbda, c=0.0):
        if abs(lmbda) < 1e-8:
            return np.exp(y_val) - c
        base = np.maximum(y_val * lmbda + 1.0, 1e-12)
        return np.power(base, 1.0 / lmbda) - c

    def _optimizar_lambda_asimetria(self, x_adj):
        """Busca el valor de lambda que minimiza el cuadrado del sesgo g(Y)."""
        def obj_skew(lmbda):
            try:
                y_bc = self._boxcox_directo(x_adj, lmbda)
                if np.any(np.isnan(y_bc)) or np.any(np.isinf(y_bc)) or np.std(y_bc) < 1e-12:
                    return 1e6
                return calcular_asimetria(y_bc) ** 2
            except Exception:
                return 1e6

        res = minimize_scalar(obj_skew, bounds=(-3.0, 3.0), method="bounded")
        return float(res.x)

    def _optimizar_gamma_curtosis(self, y_centrado, cu_boxcox):
        """
        Ajusta el exponente gamma en TSPT para acercar la curtosis a Cu = 3.
        Cuando Cu < 3 se busca en (0, 1) para acentuar las colas; cuando Cu > 3
        se busca en gamma > 1 para comprimir valores extremos.
        """
        abs_yc = np.abs(y_centrado)
        signos = np.where(y_centrado >= 0, 1.0, -1.0)

        if cu_boxcox < 3.0:
            bounds = (0.05, 0.999)
        elif cu_boxcox > 3.0:
            bounds = (1.001, 5.0)
        else:
            return 1.0

        def obj_kurt(gamma):
            t_val = signos * np.power(abs_yc, gamma)
            if np.any(np.isnan(t_val)) or np.any(np.isinf(t_val)) or np.std(t_val) < 1e-12:
                return 1e6
            _, cu = calcular_curtosis(t_val)
            return (cu - 3.0) ** 2

        res = minimize_scalar(obj_kurt, bounds=bounds, method="bounded")
        return float(res.x)

    def transformar(self, x):
        """Aplica la transformación seleccionada y guarda la tabla intermedia de pasos."""
        x = np.asarray(x, dtype=float)
        # Desplazamiento c para garantizar valores estrictamente positivos en log y Box-Cox
        c = abs(float(np.min(x))) + 1.0 if np.any(x <= 0) else 0.0
        x_adj = x + c

        if self.tipo == "ninguna":
            self.params = {}
            self.tabla_pasos = pd.DataFrame({
                "X (Original)": x,
                "Dato Transformado": x,
            })
            return x.copy()

        elif self.tipo == "log":
            self.params = {"c": c}
            y_log = np.log(x_adj)
            y_bar = float(np.mean(y_log))
            self.params["y_media"] = y_bar
            self.tabla_pasos = pd.DataFrame({
                "X (Original)": x,
                "Y = ln(X)": y_log,
                "Y - Y_media (Centrado)": y_log - y_bar,
                "X Desnormalizado": self.invertir(y_log),
            })
            return y_log

        elif self.tipo == "box-cox":
            lmbda = float(self.lmbda_manual) if self.lmbda_manual is not None else self._optimizar_lambda_asimetria(x_adj)
            y1 = self._boxcox_directo(x_adj, lmbda)
            y_bar = float(np.mean(y1))
            self.params = {
                "lambda": lmbda,
                "y_media": y_bar,
                "c": c,
            }
            self.tabla_pasos = pd.DataFrame({
                "X (Dato original)": x,
                "Y1 (Box-Cox)": y1,
                "Y_i - Y_media (Centrado)": y1 - y_bar,
                "X Desnormalizado": self.invertir(y1),
            })
            return y1

        elif self.tipo == "doble_potencia":
            lmbda = float(self.lmbda_manual) if self.lmbda_manual is not None else self._optimizar_lambda_asimetria(x_adj)
            y1 = self._boxcox_directo(x_adj, lmbda)
            y_bar = float(np.mean(y1))
            y_centrado = y1 - y_bar
            _, cu_bc = calcular_curtosis(y1)

            if self.gamma_manual is not None:
                gamma = float(self.gamma_manual)
            else:
                gamma = self._optimizar_gamma_curtosis(y_centrado, cu_bc)

            signo = np.where(y_centrado >= 0, 1.0, -1.0)
            abs_pot = np.power(np.abs(y_centrado), gamma)
            t_final = signo * abs_pot

            self.params = {
                "lambda": lmbda,
                "y_media": y_bar,
                "gamma": gamma,
                "c": c,
            }
            self.tabla_pasos = pd.DataFrame({
                "X (Dato original)": x,
                "Y1 (Box-Cox)": y1,
                "Y_i - Y_media (Centrado)": y_centrado,
                "Signo": signo.astype(int),
                "|Y_i - Y_media|^gamma": abs_pot,
                "T_i (Doble Potencia)": t_final,
                "X Desnormalizado": self.invertir(t_final),
            })
            return t_final

        else:
            raise ValueError(f"Transformación '{self.tipo}' no reconocida.")

    def invertir(self, y_trans):
        """
        Revierte la transformación aplicada para regresar los valores a la escala
        original X_i, conservando el signo en la potencia inversa de TSPT.
        """
        y_trans = np.asarray(y_trans, dtype=float)

        if self.tipo == "ninguna":
            return y_trans.copy()

        elif self.tipo == "log":
            c = self.params.get("c", 0.0)
            return np.exp(y_trans) - c

        elif self.tipo == "box-cox":
            lmbda = self.params.get("lambda", 1.0)
            c = self.params.get("c", 0.0)
            return self._boxcox_inverso(y_trans, lmbda, c=c)

        elif self.tipo == "doble_potencia":
            lmbda = self.params.get("lambda", 1.0)
            y_bar = self.params.get("y_media", 0.0)
            gamma = self.params.get("gamma", 1.0)
            c = self.params.get("c", 0.0)

            signo = np.where(y_trans >= 0, 1.0, -1.0)
            y_centrado_rec = signo * np.power(np.abs(y_trans), 1.0 / gamma)
            y_bc_rec = y_centrado_rec + y_bar
            return self._boxcox_inverso(y_bc_rec, lmbda, c=c)

        return y_trans.copy()


# ---------------------------------------------------------------------
# 4, 5 y 6. Autocovarianza, autocorrelación y prueba de Anderson
# ---------------------------------------------------------------------
def calcular_autocovarianza_y_autocorrelacion(datos, max_lags=8):
    """
    Calcula la función de autocovarianza C_k y la autocorrelación simple R_k:
        C_k = (1 / N) * sum_{t=1}^{N-k} (X_t - X_barra) * (X_{t+k} - X_barra)
        R_k = C_k / C_0
    Para k = 0, C_0 corresponde a la varianza sesgada de la serie.
    """
    datos = np.asarray(datos, dtype=float)
    N = len(datos)
    x_bar = float(np.mean(datos))

    max_lags = min(max_lags, N - 1)
    c_k = np.zeros(max_lags + 1)
    for k in range(max_lags + 1):
        suma = 0.0
        for t in range(N - k):
            suma += (datos[t] - x_bar) * (datos[t + k] - x_bar)
        c_k[k] = suma / N

    c_0 = c_k[0]
    r_k = c_k / c_0 if c_0 > 0 else np.zeros_like(c_k)
    return c_k, r_k


def calcular_pacf_yule_walker(r_k, max_lags=8):
    """
    Calcula la función de autocorrelación parcial (PACF) phi_{k,k} resolviendo
    las ecuaciones de Yule-Walker de orden 1 a max_lags.
    """
    max_lags = min(max_lags, len(r_k) - 1)
    pacf_vals = np.zeros(max_lags + 1)
    pacf_vals[0] = 1.0

    for k in range(1, max_lags + 1):
        if k == 1:
            pacf_vals[1] = r_k[1]
        elif k == 2:
            denom = 1.0 - r_k[1] ** 2
            pacf_vals[2] = (r_k[2] - r_k[1] ** 2) / denom if abs(denom) > 1e-8 else 0.0
        elif k == 3:
            r1, r2, r3 = r_k[1], r_k[2], r_k[3]
            denom = (1.0 - r2) * (1.0 - 2.0 * (r1 ** 2) + r2)
            if abs(denom) > 1e-8:
                pacf_vals[3] = ((r1 - r3) * (r1 ** 2 - r2) - (1.0 - r2) * (r1 * r2 - r3)) / denom
            else:
                pacf_vals[3] = 0.0
        else:
            R_mat = np.zeros((k, k))
            for i in range(k):
                for j in range(k):
                    R_mat[i, j] = r_k[abs(i - j)]
            r_vec = r_k[1:k + 1]
            try:
                phi_k = np.linalg.solve(R_mat, r_vec)
                pacf_vals[k] = phi_k[-1]
            except np.linalg.LinAlgError:
                pacf_vals[k] = 0.0

    return pacf_vals


def calcular_bandas_anderson(N, max_lags=8):
    """
    Calcula los límites de confianza al 95% de las pruebas de Anderson:
        L(95%) = (-1 +- 1.96 * sqrt(N - k - 1)) / (N - k)
    Devuelve además los arreglos auxiliares N - k y sqrt(N - k - 1).
    """
    lim_sup = np.zeros(max_lags + 1)
    lim_inf = np.zeros(max_lags + 1)
    n_menos_k = np.zeros(max_lags + 1, dtype=int)
    raiz_n_k_1 = np.zeros(max_lags + 1)

    for k in range(max_lags + 1):
        denominador = N - k
        radicando = N - k - 1
        n_menos_k[k] = denominador
        if radicando >= 0 and denominador > 0:
            raiz = np.sqrt(radicando)
            raiz_n_k_1[k] = raiz
            lim_sup[k] = (-1.0 + 1.96 * raiz) / denominador
            lim_inf[k] = (-1.0 - 1.96 * raiz) / denominador
        else:
            raiz_n_k_1[k] = 0.0
            lim_sup[k] = 1.96 / np.sqrt(N)
            lim_inf[k] = -1.96 / np.sqrt(N)

    return lim_sup, lim_inf, n_menos_k, raiz_n_k_1


def analizar_autocorrelacion(datos, max_lags=None):
    """
    Calcula la tabla de autocovarianza, autocorrelación (ACF y PACF) y bandas
    de Anderson al 95%, imprime el resumen y muestra los correlogramas.
    """
    N = len(datos)
    if max_lags is None or max_lags >= N:
        max_lags = min(N - 1, 8)

    lags = np.arange(max_lags + 1)
    c_k, r_k = calcular_autocovarianza_y_autocorrelacion(datos, max_lags=max_lags)
    pacf_vals = calcular_pacf_yule_walker(r_k, max_lags=max_lags)
    lim_sup, lim_inf, n_menos_k, raiz_n_k_1 = calcular_bandas_anderson(N, max_lags=max_lags)

    tabla_corr = pd.DataFrame({
        "k": lags,
        "C_k": c_k,
        "R_k": r_k,
        "PACF (phi_kk)": pacf_vals,
        "N - k": n_menos_k,
        "sqrt(N-k-1)": raiz_n_k_1,
        "L+ (95%)": lim_sup,
        "L- (95%)": lim_inf,
    })

    print("\n--- Tabla de autocovarianza y prueba de Anderson ---")
    print(tabla_corr.to_string(index=False, float_format=lambda x: f"{x:10.4f}"))

    fig, axes = plt.subplots(1, 2, figsize=(14, 4))
    fig.patch.set_facecolor("white")

    markerline, stemlines, baseline = axes[0].stem(lags, r_k)
    plt.setp(stemlines, color=COLOR_SERIE, linewidth=1.8)
    plt.setp(markerline, color=COLOR_SERIE, markersize=6)
    plt.setp(baseline, color="#94A3B8", linewidth=0.9)
    axes[0].plot(lags, lim_sup, color=COLOR_BANDA, linestyle="--", linewidth=1.3, label="L+ / L- Anderson (95%)")
    axes[0].plot(lags, lim_inf, color=COLOR_BANDA, linestyle="--", linewidth=1.3)
    axes[0].axhline(0, color="#CBD5E1", linewidth=0.8)
    axes[0].set_title("Correlograma: Autocorrelación (R_k) y límites de Anderson")
    axes[0].set_xlabel("Retraso (k)")
    axes[0].set_ylabel("R_k")
    axes[0].legend(frameon=False, fontsize=9)

    markerline, stemlines, baseline = axes[1].stem(lags, pacf_vals)
    plt.setp(stemlines, color=COLOR_SECUNDARIO, linewidth=1.8)
    plt.setp(markerline, color=COLOR_SECUNDARIO, markersize=6)
    plt.setp(baseline, color="#94A3B8", linewidth=0.9)
    axes[1].plot(lags, lim_sup, color=COLOR_BANDA, linestyle="--", linewidth=1.3, label="L+ / L- Anderson (95%)")
    axes[1].plot(lags, lim_inf, color=COLOR_BANDA, linestyle="--", linewidth=1.3)
    axes[1].axhline(0, color="#CBD5E1", linewidth=0.8)
    axes[1].set_title("Correlograma: Autocorrelación parcial (PACF)")
    axes[1].set_xlabel("Retraso (k)")
    axes[1].set_ylabel("phi_k")
    axes[1].legend(frameon=False, fontsize=9)

    plt.tight_layout()
    plt.show()

    return tabla_corr


# ---------------------------------------------------------------------
# 7, 8 y 9. Estimación de modelos AR(p), MA(q) y ARMA(p, q)
# ---------------------------------------------------------------------
def estimar_ar(z, p):
    """
    Estima los coeficientes phi_1, ..., phi_p de un modelo AR(p) mediante las
    ecuaciones de Yule-Walker (forma explícita hasta orden 3 y sistema lineal
    para órdenes superiores) y calcula los residuales epsilon_t por despeje directo.
    """
    if p <= 0:
        return np.array([]), z.copy()

    N = len(z)
    _, r_k = calcular_autocovarianza_y_autocorrelacion(z, max_lags=max(p + 1, 4))
    r1 = r_k[1] if len(r_k) > 1 else 0.0
    r2 = r_k[2] if len(r_k) > 2 else 0.0
    r3 = r_k[3] if len(r_k) > 3 else 0.0

    if p == 1:
        phi = np.array([r1])
    elif p == 2:
        denom = 1.0 - r1 ** 2
        if abs(denom) > 1e-8:
            phi_1 = (r1 * (1.0 - r2)) / denom
            phi_2 = (r2 - r1 ** 2) / denom
            phi = np.array([phi_1, phi_2])
        else:
            phi = np.array([r1, 0.0])
    elif p == 3:
        denom = (1.0 - r2) * (1.0 - 2.0 * (r1 ** 2) + r2)
        if abs(denom) > 1e-8:
            phi_1 = ((1.0 - r1 ** 2) * (r1 - r3) - (1.0 - r2) * (r1 * r2 - r3)) / denom
            phi_2 = ((1.0 - r2) * (r2 + r2 ** 2 - r1 ** 2 - r1 * r3)) / denom
            phi_3 = ((r1 - r3) * (r1 ** 2 - r2) - (1.0 - r2) * (r1 * r2 - r3)) / denom
            phi = np.array([phi_1, phi_2, phi_3])
        else:
            phi = np.array([r1, 0.0, 0.0])
    else:
        R_mat = np.zeros((p, p))
        for i in range(p):
            for j in range(p):
                R_mat[i, j] = r_k[abs(i - j)]
        try:
            phi = np.linalg.solve(R_mat, r_k[1:p + 1])
        except np.linalg.LinAlgError:
            phi = np.zeros(p)

    # Despeje de residuales: epsilon_t = z_t - sum(phi_i * z_{t-i})
    eps = np.zeros(N)
    for t in range(p, N):
        eps[t] = z[t] - sum(phi[i] * z[t - 1 - i] for i in range(p))

    return phi, eps


def estimar_ma_box_jenkins(serie_base, q, max_iter=50, tol=1e-6):
    """
    Estima los parámetros theta_1, ..., theta_q y la varianza residual
    sigma_eps^2 de un modelo MA(q) mediante el algoritmo iterativo de
    Box-Jenkins sobre las autocovarianzas C_0, C_1, ..., C_q:
      - Inicializa con theta = 0 y sigma_eps^2 = C_0.
      - Actualiza theta_j = -[ C_j / sigma_eps^2 - sum_{m=1}^{q-j} theta_m * theta_{m+j} ]
      - Recalcula sigma_eps^2 = C_0 / (1 + sum(theta_j^2)) hasta convergencia.
    """
    if q <= 0:
        c_k, _ = calcular_autocovarianza_y_autocorrelacion(serie_base, max_lags=1)
        return np.array([]), float(c_k[0]), []

    c_k, _ = calcular_autocovarianza_y_autocorrelacion(serie_base, max_lags=q)
    C0 = float(c_k[0])
    if C0 <= 1e-12:
        return np.zeros(q), 1e-8, []

    theta = np.zeros(q)
    sigma2 = C0
    historial_iter = [{"iter": 0, "sigma_eps2": sigma2, "theta": theta.copy()}]

    mejor_theta = theta.copy()
    mejor_sigma2 = sigma2

    for it in range(1, max_iter + 1):
        theta_prev = theta.copy()
        sigma2_prev = sigma2

        theta_nuevo = np.zeros(q)
        for j in range(1, q + 1):
            suma_prod = 0.0
            for m in range(1, q - j + 1):
                suma_prod += theta_prev[m - 1] * theta_prev[m + j - 1]
            theta_nuevo[j - 1] = -(c_k[j] / sigma2_prev - suma_prod)

        # Mantener invertibilidad si el paso iterativo produce coeficientes explosivos
        if np.any(np.isnan(theta_nuevo)) or np.sum(theta_nuevo ** 2) > 4.0:
            norma = np.sqrt(np.sum(theta_nuevo ** 2))
            if norma > 0.99:
                theta_nuevo = theta_nuevo * (0.95 / norma)
            sigma2_nuevo = C0 / (1.0 + float(np.sum(theta_nuevo ** 2)))
            mejor_theta = theta_nuevo
            mejor_sigma2 = sigma2_nuevo
            historial_iter.append({"iter": it, "sigma_eps2": sigma2_nuevo, "theta": theta_nuevo.copy()})
            break

        sigma2_nuevo = C0 / (1.0 + float(np.sum(theta_nuevo ** 2)))
        theta = theta_nuevo
        sigma2 = sigma2_nuevo
        mejor_theta = theta.copy()
        mejor_sigma2 = sigma2
        historial_iter.append({"iter": it, "sigma_eps2": sigma2, "theta": theta.copy()})

        if abs(sigma2 - sigma2_prev) < tol:
            break

    return mejor_theta, float(mejor_sigma2), historial_iter


class ModeloBoxJenkins:
    """
    Representa un modelo AR(p), MA(q) o ARMA(p, q) sobre la serie centrada
    Z_t = X_t - mu:
        Z_t = sum_{i=1}^p phi_i Z_{t-i} + epsilon_t - sum_{j=1}^q theta_j epsilon_{t-j}
    """

    def __init__(self, p=0, q=0):
        self.p = int(p)
        self.q = int(q)
        self.mu = 0.0
        self.phi = np.array([])
        self.theta = np.array([])
        self.sigma2 = 0.0
        self.aic = 0.0
        self.bic = 0.0
        self.residuos = np.array([])
        self.datos = np.array([])
        self.historial_ma = []

    @property
    def nombre(self):
        if self.p > 0 and self.q == 0:
            return f"AR({self.p})"
        elif self.p == 0 and self.q > 0:
            return f"MA({self.q})"
        else:
            return f"ARMA({self.p},{self.q})"

    @property
    def familia(self):
        if self.p > 0 and self.q == 0:
            return "AR(p)"
        elif self.p == 0 and self.q > 0:
            return "MA(q)"
        else:
            return "ARMA(p,q)"

    def fit(self, datos):
        """Ajusta los parámetros AR y MA, evalúa los residuales y calcula AIC y BIC."""
        self.datos = np.asarray(datos, dtype=float)
        N = len(self.datos)
        self.mu = float(np.mean(self.datos))
        z = self.datos - self.mu

        if self.p > 0:
            self.phi, eps_ar = estimar_ar(z, self.p)
        else:
            self.phi = np.array([])
            eps_ar = z.copy()

        # En modelos ARMA la componente MA se ajusta sobre los residuales obtenidos del bloque AR
        serie_para_ma = eps_ar[self.p:] if self.p > 0 else z
        if self.q > 0:
            self.theta, sigma2_ma, self.historial_ma = estimar_ma_box_jenkins(serie_para_ma, self.q)
        else:
            self.theta = np.array([])
            self.historial_ma = []

        # Reconstrucción recursiva de residuales epsilon_t
        eps = np.zeros(N)
        inicio = max(self.p, 1) if self.p > 0 else 0
        for t in range(inicio, N):
            ar_part = sum(self.phi[i] * z[t - 1 - i] for i in range(self.p)) if self.p > 0 else 0.0
            ma_part = sum(self.theta[j] * eps[t - 1 - j] for j in range(min(self.q, t))) if self.q > 0 else 0.0
            eps_t = z[t] - ar_part + ma_part
            # Acotar para evitar desbordamiento numérico si theta se aproxima a la frontera de invertibilidad
            eps[t] = np.clip(eps_t, -1e6 * (np.std(z) + 1.0), 1e6 * (np.std(z) + 1.0))

        self.residuos = eps[self.p:] if self.p > 0 else eps
        n_res = len(self.residuos)

        gl = max(n_res - self.p - self.q, 1)
        sigma2_res = float(np.sum(self.residuos ** 2) / gl)
        if self.p == 0 and self.q > 0 and sigma2_ma > 0:
            self.sigma2 = float(sigma2_ma)
        else:
            self.sigma2 = sigma2_res

        n_params = self.p + self.q + 1
        self.aic = float(N * np.log(max(self.sigma2, 1e-10)) + 2.0 * n_params)
        self.bic = float(N * np.log(max(self.sigma2, 1e-10)) + n_params * np.log(N))
        return self

    def resumen_coeficientes(self):
        partes = []
        for i, val in enumerate(self.phi):
            partes.append(f"φ{i+1}={val:.4f}")
        for j, val in enumerate(self.theta):
            partes.append(f"θ{j+1}={val:.4f}")
        return ", ".join(partes) if partes else "-"

    def pronosticar(self, pasos=5, alpha=0.05):
        """
        Genera pronósticos recursivos a h pasos con intervalos de confianza (1 - alpha):
            Z_{t+h} = sum_{i=1}^p phi_i Z_{t+h-i} - sum_{j=1}^q theta_j eps_{t+h-j}
        tomando E[eps_{t+h}] = 0 para h >= 1 y pesos psi_j para la varianza del error.
        """
        z = list(self.datos - self.mu)
        N = len(z)

        eps_hist = np.zeros(N)
        for t in range(self.p, N):
            ar_p = sum(self.phi[i] * z[t - 1 - i] for i in range(self.p)) if self.p > 0 else 0.0
            ma_p = sum(self.theta[j] * eps_hist[t - 1 - j] for j in range(min(self.q, t))) if self.q > 0 else 0.0
            eps_hist[t] = z[t] - ar_p + ma_p
        eps_ext = list(eps_hist)

        psi = np.zeros(pasos)
        psi[0] = 1.0
        for j in range(1, pasos):
            ar_psi = sum(self.phi[i] * psi[j - 1 - i] for i in range(min(j, self.p))) if self.p > 0 else 0.0
            ma_psi = -self.theta[j - 1] if (self.q >= j) else 0.0
            psi[j] = ar_psi + ma_psi

        preds = []
        for _ in range(1, pasos + 1):
            ar_val = sum(self.phi[i] * z[-1 - i] for i in range(self.p)) if self.p > 0 else 0.0
            ma_val = -sum(self.theta[j] * eps_ext[-1 - j] for j in range(self.q)) if self.q > 0 else 0.0
            z_next = ar_val + ma_val
            preds.append(self.mu + z_next)
            z.append(z_next)
            eps_ext.append(0.0)

        z_crit = stats.norm.ppf(1.0 - alpha / 2.0)
        preds = np.array(preds)
        var_h = np.array([self.sigma2 * np.sum(psi[:h] ** 2) for h in range(1, pasos + 1)])
        se_h = np.sqrt(np.maximum(var_h, 1e-10))

        ic_inf = preds - z_crit * se_h
        ic_sup = preds + z_crit * se_h
        return preds, ic_inf, ic_sup


def seleccionar_mejor_modelo(datos, max_p=3, max_q=3):
    """
    Evalúa los modelos candidatos AR(p), MA(q) y ARMA(p, q) hasta los órdenes
    indicados y selecciona el mejor de acuerdo con el menor AIC y, en caso de
    empate, el principio de parsimonia (menor número de parámetros).
    """
    resultados = []
    modelos_dict = {}

    candidatos = []
    for p in range(1, max_p + 1):
        candidatos.append((p, 0))
    for q in range(1, max_q + 1):
        candidatos.append((0, q))
    for p in range(1, max_p + 1):
        for q in range(1, max_q + 1):
            candidatos.append((p, q))

    print("\n--- Evaluación de modelos AR(p), MA(q) y ARMA(p, q) ---")

    for p, q in candidatos:
        mod = ModeloBoxJenkins(p=p, q=q).fit(datos)
        nom = mod.nombre
        resultados.append({
            "Modelo": nom,
            "Familia": mod.familia,
            "p": p,
            "q": q,
            "Parámetros": p + q + 1,
            "Coeficientes": mod.resumen_coeficientes(),
            "Varianza_Res": mod.sigma2,
            "AIC": mod.aic,
            "BIC": mod.bic,
        })
        modelos_dict[nom] = mod

    df_eval = pd.DataFrame(resultados).sort_values(by=["AIC", "Parámetros"]).reset_index(drop=True)
    print(df_eval[["Modelo", "Familia", "Parámetros", "Varianza_Res", "AIC", "BIC", "Coeficientes"]].to_string(
        index=False, float_format=lambda x: f"{x:10.4f}"
    ))

    mejor_fila = df_eval.iloc[0]
    mejor_nombre = mejor_fila["Modelo"]
    mejor_modelo = modelos_dict[mejor_nombre]

    print(f"\nModelo seleccionado (parsimonia y menor AIC): {mejor_nombre}")
    print(f"  AIC: {mejor_fila['AIC']:.4f} | BIC: {mejor_fila['BIC']:.4f} | Varianza residual (sigma_eps^2): {mejor_fila['Varianza_Res']:.4f}")
    print(f"  Coeficientes: {mejor_fila['Coeficientes']} | Media mu = {mejor_modelo.mu:.4f}")

    return mejor_modelo, df_eval, modelos_dict


# ---------------------------------------------------------------------
# 10. Pronóstico en escala original
# ---------------------------------------------------------------------
def pronosticar(modelo, transformador, pasos=5, alpha=0.05):
    """
    Calcula los pronósticos puntuales y bandas de confianza del modelo elegido,
    invirtiendo la transformación para devolver los resultados en escala original.
    """
    pred_trans, ic_inf_t, ic_sup_t = modelo.pronosticar(pasos=pasos, alpha=alpha)

    pred_orig = transformador.invertir(pred_trans)
    ic_inf_orig = transformador.invertir(ic_inf_t)
    ic_sup_orig = transformador.invertir(ic_sup_t)

    # Cuando lambda < 0 la transformación inversa invierte el orden; ordenar bandas explícitamente
    inf_real = np.minimum(ic_inf_orig, ic_sup_orig)
    sup_real = np.maximum(ic_inf_orig, ic_sup_orig)

    df_pronostico = pd.DataFrame({
        "Paso": np.arange(1, pasos + 1),
        "Pronostico": pred_orig,
        f"IC_Inferior_{int((1-alpha)*100)}%": inf_real,
        f"IC_Superior_{int((1-alpha)*100)}%": sup_real,
    })

    print(f"\n--- Pronóstico a {pasos} pasos (escala original) ---")
    print(df_pronostico.to_string(index=False, float_format=lambda x: f"{x:10.4f}"))
    return df_pronostico


# ---------------------------------------------------------------------
# 11. Generación de muestras sintéticas (Box-Muller)
# ---------------------------------------------------------------------
def generador_box_muller(cantidad, usar_pi_aprox=True):
    """
    Genera variables normales por pares mediante el método de Box-Muller:
        w_1 = (ln(1 / alpha_1))^(1/2) * cos(2 * pi * alpha_2)
        w_2 = (ln(1 / alpha_1))^(1/2) * sen(2 * pi * alpha_2)
    donde alpha_1, alpha_2 ~ U[0, 1]. Si 'cantidad' es impar, se descarta el
    último elemento del par generado.
    """
    n_pares = int(np.ceil(cantidad / 2))
    alpha1 = np.random.uniform(1e-10, 1.0, size=n_pares)
    alpha2 = np.random.uniform(0.0, 1.0, size=n_pares)

    if usar_pi_aprox:
        radio = np.power(np.log(1.0 / alpha1), 0.5)
        angulo = 2.0 * PI_APROX * alpha2
    else:
        radio = np.sqrt(2.0 * np.log(1.0 / alpha1))
        angulo = 2.0 * np.pi * alpha2

    w1 = radio * np.cos(angulo)
    w2 = radio * np.sin(angulo)

    normales = np.empty(n_pares * 2)
    normales[0::2] = w1
    normales[1::2] = w2
    return normales[:cantidad]


def generar_muestras_sinteticas(modelo, transformador, num_muestras=4, longitud=None):
    """
    Simula series sintéticas a partir del modelo ajustado usando ruido normal
    generado con Box-Muller (epsilon_t = sigma_eps * w_t) y desnormaliza cada
    trayectoria a la escala original.
    """
    if longitud is None:
        longitud = len(modelo.datos)

    p = modelo.p
    q = modelo.q
    phi = modelo.phi
    theta = modelo.theta
    mu = modelo.mu
    sigma = np.sqrt(max(modelo.sigma2, 1e-10))

    muestras = []
    # Descartar los primeros 50 pasos para eliminar el efecto transitorio de iniciar en cero
    burn_in = 50
    pasos_totales = longitud + burn_in

    for _ in range(num_muestras):
        w = generador_box_muller(pasos_totales)
        eps = sigma * w

        z_sim = np.zeros(pasos_totales)
        inicio = max(p, q, 1)
        for t in range(inicio, pasos_totales):
            ar_comp = sum(phi[i] * z_sim[t - 1 - i] for i in range(p)) if p > 0 else 0.0
            ma_comp = sum(theta[j] * eps[t - 1 - j] for j in range(q)) if q > 0 else 0.0
            z_sim[t] = ar_comp + eps[t] - ma_comp

        y_estable = mu + z_sim[burn_in:]
        y_real = transformador.invertir(y_estable)
        muestras.append(y_real)

    df_sinteticas = pd.DataFrame(
        np.array(muestras).T,
        columns=[f"Sintetica_{i+1}" for i in range(num_muestras)]
    )
    print(f"\nGeneradas {num_muestras} muestras sintéticas de longitud N = {longitud} (Box-Muller).")
    return df_sinteticas


# ---------------------------------------------------------------------
# 12. Exportación a CSV
# ---------------------------------------------------------------------
def exportar_resultados(resumen_est, df_corr, df_modelos, df_forecast, df_sinteticas, prefijo="series_output"):
    """Guarda las tablas de resultados en archivos CSV con el prefijo indicado."""
    pd.DataFrame(list(resumen_est.items()), columns=["Estadistico", "Valor"]).to_csv(f"{prefijo}_estadisticos.csv", index=False)
    df_corr.to_csv(f"{prefijo}_autocorrelacion.csv", index=False)
    df_modelos.to_csv(f"{prefijo}_modelos_evaluados.csv", index=False)
    df_forecast.to_csv(f"{prefijo}_pronostico.csv", index=False)
    df_sinteticas.to_csv(f"{prefijo}_series_sinteticas.csv", index=False)
    print(f"\nResultados exportados con prefijo '{prefijo}_*.csv'.")


# ---------------------------------------------------------------------
# Ejecución en consola
# ---------------------------------------------------------------------
if __name__ == "__main__":
    print("-" * 68)
    print(" Análisis, modelación y simulación estocástica (Box-Jenkins)")
    print("-" * 68)

    ruta = input("Ruta de archivo .csv, .txt o .xlsx (Enter para usar serie de prueba): ").strip()
    datos = cargar_datos(ruta if ruta else None)

    resumen_original = calcular_estadisticos(datos, titulo="Serie original (X)")

    print("\nOpciones de normalización:")
    print("  0. Ninguna (escala original)")
    print("  1. Logaritmos: Y = ln(X)")
    print("  2. Box-Cox: Y = (X^lambda - 1) / lambda")
    print("  3. Doble potencia Box-Cox (TSPT): T_i = sgn(Y_i - Y_m) * |Y_i - Y_m|^gamma")
    opc = input("Selecciona una opción (0-3) [0]: ").strip()

    mapa_norm = {"0": "ninguna", "1": "log", "2": "box-cox", "3": "doble_potencia"}
    metodo_norm = mapa_norm.get(opc, "ninguna")

    lmbda_usr, gamma_usr = None, None
    if metodo_norm in ("box-cox", "doble_potencia"):
        txt_l = input("  Valor de lambda (Enter para optimizar con g -> 0): ").strip()
        if txt_l:
            lmbda_usr = float(txt_l.replace(",", "."))
    if metodo_norm == "doble_potencia":
        txt_g = input("  Valor de gamma (Enter para optimizar con Cu -> 3): ").strip()
        if txt_g:
            gamma_usr = float(txt_g.replace(",", "."))

    transf = Transformador(tipo=metodo_norm, lmbda_manual=lmbda_usr, gamma_manual=gamma_usr)
    datos_trabajo = transf.transformar(datos)

    if metodo_norm != "ninguna":
        print("\nParámetros de normalización:", transf.params)
        calcular_estadisticos(datos_trabajo, titulo=f"Serie normalizada ({metodo_norm})")

    df_correlaciones = analizar_autocorrelacion(datos_trabajo, max_lags=8)
    mejor_modelo, df_modelos, _ = seleccionar_mejor_modelo(datos_trabajo, max_p=3, max_q=3)

    n_pasos = 5
    df_pronostico = pronosticar(mejor_modelo, transf, pasos=n_pasos)
    df_sinteticas = generar_muestras_sinteticas(mejor_modelo, transf, num_muestras=4)

    plt.figure(figsize=(10, 5))
    eje_x_orig = np.arange(1, len(datos) + 1)
    eje_x_pred = np.arange(len(datos) + 1, len(datos) + n_pasos + 1)

    plt.plot(eje_x_orig, datos, marker="o", markersize=5, color="#94A3B8", label="Datos históricos")
    plt.plot([len(datos), len(datos) + 1], [datos[-1], df_pronostico["Pronostico"].iloc[0]],
             linestyle=":", linewidth=1.2, color=COLOR_SERIE)
    plt.plot(eje_x_pred, df_pronostico["Pronostico"], marker="s", markersize=5,
             color=COLOR_SERIE, label=f"Pronóstico ({mejor_modelo.nombre})")
    plt.fill_between(
        eje_x_pred,
        df_pronostico.iloc[:, 2],
        df_pronostico.iloc[:, 3],
        color=COLOR_SERIE,
        alpha=0.12,
        label="Intervalo de confianza 95%"
    )
    plt.axvline(len(datos) + 0.5, color="#CBD5E1", linewidth=1, linestyle=":")
    plt.title(f"Serie histórica y pronóstico ({mejor_modelo.nombre}) en escala original")
    plt.xlabel("Tiempo (t)")
    plt.ylabel("Magnitud")
    plt.legend(frameon=False, fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()

    guardar = input("\n¿Exportar resultados a archivos CSV? (s/n) [s]: ").strip().lower()
    if guardar != "n":
        exportar_resultados(
            resumen_est=resumen_original,
            df_corr=df_correlaciones,
            df_modelos=df_modelos,
            df_forecast=df_pronostico,
            df_sinteticas=df_sinteticas,
        )
