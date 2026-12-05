# -*- coding: utf-8 -*-
"""Servidor web Flask para FootVision AI."""

from __future__ import annotations

import base64
import io
import os
from pathlib import Path
import threading
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
import numpy as np
from PIL import Image, ImageOps

try:
    from ai_edge_litert.interpreter import Interpreter as TFLiteInterpreter
except ImportError:
    TFLiteInterpreter = None

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "footvision-ai-dev-secret-2026")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max upload

UMBRAL_CONFIANZA = 70.0
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

MENSAJES_TECNICA: dict[str, dict[str, str]] = {
    "Patear un balon": {
        "posicion": "Delantero",
        "mensaje": (
            "¡Buena postura de remate (perfil Delantero)! Trabaja el apoyo del pie no hábil "
            "y el acompañamiento del cuerpo para ganar precisión y potencia."
        ),
    },
    "Atajadas": {
        "posicion": "Arquero",
        "mensaje": (
            "¡Gran reflejo y blocaje (perfil Arquero)! Mantén el centro de gravedad bajo "
            "y las manos firmes delante del cuerpo para reducir rebotes."
        ),
    },
    "Barridas": {
        "posicion": "Defensa",
        "mensaje": (
            "¡Buen timing defensivo (perfil Defensa)! Cuida el ángulo de entrada atacando "
            "el balón limpio y prepárate para reincorporarte rápido."
        ),
    },
}


def resolver_ruta_recurso(nombre_archivo: str) -> Path:
    """Busca un archivo de modelo primero en Recursos/ y luego en la raíz."""
    ruta_recursos = BASE_DIR / "Recursos" / nombre_archivo
    if ruta_recursos.exists():
        return ruta_recursos
    ruta_raiz = BASE_DIR / nombre_archivo
    if ruta_raiz.exists():
        return ruta_raiz
    raise FileNotFoundError(
        f"No se encontró '{nombre_archivo}' ni en '{ruta_recursos}' ni en '{ruta_raiz}'."
    )


def cargar_etiquetas(ruta_labels: Path) -> list[str]:
    """Lee labels.txt de Teachable Machine removiendo el índice numérico inicial."""
    etiquetas: list[str] = []
    with ruta_labels.open("r", encoding="utf-8") as archivo:
        for linea in archivo:
            limpia = linea.strip()
            if not limpia:
                continue
            partes = limpia.split(" ", 1)
            etiquetas.append(partes[1].strip() if len(partes) > 1 and partes[0].isdigit() else limpia)
    return etiquetas


RUTA_ETIQUETAS = resolver_ruta_recurso("labels.txt")
ETIQUETAS_TECNICA = cargar_etiquetas(RUTA_ETIQUETAS)

_INFERENCIA_LOCK = threading.Lock()
_MOTOR_MODELO = ""
_TFLITE_INTERPRETER = None
_TFLITE_INPUT_INDEX = 0
_TFLITE_OUTPUT_INDEX = 0
_MODELO_KERAS = None


def inicializar_modelo() -> None:
    """Carga model.tflite (ligero para nube) o keras_model.h5 (respaldo local)."""
    global _MOTOR_MODELO, _TFLITE_INTERPRETER, _TFLITE_INPUT_INDEX, _TFLITE_OUTPUT_INDEX, _MODELO_KERAS

    preferir_keras = os.getenv("PREFER_KERAS", "0") == "1"
    if not preferir_keras and TFLiteInterpreter is not None:
        try:
            ruta_tflite = resolver_ruta_recurso("model.tflite")
            interprete = TFLiteInterpreter(model_path=str(ruta_tflite))
            interprete.allocate_tensors()
            _TFLITE_INTERPRETER = interprete
            _TFLITE_INPUT_INDEX = interprete.get_input_details()[0]["index"]
            _TFLITE_OUTPUT_INDEX = interprete.get_output_details()[0]["index"]
            _MOTOR_MODELO = "tflite"
            return
        except FileNotFoundError:
            pass

    try:
        import tf_keras
    except ImportError:
        tf_keras = None

    if tf_keras is not None:
        ruta_h5 = resolver_ruta_recurso("keras_model.h5")
        _MODELO_KERAS = tf_keras.models.load_model(str(ruta_h5), compile=False)
        _MOTOR_MODELO = "keras_h5"
        return

    raise RuntimeError(
        "No hay motor de inferencia disponible. Instala 'ai-edge-litert' (con model.tflite) "
        "o 'tf-keras' (con keras_model.h5)."
    )


