// Chat del asistente. La conversación vive solo en memoria (se pierde al recargar): no se guarda en ningún lado.
const formulario = document.getElementById("formulario");
const salida = document.getElementById("salida");
const bienvenida = document.getElementById("bienvenida");
const boton = document.getElementById("enviar");
const nueva = document.getElementById("nueva");
const campo = document.getElementById("mensaje");
const desplazable = document.getElementById("desplazable");
const SIN_INFORMACION = "No encuentro esa información en el material del curso.";
const MAX_HISTORIAL = 6;  // el backend acepta hasta 10; con 3 turnos basta para los seguimientos
const SVG = "http://www.w3.org/2000/svg";
let historial = [];

// Mensaje de validación en español (por defecto el navegador lo muestra en su idioma)
campo.addEventListener("invalid", () => campo.setCustomValidity("Escribe un mensaje (máximo 500 caracteres)."));
campo.addEventListener("input", () => campo.setCustomValidity(""));

// Las preguntas de ejemplo se envían con un clic
for (const sugerencia of document.querySelectorAll(".sugerencia")) {
  sugerencia.addEventListener("click", () => {
    campo.value = sugerencia.dataset.pregunta;
    campo.setCustomValidity("");  // limpia un aviso de validación previo
    formulario.requestSubmit();
  });
}

// "Nueva conversación": borra lo que recuerda el asistente y vuelve a la bienvenida
nueva.addEventListener("click", () => {
  historial = [];
  for (const fila of salida.querySelectorAll(".mensaje")) fila.remove();
  bienvenida.hidden = false; nueva.hidden = true;
  campo.value = ""; campo.focus();
});

// Agrega texto con **negritas**, *cursivas* y `código` sin usar innerHTML (evita inyectar HTML)
function agregarEnLinea(destino, texto) {
  for (const parte of texto.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/)) {
    if (!parte) continue;
    let nodo;
    if (parte.startsWith("**") && parte.endsWith("**")) { nodo = document.createElement("strong"); nodo.textContent = parte.slice(2, -2); }
    else if (parte.length > 2 && parte.startsWith("*") && parte.endsWith("*")) { nodo = document.createElement("em"); nodo.textContent = parte.slice(1, -1); }
    else if (parte.startsWith("`") && parte.endsWith("`")) { nodo = document.createElement("code"); nodo.textContent = parte.slice(1, -1); }
    else { nodo = document.createTextNode(parte); }
    destino.appendChild(nodo);
  }
}

// Viñetas ("- " o "* ") como lista y el resto como párrafos. La línea final de citas
// ("[Módulo ...]") se omite cuando hay fuentes, porque se muestran como píldoras.
function mostrarTexto(caja, texto, hayFuentes) {
  let lista = null;
  for (const linea of texto.split("\n")) {
    if (hayFuentes && /^\s*\[.*M[oó]dulo.*\]\s*$/.test(linea)) continue;
    const vineta = linea.match(/^\s*[*-]\s+(.*)$/);
    if (vineta) {
      if (!lista) { lista = document.createElement("ul"); caja.appendChild(lista); }
      const item = document.createElement("li"); agregarEnLinea(item, vineta[1]); lista.appendChild(item);
    } else if (linea.trim()) {
      lista = null;
      const parrafo = document.createElement("p"); agregarEnLinea(parrafo, linea.trim()); caja.appendChild(parrafo);
    }
  }
}

function iconoNube() {
  const svg = document.createElementNS(SVG, "svg");
  for (const [k, v] of Object.entries({ width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "#fff", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" })) svg.setAttribute(k, v);
  const ruta = document.createElementNS(SVG, "path");
  ruta.setAttribute("d", "M7 18a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 8.5a4 4 0 0 1-.5 9.5H7z");
  svg.appendChild(ruta);
  return svg;
}

function nuevoMensaje(rol) {
  const fila = document.createElement("div"); fila.className = "mensaje " + rol;
  if (rol === "asistente") { const avatar = document.createElement("div"); avatar.className = "avatar"; avatar.appendChild(iconoNube()); fila.appendChild(avatar); }
  const burbuja = document.createElement("div"); burbuja.className = "burbuja"; fila.appendChild(burbuja);
  salida.appendChild(fila); desplazable.scrollTop = desplazable.scrollHeight;
  return { fila, burbuja };
}

function indicadorCarga(burbuja) {
  const puntos = document.createElement("span"); puntos.className = "escribiendo";
  for (let i = 0; i < 3; i++) puntos.appendChild(document.createElement("i"));
  const estado = document.createElement("span"); estado.className = "estado"; estado.textContent = "Buscando en el material...";
  burbuja.replaceChildren(puntos, estado);
}

function pildoraFuente(titulo) {
  const pildora = document.createElement("span"); pildora.className = "fuente"; pildora.title = titulo;
  const partes = titulo.split(" > ");
  const modulo = document.createElement("b"); modulo.textContent = partes[0];
  pildora.appendChild(modulo);
  if (partes.length > 1) pildora.appendChild(document.createTextNode(" · " + partes[partes.length - 1].replace(/^[\d.]+\s*/, "")));
  return pildora;
}

function mostrarRespuesta(burbuja, datos) {
  const caja = document.createElement("div"); caja.className = "respuesta"; burbuja.replaceChildren(caja);
  if (datos.tipo === "sin_informacion") { caja.classList.add("sin-info"); caja.textContent = datos.respuesta || SIN_INFORMACION; return; }
  mostrarTexto(caja, datos.respuesta, datos.fuentes.length > 0);
  if (!datos.fuentes.length) return;  // conversación (saludo, gracias...): sin fuentes
  const fuentes = document.createElement("div"); fuentes.className = "fuentes";
  const titulo = document.createElement("span"); titulo.className = "fuentes-titulo"; titulo.textContent = "Fuentes:";
  fuentes.appendChild(titulo);
  for (const f of datos.fuentes) fuentes.appendChild(pildoraFuente(f));
  const tiempo = document.createElement("span"); tiempo.className = "tiempo"; tiempo.textContent = (datos.ms / 1000).toFixed(1) + " s";
  fuentes.appendChild(tiempo);
  burbuja.appendChild(fuentes);
}

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const mensaje = campo.value.trim();
  if (!mensaje) return;
  bienvenida.hidden = true; nueva.hidden = false;
  nuevoMensaje("usuario").burbuja.textContent = mensaje;
  campo.value = ""; boton.disabled = true;

  const { fila, burbuja } = nuevoMensaje("asistente");
  indicadorCarga(burbuja);
  try {
    const r = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensaje, historial: historial.slice(-MAX_HISTORIAL) }),
    });
    const datos = await r.json();
    if (!r.ok) {
      fila.classList.add("error");
      burbuja.textContent = r.status === 422 ? "Escribe un mensaje de máximo 500 caracteres." : (datos.detail || "Ocurrió un error. Intenta de nuevo.");
      return;
    }
    mostrarRespuesta(burbuja, datos);
    // Solo se recuerdan los turnos que salieron bien
    historial.push({ rol: "usuario", texto: mensaje }, { rol: "asistente", texto: datos.respuesta.slice(0, 4000) });
  } catch (e) {
    fila.classList.add("error");
    burbuja.textContent = "No se pudo conectar con el asistente. Intenta de nuevo.";
  } finally {
    boton.disabled = false; campo.focus();
    desplazable.scrollTop = desplazable.scrollHeight;
  }
});
