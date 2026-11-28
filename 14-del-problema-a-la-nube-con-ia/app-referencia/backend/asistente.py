"""Lógica de la conversación: qué se busca, qué recuerda el asistente y qué fuentes se muestran."""
import re

from . import bigquery_rag
from .esquemas import Mensaje

SIN_INFORMACION = "No encuentro esa información en el material del curso."
MAX_MENSAJES_PREVIOS = 6  # los últimos 3 turnos bastan para entender un seguimiento

INSTRUCCIONES = f"""Eres el Asistente del Curso de Google Cloud: amable, claro y breve. Responde siempre en español.
Reglas, en este orden:
1. Si el mensaje es SOLO un saludo, una despedida, un agradecimiento o una pregunta sobre ti (quién eres, qué puedes hacer), responde con cordialidad en máximo 2 frases y ofrece ayuda con los temas del curso. No cites módulos. Si además trae una pregunta, aplica la regla 2.
2. Si es una pregunta sobre los temas del curso, responde usando SOLO el CONTEXTO, en máximo 5 viñetas que empiecen con "- ", y termina con una línea que cite entre corchetes los módulos usados, por ejemplo [Módulo 05].
3. Usa la CONVERSACIÓN PREVIA solo para entender preguntas de seguimiento, como "¿y cuánto cuesta?".
4. Si el CONTEXTO no alcanza para responder o la pregunta no es sobre el curso, responde exactamente: {SIN_INFORMACION}"""

_MODULO = re.compile(r"M[oó]dulo\s*(\d{2})")


def responder(mensaje: str, historial: list[Mensaje], ejecutar=bigquery_rag.consultar) -> dict:
    previos = historial[-MAX_MENSAJES_PREVIOS:]
    # Un seguimiento ("¿y cuánto cuesta?") se entiende con la pregunta anterior: se buscan juntas
    anterior = next((m.texto for m in reversed(previos) if m.rol == "usuario"), "")
    busqueda = f"{anterior}\n{mensaje}" if anterior else mensaje
    conversacion = "\n".join(
        f"{'Estudiante' if m.rol == 'usuario' else 'Asistente'}: {m.texto}" for m in previos
    ) or "(sin mensajes previos)"

    texto, titulos = ejecutar(busqueda=busqueda, conversacion=conversacion,
                              mensaje=mensaje, instrucciones=INSTRUCCIONES)
    texto = (texto or "").strip()
    if not texto or SIN_INFORMACION in texto:
        return {"respuesta": SIN_INFORMACION, "fuentes": [], "tipo": "sin_informacion"}

    citados = set(_MODULO.findall(texto))
    if not citados:  # saludo o charla: no se usó el material
        return {"respuesta": texto, "fuentes": [], "tipo": "conversacion"}
    # Solo se muestran los fragmentos recuperados de los módulos que la respuesta cita
    fuentes = [t for t in dict.fromkeys(titulos) if (m := _MODULO.match(t)) and m.group(1) in citados]
    return {"respuesta": texto, "fuentes": fuentes, "tipo": "curso"}