def predecir_tecnica(tensor: np.ndarray) -> np.ndarray:
    """Ejecuta la predicción de forma segura para múltiples hilos."""
    with _INFERENCIA_LOCK:
        if _MOTOR_MODELO == "tflite" and _TFLITE_INTERPRETER is not None:
            _TFLITE_INTERPRETER.set_tensor(_TFLITE_INPUT_INDEX, tensor)
            _TFLITE_INTERPRETER.invoke()
            return _TFLITE_INTERPRETER.get_tensor(_TFLITE_OUTPUT_INDEX)[0]
        if _MODELO_KERAS is not None:
            return _MODELO_KERAS.predict(tensor, verbose=0)[0]
    raise RuntimeError("El modelo no está inicializado.")


inicializar_modelo()


def parsear_entero_no_negativo(valor: Any, nombre_campo: str) -> int:
    """Convierte y valida que una estadística numérica sea un entero >= 0."""
    try:
        numero = int(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"El campo '{nombre_campo}' debe ser un número entero válido.") from exc
    if numero < 0:
        raise ValueError(f"El campo '{nombre_campo}' no puede ser negativo.")
    return numero


def calcular_valoracion_posicion(posicion: str, datos: dict[str, Any]) -> dict[str, Any]:
    """Calcula la valoración sobre 10 estrellas según las fórmulas de FootVision AI."""
    pos = posicion.strip().lower()

    if pos == "delantero":
        goles = parsear_entero_no_negativo(datos.get("goles_anotados"), "goles anotados")
        tiros = parsear_entero_no_negativo(datos.get("tiros_realizados"), "tiros realizados")
        tiros_puerta = parsear_entero_no_negativo(datos.get("tiros_a_puerta"), "tiros a puerta")
        asistencias = parsear_entero_no_negativo(datos.get("asistencias"), "asistencias")

        puntaje_bruto = (
            (goles / 500) * 0.40
            + (tiros / 600) * 0.20
            + (tiros_puerta / 700) * 0.10
            + (asistencias / 800) * 0.30
        ) * 10
        estadisticas = {
            "Goles anotados": goles,
            "Tiros realizados": tiros,
            "Tiros a puerta": tiros_puerta,
            "Asistencias": asistencias,
        }
        etiqueta_posicion = "Delantero"

    elif pos in {"arquero", "portero"}:
        atajadas = parsear_entero_no_negativo(datos.get("atajadas"), "atajadas")
        asistencias = parsear_entero_no_negativo(datos.get("asistencias"), "asistencias")
        recuperaciones = parsear_entero_no_negativo(datos.get("recuperaciones"), "recuperaciones")

        puntaje_bruto = (
            (atajadas / 500) * 0.34
            + (asistencias / 120) * 0.33
            + (recuperaciones / 2100) * 0.33
        ) * 10
        estadisticas = {
            "Atajadas": atajadas,
            "Asistencias": asistencias,
            "Recuperaciones": recuperaciones,
        }
        etiqueta_posicion = "Arquero"

    elif pos == "defensa":
        entradas = parsear_entero_no_negativo(datos.get("entradas"), "entradas")
        duelos = parsear_entero_no_negativo(datos.get("duelos_ganados"), "duelos ganados")
        despejes = parsear_entero_no_negativo(datos.get("despejes"), "despejes")

        puntaje_bruto = (
            (entradas / 1400) * 0.34
            + (duelos / 1000) * 0.33
            + (despejes / 1000) * 0.33
        ) * 10
        estadisticas = {
            "Entradas": entradas,
            "Duelos ganados": duelos,
            "Despejes": despejes,
        }
        etiqueta_posicion = "Defensa"

    else:
        raise ValueError("Posición no válida. Elige Delantero, Arquero o Defensa.")

    estrellas = round(min(max(puntaje_bruto, 0.0), 10.0), 2)
    if estrellas >= 8.5:
        nivel = "Nivel Élite / Leyenda"
    elif estrellas >= 6.0:
        nivel = "Jugador Consolidado"
    elif estrellas >= 3.0:
        nivel = "En Crecimiento"
    else:
        nivel = "Etapa Formativa"

    return {
        "posicion": etiqueta_posicion,
        "estadisticas": estadisticas,
        "estrellas": estrellas,
        "puntaje_sin_tope": round(puntaje_bruto, 2),
        "nivel": nivel,
    }


