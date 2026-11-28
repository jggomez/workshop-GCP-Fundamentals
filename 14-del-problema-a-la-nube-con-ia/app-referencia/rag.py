"""Recuperación y generación (RAG) dentro de BigQuery: VECTOR_SEARCH + AI.GENERATE_TEXT."""
import os

from google.cloud import bigquery

PROYECTO = os.environ.get("PROJECT_ID", "")
DATASET = os.environ.get("DATASET", "lab14_asistente")

SIN_RESPUESTA = "No encuentro esa información en el material del curso."

INSTRUCCIONES = (
    "Eres el asistente del curso de Google Cloud. Responde en español, en máximo 5 viñetas, "
    "usando SOLO el contexto. Al final indica entre corchetes los módulos que usaste. "
    f"Si el contexto no alcanza para responder, responde exactamente: '{SIN_RESPUESTA}'"
)

CONSULTA = """
WITH top AS (
  SELECT base.titulo, base.contenido, distance
  FROM VECTOR_SEARCH(
    TABLE `{p}.{d}.fragmentos_vectores`, 'embedding',
    (SELECT embedding FROM AI.GENERATE_EMBEDDING(MODEL `{p}.{d}.embeddings`,
       (SELECT @pregunta AS content),
       STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality))),
    'embedding', top_k => 3, distance_type => 'COSINE')
),
contexto AS (
  SELECT STRING_AGG(FORMAT('[%s]\\n%s', titulo, contenido), '\\n\\n---\\n\\n' ORDER BY distance) AS texto,
         ARRAY_AGG(titulo ORDER BY distance) AS fuentes
  FROM top
)
SELECT g.result AS respuesta, c.fuentes
FROM AI.GENERATE_TEXT(MODEL `{p}.{d}.gemini`,
  (SELECT CONCAT(@instrucciones, '\\n\\nCONTEXTO:\\n', texto, '\\n\\nPREGUNTA: ', @pregunta) AS prompt
   FROM contexto),
  STRUCT(0.2 AS temperature, 512 AS max_output_tokens)) AS g
CROSS JOIN contexto AS c
"""


def preguntar(pregunta: str, cliente: bigquery.Client | None = None) -> dict:
    """Devuelve {'respuesta': str, 'fuentes': [str]} para una pregunta sobre el curso."""
    cliente = cliente or bigquery.Client(project=PROYECTO or None)
    proyecto = PROYECTO or cliente.project
    config = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("pregunta", "STRING", pregunta),
        bigquery.ScalarQueryParameter("instrucciones", "STRING", INSTRUCCIONES),
    ])
    filas = list(cliente.query(CONSULTA.format(p=proyecto, d=DATASET), job_config=config).result())
    respuesta = (filas[0]["respuesta"] or "").strip() if filas else ""
    if not respuesta or SIN_RESPUESTA in respuesta:
        # Sin respuesta no se muestran fuentes: serían fragmentos que no se usaron
        return {"respuesta": SIN_RESPUESTA, "fuentes": []}
    return {"respuesta": respuesta, "fuentes": list(filas[0]["fuentes"] or [])}
