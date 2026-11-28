"""Contratos de la API: lo que entra y lo que sale de POST /api/chat."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Mensaje(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    rol: Literal["usuario", "asistente"]
    texto: str = Field(min_length=1, max_length=4000)


class PeticionChat(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    mensaje: str = Field(min_length=1, max_length=500)
    historial: list[Mensaje] = Field(default_factory=list, max_length=10)


class RespuestaChat(BaseModel):
    respuesta: str
    fuentes: list[str]
    tipo: Literal["curso", "conversacion", "sin_informacion"]
    ms: int