def preprocesar_imagen_224(imagen_bytes: bytes) -> np.ndarray:
    """Prepara una imagen (224x224 RGB normalizada [-1, 1]) para Teachable Machine."""
    imagen = Image.open(io.BytesIO(imagen_bytes))
    imagen = ImageOps.exif_transpose(imagen).convert("RGB")
    imagen = ImageOps.fit(imagen, (224, 224), Image.Resampling.LANCZOS)
    datos = np.asarray(imagen, dtype=np.float32) / 127.5 - 1.0
    return np.expand_dims(datos, axis=0)


def decodificar_imagen_request() -> bytes:
    """Obtiene los bytes de imagen desde multipart/form-data o JSON base64."""
    if "imagen" in request.files:
        archivo = request.files["imagen"]
        contenido = archivo.read()
        if not contenido:
            raise ValueError("El archivo de imagen está vacío.")
        return contenido

    payload = request.get_json(silent=True) or {}
    imagen_b64 = payload.get("imagen_base64", "")
    if not imagen_b64:
        raise ValueError("No se recibió ninguna imagen para analizar.")
    if "," in imagen_b64:
        imagen_b64 = imagen_b64.split(",", 1)[1]
    try:
        return base64.b64decode(imagen_b64)
    except Exception as exc:
        raise ValueError("El formato base64 de la imagen no es válido.") from exc


def construir_instruccion_entrenador(
    valoracion: dict[str, Any] | None,
    tecnica: dict[str, Any] | None,
) -> str:
    """Construye el prompt del sistema para Gemini integrando el contexto del jugador."""
    bloques = [
        "Eres FootVision AI, un balón de fútbol mascota y entrenador profesional amigable.",
        "Responde siempre en español claro, motivador, práctico y conciso (ideal para leer en celular).",
        "Da consejos concretos de técnica, táctica, físico y hábitos de entrenamiento.",
    ]

    if valoracion:
        stats_txt = ", ".join(f"{k}: {v}" for k, v in valoracion["estadisticas"].items())
        bloques.append(
            f"Datos de valoración del jugador -> Posición: {valoracion['posicion']}, "
            f"Valoración: {valoracion['estrellas']}/10 estrellas ({valoracion['nivel']}), "
            f"Estadísticas: {stats_txt}."
        )
    else:
        bloques.append(
            "El jugador aún no ha ingresado su valoración numérica de carrera. "
            "Puedes orientarlo de forma general o preguntarle su posición si hace falta."
        )

    if tecnica:
        bloques.append(
            f"Último análisis de técnica con cámara/foto -> Clase: {tecnica['clase']} "
            f"(correlacionada con {tecnica['posicion']}), Confianza: {tecnica['confianza']}%. "
            f"Feedback previo: {tecnica['mensaje']}"
        )
    else:
        bloques.append("El jugador aún no ha realizado un análisis de técnica válido con cámara o foto.")

    bloques.append(
        "Si existen datos de valoración o técnica, úsalos activamente para personalizar tus consejos. "
        "Si no existen, funciona con total normalidad como entrenador general de fútbol."
    )
    return "\n".join(bloques)


