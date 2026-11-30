# Análisis, Modelación y Simulación de Series de Tiempo (Box-Jenkins)

🌐 **Aplicación web interactiva en vivo:** [https://lucianalunal.github.io/modelacion-estocastica-series-tiempo/](https://lucianalunal.github.io/modelacion-estocastica-series-tiempo/)

Este repositorio implementa una herramienta completa para analizar series de tiempo univariadas mediante la metodología **Box-Jenkins**. El flujo abarca desde el cálculo de momentos muestrales y la normalización por potencia hasta la calibración de modelos $\text{AR}(p)$, $\text{MA}(q)$ y $\text{ARMA}(p, q)$, la generación de pronósticos con intervalos de confianza al 95% y la simulación de muestras sintéticas con el procedimiento de Box-Muller.

El proyecto cuenta con tres modalidades de ejecución que comparten la misma formulación matemática:
1. **Aplicación web editorial propia (`server.py` + `web/`)**: interfaz web en HTML/CSS/JS con gráficas científicas vectoriales en SVG, modo claro/oscuro, vista por etapa o cuaderno completo, conectada directamente a `main.py` en local y disponible en línea mediante GitHub Pages.
2. **Script de consola (`main.py`)**: núcleo numérico en Python con ejecución interactiva por terminal.
3. **Interfaz alternativa en Streamlit (`app.py`)**: versión clásica en Python sobre Streamlit.

---

## Requisitos e instalación local

Se requiere **Python 3.10 o superior**. Para preparar el entorno en Windows (PowerShell):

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

---

## Cómo ejecutar el proyecto

### 1. Aplicación web propia (Recomendada)

En Windows puedes iniciarla con doble clic sobre `iniciar_web.bat`, o desde terminal:

```powershell
python server.py
```

El servidor abrirá automáticamente la interfaz en `http://127.0.0.1:8505` ejecutando los cálculos sobre `main.py`. También puedes abrirla directamente sin instalar nada desde [GitHub Pages](https://lucianalunal.github.io/modelacion-estocastica-series-tiempo/).

### 2. Ejecución por consola

```powershell
python main.py
```

El script solicitará la ruta del archivo de entrada (o usará la serie hidrológica anual de 18 observaciones al presionar `Enter`), el método de normalización deseado, mostrará las gráficas y permitirá exportar las tablas en formato `.csv`.

### 3. Versión alternativa en Streamlit

```powershell
streamlit run app.py
```

---

## Estructura del repositorio

| Archivo / Carpeta | Descripción |
| :--- | :--- |
| `web/` | Interfaz web propia (`index.html`, `styles.css`, `app.js`, `charts.js`, `engine.js`) con gráficas interactivas en SVG, ecuaciones en KaTeX y soporte para GitHub Pages. |
| `server.py` / `iniciar_web.bat` | Servidor HTTP ligero en Python que conecta la interfaz `web/` directamente con las rutinas numéricas de `main.py`. |
| `main.py` | Núcleo de cálculo numérico (transformaciones, correlogramas, estimación AR/MA/ARMA, pronóstico y Box-Muller) y modo consola. |
| `app.py` | Interfaz alternativa construida en Streamlit. |
| `datos_ejemplo.csv` / `volumen.csv` | Series hidrológicas de prueba en formato CSV para verificar la carga de archivos. |
| `docs/img/` | Capturas de pantalla de las seis etapas de la interfaz web. |

---

## Guía visual de la interfaz

### Riel lateral de parámetros y barra superior

1. **Serie de entrada**: permite cargar o arrastrar archivos `.csv`, `.txt` o `.xlsx` (con detección automática de columnas numéricas y ejes temporales como `Año`), o alternar entre la serie hidrológica anual de 18 observaciones y la serie corta de prueba (`[18, 23, 14, 30, 25, 16]`).
2. **Transformación**: permite modelar en escala original o aplicar logaritmo natural, Box-Cox o doble potencia (TSPT), con optimización automática de $\lambda$ ($g \to 0$) y $\gamma$ ($\text{Cu} \to 3$) o ingreso manual.
3. **Calibración y horizonte**: selección de familias `AR(p)`, `MA(q)` y `ARMA(p,q)`, órdenes máximos $p$ y $q$, retrasos $k$ del correlograma, horizonte de pronóstico $h$ y número de muestras sintéticas Box-Muller.
4. **Modos de visualización**: conmutador entre **Vista por etapa**, **Ver cuaderno completo** (las 6 secciones desplegadas en una sola hoja continua), **Modo claro / Modo oscuro**, exportación vectorial **SVG** en cada gráfica y descarga directa de los **5 archivos CSV**.

### Etapas del laboratorio

#### 01. Serie observada y momentos muestrales

Presenta los momentos descriptivos en escala original (media, mediana, varianza y desviación estándar insesgadas y sesgadas, coeficiente de variación, asimetría y curtosis) junto con la trayectoria histórica interactiva.

![Etapa 01: Serie y momentos](docs/img/01_datos_estadisticos.png)

#### 02. Normalización y verificación de inversa

Compara los momentos antes y después de normalizar, grafica la serie original frente a la transformada de manera sincronizada y desglosa paso a paso la transformación directa y su desnormalización exacta $\hat{X}_i = X_i$.

![Etapa 02: Normalización](docs/img/02_normalizacion.png)

#### 03. Correlogramas y bandas de significancia de Anderson

Grafica las funciones de autocorrelación simple ($R_k$) y parcial por Yule-Walker ($\phi_{kk}$) junto con las bandas bilaterales de Anderson al 95%, acompañadas de la tabla completa de $C_k$, $R_k$, $\phi_{kk}$, $N-k$, $\sqrt{N-k-1}$, $L^+$ y $L^-$.

![Etapa 03: Correlogramas](docs/img/03_correlogramas.png)

#### 04. Calibración de modelos AR, MA y ARMA

Clasifica todos los modelos candidatos según el criterio de información de Akaike (AIC) y el principio de parsimonia. Al seleccionar cualquier fila se inspeccionan sus parámetros ($\bar{y}$, $\hat{\phi}$, $\hat{\theta}$, $\hat{\sigma}_\varepsilon^2$), la tabla de iteraciones de convergencia MA de Box-Jenkins y se puede activar dicho modelo para pronóstico y simulación.

![Etapa 04: Modelos AR, MA y ARMA](docs/img/04_modelos.png)

#### 05. Pronóstico recursivo

Muestra la proyección puntual a $h$ pasos y sus intervalos de confianza del 95% invertidos a la escala original, enlazados gráficamente con el registro histórico.

![Etapa 05: Pronóstico](docs/img/05_pronostico.png)

#### 06. Simulación sintética Box-Muller y exportación CSV

Superpone las trayectorias sintéticas generadas con la serie histórica (con resaltado interactivo por serie en la leyenda) y permite descargar en un clic las tablas `estadisticos.csv`, `autocorrelacion.csv`, `modelos_evaluados.csv`, `pronostico.csv` y `series_sinteticas.csv`.

![Etapa 06: Simulación y exportación](docs/img/06_simulacion.png)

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
