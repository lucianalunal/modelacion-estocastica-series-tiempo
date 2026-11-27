# Análisis, Modelación y Simulación de Series de Tiempo (Box-Jenkins)

Este repositorio implementa una herramienta completa en Python para analizar series de tiempo univariadas mediante la metodología Box-Jenkins. El flujo abarca desde el cálculo de estadísticos muestrales y la normalización de datos hasta la calibración de modelos $\text{AR}(p)$, $\text{MA}(q)$ y $\text{ARMA}(p, q)$, la generación de pronósticos con intervalos de confianza y la simulación de muestras sintéticas con el procedimiento de Box-Muller.

El proyecto cuenta con dos modos de uso: una aplicación web interactiva construida con Streamlit (`app.py`) y un script de consola (`main.py`) que comparte exactamente las mismas rutinas de cálculo.

---

## Requisitos e instalación

Se requiere **Python 3.10 o superior**. Para preparar el entorno desde cero en Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

En macOS o Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Las dependencias principales son `numpy`, `pandas`, `scipy`, `matplotlib`, `plotly`, `streamlit` y `openpyxl` (para lectura de archivos `.xlsx`).

---

## Cómo ejecutar el proyecto

### 1. Aplicación web (Streamlit)

```powershell
streamlit run app.py
```

Al iniciar, Streamlit abrirá la interfaz en `http://localhost:8501`. Si no abre automáticamente, basta con copiar esa dirección en el navegador.

### 2. Ejecución por consola

```powershell
python main.py
```

El script solicitará por teclado la ruta del archivo de entrada (o usará la serie hidrológica de ejemplo si se presiona `Enter`), el método de normalización deseado, mostrará las gráficas de correlogramas y pronóstico, y preguntará si se desean exportar las tablas resultantes en formato `.csv`.

---

## Estructura del repositorio

| Archivo / Carpeta | Descripción |
| :--- | :--- |
| `app.py` | Interfaz web en Streamlit con gráficas interactivas en Plotly, tablas detalladas y botones de descarga en CSV. |
| `main.py` | Núcleo de cálculo numérico (transformaciones, correlogramas, estimación AR/MA/ARMA, pronóstico y Box-Muller) y modo consola. |
| `datos_ejemplo.csv` / `volumen.csv` | Series de prueba en formato CSV para probar la carga de archivos externos. |
| `requirements.txt` | Lista de paquetes de Python necesarios para ejecutar el proyecto. |
| `docs/img/` | Capturas de pantalla de la interfaz utilizadas en esta documentación. |

---

## Guía de uso de la aplicación

### Barra lateral de configuración

1. **Serie de entrada**: permite subir archivos `.csv`, `.txt` o `.xlsx` (si el archivo tiene varias columnas numéricas, se habilita un selector para elegir la columna de análisis). Si no se carga ningún archivo, se puede alternar entre dos series precargadas: una serie hidrológica anual de 18 observaciones y una serie corta de prueba de 6 datos (`[18, 23, 14, 30, 25, 16]`).
2. **Transformación**: permite trabajar en escala original o aplicar normalización por logaritmos, Box-Cox o doble potencia (TSPT). En estos dos últimos métodos es posible dejar que el programa optimice $\lambda$ y $\gamma$ automáticamente, o introducir valores manuales.
3. **Calibración y simulación**: permite elegir qué familias evaluar (`AR(p)`, `MA(q)`, `ARMA(p,q)`), ajustar los órdenes máximos $p$ y $q$ (hasta 3), definir el número de retrasos $k$ para los correlogramas, el horizonte de pronóstico $h$ y la cantidad de series sintéticas a generar.

### Pestañas principales

#### 1. Datos y estadísticos

Presenta la tabla de momentos muestrales de la serie original (media, mediana, varianza y desviación estándar insesgadas y sesgadas, coeficiente de variación, sesgo y curtosis) junto con su gráfica temporal.

![Pestaña Datos y estadísticos](docs/img/01_datos_estadisticos.png)

#### 2. Normalización

Muestra los parámetros ajustados ($\lambda$, $\bar{y}$, $\gamma$ y desplazamiento $c$ en caso de valores no positivos), la tabla comparativa entre estadísticos originales y transformados, las gráficas comparativas y el desglose paso a paso de la transformación y su inversa.

![Pestaña Normalización](docs/img/02_normalizacion.png)

#### 3. Correlogramas

Grafica la función de autocorrelación simple ($R_k$) y parcial (PACF) junto con las bandas de Anderson al 95%, además de la tabla completa de $C_k$, $R_k$, $\phi_{kk}$, $N-k$, $\sqrt{N-k-1}$, $L^+$ y $L^-$.

![Pestaña Correlogramas](docs/img/03_correlogramas.png)

#### 4. Modelos AR, MA y ARMA

Ordena todos los modelos evaluados según el criterio de Akaike (AIC) y el principio de parsimonia, marca el modelo óptimo y permite inspeccionar sus coeficientes y la tabla de iteraciones de convergencia para modelos con componente MA.

![Pestaña Modelos AR, MA y ARMA](docs/img/04_modelos.png)

#### 5. Pronóstico

Muestra la tabla de valores pronosticados a $h$ pasos con sus límites inferior y superior del 95%, desnormalizados a la escala original, y su gráfica continua respecto al histórico.

![Pestaña Pronóstico](docs/img/05_pronostico.png)

#### 6. Simulación y exportación