def respuesta_local_entrenador(
    mensaje_usuario: str,
    valoracion: dict[str, Any] | None,
    tecnica: dict[str, Any] | None,
) -> str:
    """Respaldo local cuando GEMINI_API_KEY no está configurada o falla la conexión."""
    texto = mensaje_usuario.lower()
    partes: list[str] = []

    if valoracion:
        partes.append(
            f"Tomando en cuenta tu perfil de **{valoracion['posicion']}** "
            f"({valoracion['estrellas']} ⭐ - {valoracion['nivel']}):"
        )
    if tecnica:
        partes.append(
            f"Respecto a tu técnica detectada de **{tecnica['clase']}** "
            f"({tecnica['confianza']}% de confianza):"
        )

    if any(p in texto for p in ("patear", "tiro", "gol", "defin", "delantero", "potencia")):
        partes.append(
            "• Coloca el pie de apoyo a la altura del balón apuntando al objetivo.\n"
            "• Inclina ligeramente el torso hacia adelante para evitar que el balón se eleve de más.\n"
            "• Practica series de 20 remates tras control orientado a un toque."
        )
    elif any(p in texto for p in ("ataj", "arquero", "portero", "mano", "reflejo")):
        partes.append(
            "• Mantén postura activa (rodillas semiflexionadas, peso en la punta de los pies).\n"
            "• Ataca el balón hacia adelante al blocar para achicar ángulos.\n"
            "• Entrena coordinación mano-ojo con lanzamientos cortos a media altura."
        )
    elif any(p in texto for p in ("barrid", "defens", "entrada", "marca", "despej")):
        partes.append(
            "• Temporiza la carrera del rival antes de lanzarte al suelo; la barrida es último recurso.\n"
            "• Entra con la pierna más cercana al balón y el pie firme para despejar limpio.\n"
            "• Trabaja cambios de dirección cortos y perfilación lateral."
        )
    elif any(p in texto for p in ("fisico", "resistencia", "velocidad", "entren", "mejorar")):
        partes.append(
            "• Combina sprints cortos de 10-25 metros con recuperaciones activas.\n"
            "• Dedica 15 minutos diarios a control de balón con ambas piernas.\n"
            "• Cuida la hidratación, el calentamiento articular y el descanso post-partido."
        )
    else:
        partes.append(
            "• Define un objetivo semanal claro (pase, definición, posicionamiento o reflejos).\n"
            "• Graba o analiza tus gestos clave en la opción de Cámara para revisar tu postura.\n"
            "• Cuéntame en qué posición juegas o qué jugada quieres mejorar y armamos una rutina."
        )

    return "\n\n".join(partes)


def consultar_gemini(
    mensaje_usuario: str,
    historial: list[dict[str, str]],
    valoracion: dict[str, Any] | None,
    tecnica: dict[str, Any] | None,
) -> tuple[str, str]:
    """Envía la consulta a Gemini API si hay clave válida, o usa respaldo local."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "tu_api_key_de_gemini_aqui" or genai is None:
        return respuesta_local_entrenador(mensaje_usuario, valoracion, tecnica), "local"

    try:
        cliente = genai.Client(api_key=api_key)
        instruccion = construir_instruccion_entrenador(valoracion, tecnica)

        contenidos: list[Any] = []
        for turno in historial[-10:]:
            rol = "model" if turno.get("rol") == "assistant" else "user"
            contenidos.append(
                genai_types.Content(
                    role=rol,
                    parts=[genai_types.Part.from_text(text=turno.get("texto", ""))],
                )
            )
        contenidos.append(
            genai_types.Content(
                role="user",
                parts=[genai_types.Part.from_text(text=mensaje_usuario)],
            )
        )

        respuesta = cliente.models.generate_content(
            model=GEMINI_MODEL,
            contents=contenidos,
            config=genai_types.GenerateContentConfig(
                system_instruction=instruccion,
                temperature=0.7,
                max_output_tokens=600,
            ),
        )
        texto = (respuesta.text or "").strip()
        if not texto:
            raise ValueError("Respuesta vacía de Gemini.")
        return texto, "gemini"
    except Exception:
        return respuesta_local_entrenador(mensaje_usuario, valoracion, tecnica), "local_respaldo"


@app.get("/")
def inicio():
    """Renderiza la aplicación principal de FootVision AI."""
    return render_template("index.html")


@app.get("/api/estado")
def obtener_estado():
    """Devuelve el estado de sesión y si GEMINI_API_KEY está configurada."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_activa = bool(api_key and api_key != "tu_api_key_de_gemini_aqui" and genai is not None)
    return jsonify(
        {
            "gemini_configurada": gemini_activa,
            "modelo_gemini": GEMINI_MODEL,
            "umbral_confianza": UMBRAL_CONFIANZA,
            "etiquetas": ETIQUETAS_TECNICA,
            "ultima_valoracion": session.get("ultima_valoracion"),
            "ultima_tecnica": session.get("ultima_tecnica"),
        }
    )


