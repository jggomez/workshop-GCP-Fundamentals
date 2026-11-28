"""Única pieza que habla con BigQuery: ejecuta la consulta RAG (consulta_rag.sql) con parámetros."""
import os
from functools import lru_cache
from pathlib import Path

from google.cloud import bigquery

PROYECTO = os.environ.get("PROJECT_ID", "")
DATASET = os.environ.get("DATASET", "lab14_asistente")
CONSULTA = (Path(__file__).parent / "consulta_rag.sql").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _cliente() -> bigquery.Client:
    # Un solo cliente por instancia: reutiliza conexiones y baja la latencia
    return bigquery.Client(project=PROYECTO or None)


def consultar(busqueda: str, conversacion: str, mensaje: str, instrucciones: str,
              cliente: bigquery.Client | None = None) -> tuple[str, list[str]]:
    """Devuelve (texto generado, títulos de los 3 fragmentos recuperados)."""
    cliente = cliente or _cliente()
    sql = CONSULTA.format(proyecto=PROYECTO or cliente.project, dataset=DATASET)
    parametros = {"busqueda": busqueda, "conversacion": conversacion,
                  "mensaje": mensaje, "instrucciones": instrucciones}
    config = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter(nombre, "STRING", valor) for nombre, valor in parametros.items()
    ])
    filas = list(cliente.query(sql, job_config=config).result())
    if not filas:
        return "", []
    return filas[0]["respuesta"] or "", list(filas[0]["titulos"] or [])