Superpone las trayectorias sintéticas generadas con la serie histórica y ofrece cinco botones para descargar en CSV las tablas de estadísticos, autocorrelación, modelos evaluados, pronóstico y series sintéticas.

![Pestaña Simulación y exportación](docs/img/06_simulacion.png)

---

## Metodología implementada

### 1. Estadísticos descriptivos

Para una serie $X_1, \dots, X_n$ se calculan tanto los estimadores insesgados ($S^2, S$ con divisor $n-1$) como los sesgados ($S_s^2, S_s$ con divisor $n$), el coeficiente de variación ($S / \bar{y}$), el coeficiente de asimetría muestral $g$ (valor de referencia $0$ en una distribución normal) y la curtosis $\text{Cu}$ obtenida a partir del exceso de curtosis más $3$ (valor de referencia $\text{Cu} = 3$).

### 2. Normalización y desnormalización

**Logaritmo natural**: $Y_i = \ln(X_i)$, con inversa $X_i = e^{Y_i}$.

**Box-Cox**: para $\lambda \neq 0$, se aplica la transformación de potencia y su inversa:

```math
Y_i = \frac{X_i^\lambda - 1}{\lambda}, \qquad X_i = (\lambda Y_i + 1)^{1/\lambda}
```

En modo automático, $\lambda$ se ajusta numéricamente para llevar la asimetría $g$ de $Y$ lo más cerca posible de $0$.

**Doble potencia Box-Cox (TSPT)**: parte de los valores Box-Cox centrados respecto a su media $\bar{y}$ y aplica una transformación de potencia con signo:

```math
T_i = \text{sgn}(Y_i - \bar{y}) \cdot |Y_i - \bar{y}|^\gamma
```

En modo automático, si la curtosis tras Box-Cox cumple $\text{Cu} < 3$ se busca $0 < \gamma < 1$, y si $\text{Cu} > 3$ se busca $\gamma > 1$, buscando acercar $\text{Cu}$ a $3$. Para regresar a la escala original se emplea la ecuación inversa:

```math
X_i = \left\{ \left[ \left( \frac{T_i}{|T_i|} \cdot |T_i|^{1/\gamma} \right) + \bar{y} \right] \lambda + 1 \right\}^{1/\lambda}
```

Si la serie original contiene valores menores o iguales a cero, se suma automáticamente un desplazamiento $c = |\min(X)| + 1$ antes de transformar y se resta al desnormalizar.

### 3. Autocovarianza, autocorrelación y límites de Anderson

Para cada retraso $0 \le k < N$:

```math
C_k = \frac{1}{N} \sum_{t=1}^{N-k} (X_t - \bar{X})(X_{t+k} - \bar{X}), \qquad R_k = \frac{C_k}{C_0}
```

La autocorrelación parcial $\phi_{kk}$ se obtiene resolviendo el sistema de Yule-Walker de orden $k$, y las bandas de significancia de Anderson al 95% se calculan mediante:

```math
L(95\%) = \frac{-1 \pm 1.96\sqrt{N - k - 1}}{N - k}
```

### 4. Estimación de modelos y selección

Trabajando sobre la serie centrada $Z_t = X_t - \mu$:

**Modelos AR(p)**: los coeficientes $\hat{\phi}$ se calculan con las ecuaciones de Yule-Walker y los residuales se despejan directamente a partir de la serie centrada:

```math
\varepsilon_t = Z_t - \sum_{i=1}^p \hat{\phi}_i Z_{t-i}
```

**Modelos MA(q)**: partiendo de $\theta = 0$ y $\sigma_\varepsilon^2 = C_0$, se iteran hasta convergencia las expresiones de momentos de Box-Jenkins:

```math
\sigma_\varepsilon^2 = \frac{C_0}{1 + \sum_{j=1}^q \theta_j^2}, \qquad \theta_j = -\left[\frac{C_j}{\sigma_\varepsilon^2} - \sum_{m=1}^{q-j} \theta_m \theta_{m+j}\right]
```

**Modelos ARMA(p, q)**: se estima primero la parte $\text{AR}(p)$, se ajusta la componente $\text{MA}(q)$ sobre las autocovarianzas de los residuales autorregresivos y se reconstruye recursivamente la serie de errores $\varepsilon_t$.

La selección automática escoge el modelo con menor $\text{AIC} = N \ln(\hat{\sigma}_\varepsilon^2) + 2(p + q + 1)$, desempatando por parsimonia en favor del menor número de parámetros.

### 5. Pronóstico y muestras sintéticas

El pronóstico a $h$ pasos se evalúa recursivamente tomando $\mathbb{E}[\varepsilon_{N+h}] = 0$ para $h \ge 1$, con varianza del error calculada a partir de los pesos $\psi_j$ de la representación lineal del modelo. Tanto la predicción puntual como las bandas al 95% se devuelven en la escala original.

Para la simulación de muestras sintéticas se generan pares normales estándar mediante Box-Muller con $\pi = 3.14$:

```math
w_1 = \left(\ln\left(\frac{1}{\alpha_1}\right)\right)^{1/2} \cos(2\pi\alpha_2), \qquad w_2 = \left(\ln\left(\frac{1}{\alpha_1}\right)\right)^{1/2} \text{sen}(2\pi\alpha_2)
```

con $\alpha_1, \alpha_2 \sim U[0, 1]$. Cada serie se simula escalando el ruido como $\varepsilon_t = \hat{\sigma}_\varepsilon w_t$, descartando 50 pasos iniciales de estabilización y desnormalizando el resultado final.
