#!/bin/bash
# Despliegue: identidades con mínimo privilegio y servicio de Cloud Run construido desde el código fuente.
# Es idempotente: se puede volver a ejecutar para publicar una nueva versión.
# Uso (desde la raíz del proyecto): ./infra/desplegar.sh
set -euo pipefail
source ~/workshop-gcp/lab14/env.sh
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"

echo "1/4 APIs de Cloud Run, Cloud Build y Artifact Registry"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com > /dev/null

echo "2/4 Cuentas de servicio dedicadas: una para la app y otra para compilar"
for SA in "$SA_APP" "$SA_BUILD"; do
  gcloud iam service-accounts describe "$SA" > /dev/null 2>&1 || \
    gcloud iam service-accounts create "${SA%%@*}" --display-name="Lab 14: ${SA%%@*}" > /dev/null
done
for i in $(seq 1 10); do
  gcloud iam service-accounts describe "$SA_BUILD" > /dev/null 2>&1 && break
  echo "    intento $i: las cuentas aún se propagan, reintentando en 5 s..."; sleep 5
done

echo "3/4 Roles exactos de la especificación (y nada más)"
for ROL in roles/bigquery.jobUser roles/bigquery.connectionUser; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA_APP" \
    --role="$ROL" --condition=None --quiet > /dev/null
done
bq query --quiet --use_legacy_sql=false \
  "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA \`$PROJECT_ID.$DATASET\` TO 'serviceAccount:$SA_APP'" > /dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA_BUILD" \
  --role="roles/run.builder" --condition=None --quiet > /dev/null

echo "4/4 Compilar y desplegar (reintenta si los permisos aún se propagan)"
cd "$RAIZ"
for i in 1 2 3; do
  gcloud run deploy "$SERVICIO" --source . --region="$REGION" \
    --service-account="$SA_APP" --build-service-account="projects/$PROJECT_ID/serviceAccounts/$SA_BUILD" \
    --allow-unauthenticated --max-instances=1 --memory=512Mi --concurrency=80 \
    --set-env-vars="PROJECT_ID=$PROJECT_ID,DATASET=$DATASET" --quiet && break
  [ "$i" = 3 ] && exit 1
  echo "    intento $i: reintentando en 30 s (propagación de permisos)..."; sleep 30
done
echo "Asistente desplegado en: $(gcloud run services describe "$SERVICIO" --region="$REGION" --format='value(status.url)')"
