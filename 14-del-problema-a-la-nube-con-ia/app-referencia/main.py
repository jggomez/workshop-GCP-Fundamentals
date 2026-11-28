"""Asistente del curso: API y página de chat."""
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

import rag

app = FastAPI(title="Asistente del curso de Google Cloud")
PAGINA = (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


class Pregunta(BaseModel):
    pregunta: str = Field(min_length=3, max_length=500)


@app.get("/", response_class=HTMLResponse)
def inicio() -> str:
    return PAGINA


@app.get("/salud")
def salud() -> dict:
    return {"estado": "ok"}


@app.post("/preguntar")
def preguntar(cuerpo: Pregunta) -> dict:
    inicio_ms = time.perf_counter()
    try:
        resultado = rag.preguntar(cuerpo.pregunta.strip())
    except Exception as error:  # no se exponen detalles internos al usuario
        print(f"ERROR en /preguntar: {error!r}")
        raise HTTPException(status_code=502, detail="El asistente no está disponible. Intenta de nuevo.")
    resultado["ms"] = round((time.perf_counter() - inicio_ms) * 1000)
    return resultado
