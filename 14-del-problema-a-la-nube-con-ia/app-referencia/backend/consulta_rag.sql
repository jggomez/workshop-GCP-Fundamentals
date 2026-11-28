-- RAG completo en una sola consulta: vectorizar la búsqueda -> recuperar 3 fragmentos -> generar la respuesta.
-- Todo lo que viene del usuario llega como parámetro (@busqueda, @conversacion, @mensaje): nunca se concatena aquí.
WITH recuperados AS (
  SELECT base.titulo, base.contenido, distance
  FROM VECTOR_SEARCH(
    TABLE `{proyecto}.{dataset}.fragmentos_vectores`, 'embedding',
    (SELECT embedding
     FROM AI.GENERATE_EMBEDDING(MODEL `{proyecto}.{dataset}.embeddings`,
       (SELECT @busqueda AS content),
       STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality))),
    'embedding', top_k => 3, distance_type => 'COSINE')
),
contexto AS (
  SELECT STRING_AGG(FORMAT('[%s]\n%s', titulo, contenido), '\n\n---\n\n' ORDER BY distance) AS texto,
         ARRAY_AGG(titulo ORDER BY distance) AS titulos
  FROM recuperados
)
SELECT g.result AS respuesta, c.titulos
FROM AI.GENERATE_TEXT(MODEL `{proyecto}.{dataset}.gemini`,
  (SELECT CONCAT(@instrucciones,
                 '\n\nCONTEXTO:\n', texto,
                 '\n\nCONVERSACIÓN PREVIA:\n', @conversacion,
                 '\n\nMENSAJE DEL ESTUDIANTE: ', @mensaje) AS prompt
   FROM contexto),
  STRUCT(0.2 AS temperature, 512 AS max_output_tokens)) AS g
CROSS JOIN contexto AS c
