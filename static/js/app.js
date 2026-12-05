(() => {
  const estadoApp = {
    geminiConfigurada: false,
    posicionActual: "delantero",
    ultimaValoracion: null,
    ultimaTecnica: null,
    webcamStream: null,
    facingMode: "environment",
  };

  const CAMPOS_POSICION = {
    delantero: [
      { name: "goles_anotados", label: "Goles anotados", placeholder: "Ej. 85" },
      { name: "tiros_realizados", label: "Tiros realizados", placeholder: "Ej. 240" },
      { name: "tiros_a_puerta", label: "Tiros a puerta", placeholder: "Ej. 140" },
      { name: "asistencias", label: "Asistencias", placeholder: "Ej. 45" },
    ],
    arquero: [
      { name: "atajadas", label: "Atajadas", placeholder: "Ej. 190" },
      { name: "asistencias", label: "Asistencias", placeholder: "Ej. 8" },
      { name: "recuperaciones", label: "Recuperaciones", placeholder: "Ej. 450" },
    ],
    defensa: [
      { name: "entradas", label: "Entradas realizadas", placeholder: "Ej. 320" },
      { name: "duelos_ganados", label: "Duelos ganados", placeholder: "Ej. 280" },
      { name: "despejes", label: "Despejes", placeholder: "Ej. 260" },
    ],
  };

  const MENSAJES_MASCOTA = {
    menu:
      "¡Hola, crack! Soy <strong>FootVision AI</strong>. Puedo valorar tu carrera futbolística, " +
      "analizar tu técnica con la cámara o una foto y darte consejos personalizados en el chat. " +
      "¿Qué quieres hacer hoy?",
    rating:
      "Elige tu posición (Delantero, Arquero o Defensa) e ingresa tus estadísticas de carrera para darte tu calificación sobre 10 estrellas.",
    camera:
      "¡Hora de verte en acción! Abre tu cámara o sube una foto pateando, atajando o barriendo. Si la confianza es menor al 70 %, te pediré otra toma.",
    chat:
      "¡Bienvenido al vestuario! Pregúntame lo que necesites para mejorar en la cancha. Tomaré en cuenta tus datos si ya los registraste.",
    exit:
      "¡Gran entrenamiento hoy! Cerré tu sesión por seguridad. Cuando quieras volver a entrenar, aquí estaré.",
  };

  const vistas = {
    menu: document.getElementById("view-menu"),
    rating: document.getElementById("view-rating"),
    camera: document.getElementById("view-camera"),
    chat: document.getElementById("view-chat"),
    exit: document.getElementById("view-exit"),
  };

  const loadingScreen = document.getElementById("loading-screen");
  const mascotText = document.getElementById("mascot-text");
  const contextBadges = document.getElementById("context-badges");
  const geminiBadge = document.getElementById("gemini-badge");

  const ratingFields = document.getElementById("rating-fields");
  const ratingForm = document.getElementById("rating-form");
  const ratingResult = document.getElementById("rating-result");

  const btnOpenWebcam = document.getElementById("btn-open-webcam");
  const btnCapturePhoto = document.getElementById("btn-capture-photo");
  const btnSwitchCam = document.getElementById("btn-switch-cam");
  const btnCloseWebcam = document.getElementById("btn-close-webcam");
  const inputMobileCamera = document.getElementById("input-mobile-camera");
  const inputUploadPhoto = document.getElementById("input-upload-photo");
  const webcamWrapper = document.getElementById("webcam-wrapper");
  const webcamVideo = document.getElementById("webcam-video");
  const captureCanvas = document.getElementById("capture-canvas");
  const photoPreviewBox = document.getElementById("photo-preview-box");
  const photoPreviewImg = document.getElementById("photo-preview-img");
  const cameraLoading = document.getElementById("camera-loading");
  const cameraResult = document.getElementById("camera-result");

  const chatContextBanner = document.getElementById("chat-context-banner");
  const chatMessages = document.getElementById("chat-messages");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const chatSendBtn = document.getElementById("chat-send-btn");

  const btnExit = document.getElementById("btn-exit");
  const btnRestart = document.getElementById("btn-restart");
  const exitMessage = document.getElementById("exit-message");

  function escaparHtml(texto) {
    const div = document.createElement("div");
    div.textContent = texto ?? "";
    return div.innerHTML;
  }

  function actualizarInsigniasContexto() {
    const badges = [];
    if (estadoApp.ultimaValoracion) {
      const v = estadoApp.ultimaValoracion;
      badges.push(
        `<span class="ctx-badge">⭐ ${escaparHtml(v.posicion)}: ${v.estrellas}/10</span>`
      );
    }
    if (estadoApp.ultimaTecnica) {
      const t = estadoApp.ultimaTecnica;
      badges.push(
        `<span class="ctx-badge">📸 ${escaparHtml(t.clase)}: ${t.confianza}%</span>`
      );
    }

    if (badges.length > 0) {
      contextBadges.innerHTML = badges.join("");
      contextBadges.classList.remove("hidden");
    } else {
      contextBadges.innerHTML = "";
      contextBadges.classList.add("hidden");
    }

    actualizarBannerChat();
  }

  function actualizarBannerChat() {
    const partes = [];
    if (estadoApp.ultimaValoracion) {
      partes.push(
        `Valoración: ${estadoApp.ultimaValoracion.posicion} (${estadoApp.ultimaValoracion.estrellas} ⭐)`
      );
    }
    if (estadoApp.ultimaTecnica) {
      partes.push(
        `Técnica: ${estadoApp.ultimaTecnica.clase} (${estadoApp.ultimaTecnica.confianza}%)`
      );
    }

    const motor = estadoApp.geminiConfigurada
      ? "Gemini AI activo"
      : "Modo local (configura GEMINI_API_KEY en .env para Gemini)";

    if (partes.length > 0) {
      chatContextBanner.innerHTML = `<strong>Contexto cargado:</strong> ${escaparHtml(
        partes.join(" • ")
      )}<br><small>${escaparHtml(motor)}</small>`;
    } else {
      chatContextBanner.innerHTML =
        `<strong>Modo independiente:</strong> Aún no registraste estadísticas ni técnica, pero puedes pedir consejos de fútbol libremente.<br><small>${escaparHtml(
          motor
        )}</small>`;
    }
  }

  function detenerWebcam() {
    if (estadoApp.webcamStream) {
      estadoApp.webcamStream.getTracks().forEach((track) => track.stop());
      estadoApp.webcamStream = null;
    }
    webcamVideo.srcObject = null;
    webcamWrapper.classList.add("hidden");
  }

  function mostrarVista(nombre) {
    if (nombre !== "camera") {
      detenerWebcam();
    }
    Object.entries(vistas).forEach(([clave, elemento]) => {
      elemento.classList.toggle("hidden", clave !== nombre);
    });
    mascotText.innerHTML = MENSAJES_MASCOTA[nombre] || MENSAJES_MASCOTA.menu;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function renderizarCamposPosicion(posicion) {
    estadoApp.posicionActual = posicion;
    const campos = CAMPOS_POSICION[posicion] || [];
    ratingFields.innerHTML = campos
      .map(
        (c) => `
        <div class="field-group">
          <label for="field-${c.name}">${c.label}</label>
          <input
            id="field-${c.name}"
            name="${c.name}"
            type="number"
            min="0"
            step="1"
            inputmode="numeric"
            placeholder="${c.placeholder}"
            required
          />
        </div>`
      )
      .join("");
  }

  async function inicializarEstado() {
    const inicioTs = Date.now();
    try {
      const resp = await fetch("/api/estado");
      const data = await resp.json();
      estadoApp.geminiConfigurada = Boolean(data.gemini_configurada);
      estadoApp.ultimaValoracion = data.ultima_valoracion || null;
      estadoApp.ultimaTecnica = data.ultima_tecnica || null;

      geminiBadge.textContent = estadoApp.geminiConfigurada
        ? "Gemini AI conectado"
        : "Modo Local / IA";
      actualizarInsigniasContexto();
    } catch {
      geminiBadge.textContent = "Conectado";
    } finally {
      const transcurrido = Date.now() - inicioTs;
      const esperaRestante = Math.max(0, 1150 - transcurrido);
      setTimeout(() => {
        loadingScreen.classList.add("fade-out");
      }, esperaRestante);
    }
  }

  // Navegación principal
  document.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => mostrarVista(btn.dataset.nav));
  });

  document.querySelectorAll("[data-back]").forEach((btn) => {
    btn.addEventListener("click", () => mostrarVista(btn.dataset.back));
  });

  // Pestañas de posición
  document.querySelectorAll(".pos-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".pos-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      ratingResult.classList.add("hidden");
      renderizarCamposPosicion(tab.dataset.pos);
    });
  });

  // Envío de valoración numérica
  ratingForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData(ratingForm);
    const payload = { posicion: estadoApp.posicionActual };
    formData.forEach((valor, clave) => {
      payload[clave] = valor;
    });

    try {
      const resp = await fetch("/api/valoracion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || "No se pudo calcular la valoración.");
      }

      const v = data.valoracion;
      estadoApp.ultimaValoracion = v;
      actualizarInsigniasContexto();

      const statsHtml = Object.entries(v.estadisticas)
        .map(
          ([k, val]) => `
          <div class="stat-chip">
            <small>${escaparHtml(k)}</small>
            <strong>${val}</strong>
          </div>`
        )
        .join("");

      ratingResult.className = "result-box";
      ratingResult.innerHTML = `
        <div class="result-title">⭐ ${v.estrellas} / 10 estrellas</div>
        <p><strong>Posición:</strong> ${escaparHtml(v.posicion)} • <strong>${escaparHtml(v.nivel)}</strong></p>
        <div class="stats-summary">${statsHtml}</div>
        <button type="button" class="btn-primary btn-lg" id="btn-rating-to-chat">
          💬 Pedir consejos al Chat IA con mis datos
        </button>
      `;
      ratingResult.classList.remove("hidden");

      mascotText.innerHTML = `¡Genial! Tu valoración como <strong>${escaparHtml(
        v.posicion
      )}</strong> es de <strong>${v.estrellas} ⭐</strong>. Puedes preguntarme cómo mejorarla en el Chat o volver al menú.`;

      document.getElementById("btn-rating-to-chat").addEventListener("click", () => {
        mostrarVista("chat");
      });
    } catch (err) {
      ratingResult.className = "result-box result-box--warn";
      ratingResult.innerHTML = `<p>⚠️ ${escaparHtml(err.message)}</p>`;
      ratingResult.classList.remove("hidden");
    }
  });

  // =========================================
  // CÁMARA Y SUBIDA DE FOTO
  // =========================================
  async function iniciarWebcam() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      cameraResult.className = "result-box result-box--warn";
      cameraResult.innerHTML =
        "<p>⚠️ Tu navegador no permite abrir la webcam en vivo en este enlace. Usa el botón <strong>📱 Cámara del Celular</strong> o <strong>🖼️ Subir Foto</strong>.</p>";
      cameraResult.classList.remove("hidden");
      return;
    }

    detenerWebcam();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: estadoApp.facingMode },
        audio: false,
      });
      estadoApp.webcamStream = stream;
      webcamVideo.srcObject = stream;
      webcamWrapper.classList.remove("hidden");
      cameraResult.classList.add("hidden");
    } catch {
      cameraResult.className = "result-box result-box--warn";
      cameraResult.innerHTML =
        "<p>⚠️ No se pudo acceder a la webcam (revisa permisos o usa HTTPS/localhost). En celular puedes usar directamente el botón <strong>📱 Cámara del Celular</strong>.</p>";
      cameraResult.classList.remove("hidden");
    }
  }

  btnOpenWebcam.addEventListener("click", iniciarWebcam);

  btnSwitchCam.addEventListener("click", () => {
    estadoApp.facingMode =
      estadoApp.facingMode === "environment" ? "user" : "environment";
    iniciarWebcam();
  });

  btnCloseWebcam.addEventListener("click", detenerWebcam);

  function mostrarResultadoTecnica(data) {
    const suficiente = Boolean(data.confianza_suficiente);
    const claseEsc = escaparHtml(data.clase);
    const posEsc = escaparHtml(data.posicion);
    const msgEsc = escaparHtml(data.mensaje);

    const desgloseHtml = (data.desglose || [])
      .map(
        (d) =>
          `<div class="stat-chip"><small>${escaparHtml(d.clase)}</small><strong>${d.confianza}%</strong></div>`
      )
      .join("");

    if (!suficiente) {
      cameraResult.className = "result-box result-box--warn";
      cameraResult.innerHTML = `
        <div class="result-title">⚠️ Confianza insuficiente (${data.confianza}%)</div>
        <p><strong>Lectura preliminar:</strong> ${claseEsc}</p>
        <div class="confidence-bar-bg">
          <div class="confidence-bar-fill confidence-bar-fill--warn" style="width: ${Math.min(
            data.confianza,
            100
          )}%"></div>
        </div>
        <p>${msgEsc}</p>
        <div class="stats-summary">${desgloseHtml}</div>
        <button type="button" class="btn-primary btn-lg" id="btn-retry-photo">
          🔄 Tomar o subir otra foto
        </button>
      `;
      mascotText.innerHTML =
        `Obtuve <strong>${data.confianza}%</strong> de confianza (menos del 70 %). ` +
        `Por favor, intenta con otra foto más clara para darte un análisis seguro.`;
    } else {
      estadoApp.ultimaTecnica = {
        clase: data.clase,
        confianza: data.confianza,
        posicion: data.posicion,
        mensaje: data.mensaje,
      };
      actualizarInsigniasContexto();

      cameraResult.className = "result-box";
      cameraResult.innerHTML = `
        <div class="result-title">✅ ${claseEsc} (${data.confianza}%)</div>
        <p><strong>Posición asociada:</strong> ${posEsc}</p>
        <div class="confidence-bar-bg">
          <div class="confidence-bar-fill" style="width: ${Math.min(
            data.confianza,
            100
          )}%"></div>
        </div>
        <p>${msgEsc}</p>
        <div class="stats-summary">${desgloseHtml}</div>
        <button type="button" class="btn-primary btn-lg" id="btn-tech-to-chat">
          💬 Mejorar esta técnica en el Chat IA
        </button>
      `;
      mascotText.innerHTML =
        `¡Detecté <strong>${claseEsc}</strong> con <strong>${data.confianza}%</strong> de confianza ` +
        `(perfil <strong>${posEsc}</strong>)!`;
    }

    cameraResult.classList.remove("hidden");

    const retryBtn = document.getElementById("btn-retry-photo");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => {
        cameraResult.classList.add("hidden");
        photoPreviewBox.classList.add("hidden");
        window.scrollTo({ top: 120, behavior: "smooth" });
      });
    }

    const toChatBtn = document.getElementById("btn-tech-to-chat");
    if (toChatBtn) {
      toChatBtn.addEventListener("click", () => mostrarVista("chat"));
    }
  }

  async function analizarImagenArchivo(archivo) {
    if (!archivo) return;
    detenerWebcam();

    const lector = new FileReader();
    lector.onload = (ev) => {
      photoPreviewImg.src = ev.target.result;
      photoPreviewBox.classList.remove("hidden");
    };
    lector.readAsDataURL(archivo);

    cameraLoading.classList.remove("hidden");
    cameraResult.classList.add("hidden");

    try {
      const formData = new FormData();
      formData.append("imagen", archivo);
      const resp = await fetch("/api/clasificar", {
        method: "POST",
        body: formData,
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || "Error al clasificar la imagen.");
      }
      mostrarResultadoTecnica(data);
    } catch (err) {
      cameraResult.className = "result-box result-box--warn";
      cameraResult.innerHTML = `<p>⚠️ ${escaparHtml(err.message)}</p>`;
      cameraResult.classList.remove("hidden");
    } finally {
      cameraLoading.classList.add("hidden");
    }
  }

  btnCapturePhoto.addEventListener("click", async () => {
    if (!webcamVideo.videoWidth || !webcamVideo.videoHeight) return;

    captureCanvas.width = webcamVideo.videoWidth;
    captureCanvas.height = webcamVideo.videoHeight;
    const ctx = captureCanvas.getContext("2d");
    ctx.drawImage(webcamVideo, 0, 0);

    const dataUrl = captureCanvas.toDataURL("image/jpeg", 0.92);
    photoPreviewImg.src = dataUrl;
    photoPreviewBox.classList.remove("hidden");
    detenerWebcam();

    cameraLoading.classList.remove("hidden");
    cameraResult.classList.add("hidden");

    try {
      const resp = await fetch("/api/clasificar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ imagen_base64: dataUrl }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || "Error al clasificar la captura.");
      }
      mostrarResultadoTecnica(data);
    } catch (err) {
      cameraResult.className = "result-box result-box--warn";
      cameraResult.innerHTML = `<p>⚠️ ${escaparHtml(err.message)}</p>`;
      cameraResult.classList.remove("hidden");
    } finally {
      cameraLoading.classList.add("hidden");
    }
  });

  inputMobileCamera.addEventListener("change", (e) => {
    const file = e.target.files[0];
    analizarImagenArchivo(file);
    e.target.value = "";
  });

  inputUploadPhoto.addEventListener("change", (e) => {
    const file = e.target.files[0];
    analizarImagenArchivo(file);
    e.target.value = "";
  });

  // =========================================
  // CHAT GENERATIVO IA
  // =========================================
  function agregarMensajeChat(texto, tipo) {
    const div = document.createElement("div");
    div.className = `chat-msg chat-msg--${tipo}`;
    div.textContent = texto;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  async function enviarMensajeChat(mensaje) {
    agregarMensajeChat(mensaje, "user");
    chatInput.value = "";
    chatSendBtn.disabled = true;
    chatSendBtn.textContent = "...";

    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        throw new Error(data.error || "No se pudo obtener respuesta del entrenador.");
      }
      agregarMensajeChat(data.respuesta, "bot");
    } catch (err) {
      agregarMensajeChat(`⚠️ ${err.message}`, "bot");
    } finally {
      chatSendBtn.disabled = false;
      chatSendBtn.textContent = "Enviar";
    }
  }

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const texto = chatInput.value.trim();
    if (texto) enviarMensajeChat(texto);
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => {
      enviarMensajeChat(chip.dataset.prompt);
    });
  });

  // =========================================
  // OPCIÓN 4: SALIR Y REINICIAR
  // =========================================
  btnExit.addEventListener("click", async () => {
    detenerWebcam();
    try {
      const resp = await fetch("/api/salir", { method: "POST" });
      const data = await resp.json();
      if (data.mensaje) {
        exitMessage.textContent = data.mensaje;
      }
    } catch {
      // Continuar con el cierre visual aunque falle la red
    }
    estadoApp.ultimaValoracion = null;
    estadoApp.ultimaTecnica = null;
    actualizarInsigniasContexto();
    mostrarVista("exit");
    window.close();
  });

  btnRestart.addEventListener("click", () => {
    ratingForm.reset();
    ratingResult.classList.add("hidden");
    cameraResult.classList.add("hidden");
    photoPreviewBox.classList.add("hidden");
    chatMessages.innerHTML =
      '<div class="chat-msg chat-msg--bot">¡Hola de nuevo! Soy tu entrenador FootVision AI. ¿En qué trabajamos hoy?</div>';
    mostrarVista("menu");
  });

  // Inicialización
  renderizarCamposPosicion("delantero");
  inicializarEstado();
})();
