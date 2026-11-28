"""Asistente del curso: rutas HTTP. La API vive en /api y el frontend se sirve como archivos estáticos."""
import json
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from . import asistente
from .esquemas import PeticionChat, RespuestaChat

app = FastAPI(title="Asistente del Curso de Google Cloud")
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def registrar(severidad: str, **datos) -> None:
    # Una línea JSON por evento: Cloud Logging la interpreta como registro estructurado.
    # No se registra el texto del estudiante (privacidad).
    print(json.dumps({"severity": severidad, **datos}, ensure_ascii=False), flush=True)


@app.get("/api/salud")
def salud() -> dict:
    return {"estado": "ok"}


@app.post("/api/chat", response_model=RespuestaChat)
def chat(peticion: PeticionChat) -> dict:
    inicio = time.perf_counter()
    try:
        resultado = asistente.responder(peticion.mensaje, peticion.historial)
    except Exception as error:  # el detalle queda en los registros, nunca en la respuesta
        registrar("ERROR", evento="chat_fallido", error=repr(error))
        raise HTTPException(status_code=502, detail="El asistente no está disponible. Intenta de nuevo.")
    ms = round((time.perf_counter() - inicio) * 1000)
    registrar("INFO", evento="chat", tipo=resultado["tipo"], fuentes=len(resultado["fuentes"]),
              mensajes_previos=len(peticion.historial), ms=ms)
    return {**resultado, "ms": ms}


# Al final: todo lo que no es /api/... lo atiende el frontend (index.html, estilos.css, app.js)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
