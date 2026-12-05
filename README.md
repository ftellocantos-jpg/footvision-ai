---
title: FootVision AI
emoji: ⚽
colorFrom: green
colorTo: emerald
sdk: docker
app_port: 7860
---

# ⚽ FootVision AI

Aplicación web en español diseñada para jugadores de fútbol (especialmente optimizada para pantallas de celular y computadora), construida con **Python + Flask**, un modelo de visión entrenado en **Teachable Machine** (`keras_model.h5`, imágenes de `224 × 224` px) y **Google Gemini** (`GEMINI_API_KEY`) para el chat entrenador.

---

## ✨ Características principales

* **Pantalla de carga animada:** Logotipo de un balón de fútbol rodando mientras inicializa la aplicación.
* **Campo de fútbol cenital:** Fondo de cancha vista desde arriba al cargar la app.
* **Mascota interactiva:** Un balón parlante recibe al usuario, le explica las opciones y permanece disponible en ciclo continuo hasta seleccionar **Salir**.
* **4 opciones principales:**
  1. **Valoración numérica de carrera (0 a 10 estrellas):** Fórmulas diferenciadas para **Delantero**, **Arquero** y **Defensa**.
  2. **Análisis de técnica con cámara o foto (`keras_model.h5` + `labels.txt`):**
     * Botón para abrir webcam/cámara o subir una foto.
     * Clasifica entre `Patear un balon` (Delantero), `Atajadas` (Arquero) y `Barridas` (Defensa).
     * Muestra la clase, el porcentaje de confianza y un mensaje personalizado para cada clase.
     * Si la confianza es **menor al 70 %**, solicita automáticamente otra foto más clara.
  3. **Chat Entrenador IA (Google Gemini):** Da consejos futbolísticos personalizados usando la valoración y técnica detectada en sesión, o de forma independiente si aún no se ingresaron datos. Incluye respaldo local si no se ha configurado `GEMINI_API_KEY`.
  4. **Salir:** Limpia la sesión y finaliza el programa.

---

## 📁 Estructura del proyecto

```text
Curso IA/
├── app.py                     # Servidor Flask, carga de modelo y endpoints API
├── requirements.txt           # Dependencias de Python
├── .env.example               # Plantilla para variables de entorno (GEMINI_API_KEY)
├── README.md                  # Guía de instalación y uso
├── Recursos/
│   ├── keras_model.h5         # Modelo exportado de Teachable Machine (224x224)
│   ├── labels.txt             # Clases del modelo
│   └── propuesta_footvision_ai.py
├── templates/
│   └── index.html             # Interfaz móvil principal
└── static/
    ├── css/styles.css         # Animación de carga, cancha cenital y estilos móviles
    └── js/app.js              # Mascota, cámara/foto, valoración y chat
```

---

## 🛠️ Requisitos previos

* **Python 3.10 – 3.13** instalado.
* Los archivos `keras_model.h5` y `labels.txt` dentro de `Recursos/` (o en la raíz del proyecto).
* *(Opcional recomendado)* Una API key de Google Gemini (`GEMINI_API_KEY`) obtenida desde [Google AI Studio](https://aistudio.google.com/).

---

## 🚀 Pasos para ejecutarla

### 1. Crear y activar el entorno virtual (PowerShell en Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(En Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate`)*

### 2. Instalar las dependencias

```powershell
pip install -r requirements.txt
```

### 3. Configurar `GEMINI_API_KEY`

Copia el archivo `.env.example` como `.env` y coloca tu clave real:

```powershell
Copy-Item .env.example .env
```

Edita `.env`:

```env
GEMINI_API_KEY=tu_clave_real_de_gemini
FLASK_SECRET_KEY=una_clave_secreta_segura
PORT=5000
```

*(También puedes definirla directamente en PowerShell antes de ejecutar: `$env:GEMINI_API_KEY="tu_clave_real"`)*

### 4. Iniciar la aplicación

```powershell
python app.py
```

Luego abre tu navegador en:
* **Computadora:** `http://127.0.0.1:5000`
* **Celular (en la misma red Wi-Fi):** `http://<IP_LOCAL_DE_TU_PC>:5000`
  *(Ejemplo: `http://192.168.1.25:5000`. En celular, usa el botón **"📱 Cámara del Celular"** para abrir directamente la cámara nativa sin restricciones de HTTPS.)*

---

## 🌐 Publicación permanente gratuita en la nube (Render.com)

1. Sube el proyecto a un repositorio en **GitHub** (`app.py`, `requirements.txt`, `render.yaml`, `Recursos/`, `templates/`, `static/`). **No subas `.env` ni `.venv/`.**
2. Entra a [Render](https://dashboard.render.com/) → **New +** → **Web Service** y conecta tu repositorio de GitHub.
3. Configura:
   * **Build Command:** `pip install -r requirements.txt`
   * **Start Command:** `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120 app:app`
   * **Instance Type:** `Free`
4. En **Environment Variables**, agrega `GEMINI_API_KEY` con tu clave real y `FLASK_SECRET_KEY` con cualquier texto secreto.
5. Haz clic en **Deploy Web Service** y comparte el enlace `https://...onrender.com` con tus compañeros.