@app.post("/api/valoracion")
def api_valoracion():
    """Calcula la valoración numérica de carrera según la posición del jugador."""
    datos = request.get_json(silent=True) or {}
    posicion = datos.get("posicion", "")
    try:
        resultado = calcular_valoracion_posicion(posicion, datos)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    session["ultima_valoracion"] = resultado
    return jsonify({"ok": True, "valoracion": resultado})


@app.post("/api/clasificar")
def api_clasificar():
    """Clasifica una imagen de técnica futbolística con keras_model.h5."""
    try:
        imagen_bytes = decodificar_imagen_request()
        tensor = preprocesar_imagen_224(imagen_bytes)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception:
        return jsonify({"ok": False, "error": "No se pudo leer la imagen enviada."}), 400

    predicciones = predecir_tecnica(tensor)
    indice = int(np.argmax(predicciones))
    clase = ETIQUETAS_TECNICA[indice] if indice < len(ETIQUETAS_TECNICA) else f"Clase {indice}"
    confianza = round(float(predicciones[indice]) * 100.0, 2)

    detalle_clase = MENSAJES_TECNICA.get(
        clase,
        {
            "posicion": "Jugador de campo",
            "mensaje": "Técnica analizada correctamente. Sigue entrenando con constancia.",
        },
    )

    desglose = [
        {
            "clase": ETIQUETAS_TECNICA[i] if i < len(ETIQUETAS_TECNICA) else f"Clase {i}",
            "confianza": round(float(prob) * 100.0, 2),
        }
        for i, prob in enumerate(predicciones)
    ]

    confianza_suficiente = confianza >= UMBRAL_CONFIANZA

    resultado = {
        "ok": True,
        "confianza_suficiente": confianza_suficiente,
        "umbral": UMBRAL_CONFIANZA,
        "clase": clase,
        "confianza": confianza,
        "posicion": detalle_clase["posicion"],
        "mensaje": (
            detalle_clase["mensaje"]
            if confianza_suficiente
            else (
                f"La confianza fue de {confianza}% (menor al 70 %). "
                "Por favor, toma o sube otra foto más clara, con buena iluminación y donde se vea mejor tu postura."
            )
        ),
        "desglose": desglose,
    }

    if confianza_suficiente:
        session["ultima_tecnica"] = {
            "clase": clase,
            "confianza": confianza,
            "posicion": detalle_clase["posicion"],
            "mensaje": detalle_clase["mensaje"],
        }

    return jsonify(resultado)


@app.post("/api/chat")
def api_chat():
    """Procesa un mensaje del usuario en el chat entrenador IA."""
    datos = request.get_json(silent=True) or {}
    mensaje = (datos.get("mensaje") or "").strip()
    if not mensaje:
        return jsonify({"ok": False, "error": "Escribe un mensaje para el entrenador."}), 400

    historial: list[dict[str, str]] = session.get("chat_history", [])
    valoracion = session.get("ultima_valoracion")
    tecnica = session.get("ultima_tecnica")

    respuesta, modo = consultar_gemini(mensaje, historial, valoracion, tecnica)

    historial.append({"rol": "user", "texto": mensaje})
    historial.append({"rol": "assistant", "texto": respuesta})
    session["chat_history"] = historial[-16:]

    return jsonify(
        {
            "ok": True,
            "respuesta": respuesta,
            "modo": modo,
            "tiene_contexto": bool(valoracion or tecnica),
            "ultima_valoracion": valoracion,
            "ultima_tecnica": tecnica,
        }
    )


@app.post("/api/salir")
def api_salir():
    """Limpia la sesión activa cuando el usuario selecciona Salir."""
    session.clear()
    return jsonify(
        {
            "ok": True,
            "mensaje": "Gracias por usar FootVision AI. ¡Nos vemos en la cancha, crack!",
        }
    )


if __name__ == "__main__":
    puerto = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=puerto, debug=False, use_reloader=False)
