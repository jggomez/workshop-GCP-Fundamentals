#!/bin/bash
# Ingesta (HU-05): crea la base de conocimiento del asistente en BigQuery a partir de los teoria.md del curso.
# Es idempotente: se puede volver a ejecutar cuando cambie el material.
# Uso: ./ingesta/preparar_base.sh [carpeta del curso]   (por defecto ~/workshop-gcp/lab14/curso)
set -euo pipefail
source ~/workshop-gcp/lab14/env.sh
AQUI="$(cd "$(dirname "$0")" && pwd)"
REPO="${1:-$HOME/workshop-gcp/lab14/curso}"
cd "$(mktemp -d)"

echo "1/5 APIs, dataset y conexión de BigQuery hacia Vertex AI"
gcloud services enable bigquery.googleapis.com bigqueryconnection.googleapis.com aiplatform.googleapis.com > /dev/null
bq show $PROJECT_ID:$DATASET > /dev/null 2>&1 || bq mk --location=$BQ_LOCATION --dataset $PROJECT_ID:$DATASET > /dev/null
bq show --connection $PROJECT_ID.us.$CONEXION > /dev/null 2>&1 || \
  bq mk --connection --location=$BQ_LOCATION --connection_type=CLOUD_RESOURCE $CONEXION > /dev/null
SA_CONEXION=$(bq show --format=json --connection $PROJECT_ID.us.$CONEXION \
  | python3 -c "import json, sys; print(json.load(sys.stdin)['cloudResource']['serviceAccountId'])")
grep -q SA_CONEXION ~/workshop-gcp/lab14/env.sh || echo "export SA_CONEXION=\"$SA_CONEXION\"" >> ~/workshop-gcp/lab14/env.sh
gcloud projects add-iam-policy-binding $PROJECT_ID --member="serviceAccount:$SA_CONEXION" \
  --role="roles/aiplatform.user" --condition=None --quiet > /dev/null

echo "2/5 Fragmentar los playbooks del curso"
python3 "$AQUI/fragmentar.py" "$REPO" > /dev/null
bq load --quiet --source_format=NEWLINE_DELIMITED_JSON --replace \
  $PROJECT_ID:$DATASET.fragmentos fragmentos.jsonl id:STRING,modulo:STRING,titulo:STRING,contenido:STRING
rm -f fragmentos.jsonl

echo "3/5 Modelos remotos (el permiso de la conexión puede tardar 1-2 min en propagarse)"
for i in $(seq 1 10); do
  bq query --quiet --use_legacy_sql=false "
  CREATE OR REPLACE MODEL \`$PROJECT_ID.$DATASET.embeddings\`
  REMOTE WITH CONNECTION \`$PROJECT_ID.us.$CONEXION\` OPTIONS(ENDPOINT = '$MODELO_EMBEDDINGS')" > /dev/null 2>&1 && break
  echo "    intento $i: reintentando en 20 s..."; sleep 20
done
bq query --quiet --use_legacy_sql=false "
CREATE OR REPLACE MODEL \`$PROJECT_ID.$DATASET.gemini\`
REMOTE WITH CONNECTION \`$PROJECT_ID.us.$CONEXION\` OPTIONS(ENDPOINT = '$MODELO_TEXTO')" > /dev/null

echo "4/5 Vectorizar los fragmentos (768 dimensiones)"
bq query --quiet --use_legacy_sql=false "
CREATE OR REPLACE TABLE \`$PROJECT_ID.$DATASET.fragmentos_vectores\` AS
SELECT id, modulo, titulo, contenido, embedding, status
FROM AI.GENERATE_EMBEDDING(MODEL \`$PROJECT_ID.$DATASET.embeddings\`,
  (SELECT id, modulo, titulo, contenido, CONCAT(titulo, '\n\n', contenido) AS content FROM \`$PROJECT_ID.$DATASET.fragmentos\`),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality))" > /dev/null

echo "5/5 Comprobación"
bq query --use_legacy_sql=false "
SELECT COUNT(*) AS fragmentos, COUNTIF(status != '') AS con_error, COUNT(DISTINCT modulo) AS modulos
FROM \`$PROJECT_ID.$DATASET.fragmentos_vectores\`"
echo "Base de conocimiento lista en $PROJECT_ID.$DATASET"
