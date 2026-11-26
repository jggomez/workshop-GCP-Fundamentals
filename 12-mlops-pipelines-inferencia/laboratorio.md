# Laboratorio 12: MLOps en 45 Minutos — Pipeline KFP, Inferencia por Lotes y en Línea, y Detección de Drift

- **Duración estimada**: 45 minutos
- **Nivel**: Intermedio-Avanzado / MLOps
- **Entorno de trabajo**: **Google Cloud Shell (`bq`, `gcloud`, `curl`, `python3` con KFP)** + Verificaciones visuales en **Agent Platform (Pipelines, Model Registry y Endpoints)**

---

## 1. Objetivo del Laboratorio

Llevar el clasificador de ingresos del Módulo 11 **a producción**, como lo haría un equipo de MLOps:
1. Un **pipeline de Kubeflow (KFP)** en Vertex AI Pipelines que entrena, evalúa, aplica una **puerta de calidad** (AUC mínimo) y solo entonces genera **predicciones por lotes**.
2. Un **endpoint en línea** que responde predicciones en menos de un segundo por API REST.
3. **Monitoreo**: detectar con SQL cuando los datos de producción se alejan de los de entrenamiento (*skew*) o cambian semana a semana (*drift*).

Como el despliegue del endpoint tarda unos 13 minutos, **se lanza primero en segundo plano** y el resto del laboratorio avanza mientras tanto.

```text
                          ┌──► desplegar.sh (segundo plano) ──► [Endpoint: n1-standard-2] ──► curl :predict
[BigQuery: census] ──► modelo base (v1, registrado)
                          └──► Vertex AI Pipelines (KFP):
                                 1-entrenar ─► 2-evaluar ─► 3-extraer-auc ─► ¿AUC ≥ 0.85? ─► 4-predecir-por-lotes
                                    (v2 "candidato" en el Registry)                            [predicciones_lote]
[produccion_semana1 / semana2] ──► ML.VALIDATE_DATA_SKEW / ML.VALIDATE_DATA_DRIFT ──► columnas con anomalías
```

---

## 2. ¿Qué aprenderá el estudiante?

Al finalizar este laboratorio, serás capaz de:
1. Escribir un pipeline **KFP v2** con componentes prediseñados de Google y un componente propio en Python, con una **condición** (`dsl.If`).
2. Ejecutarlo en **Vertex AI Pipelines** con una cuenta de servicio de mínimo privilegio y leer su **DAG** y sus artefactos.
3. Distinguir en la práctica la **inferencia por lotes** (una tabla con miles de predicciones) de la **inferencia en línea** (una API de baja latencia que cobra por hora).
4. Desplegar un modelo de BigQuery ML en un **endpoint** y consultarlo por REST.
5. Detectar ***training-serving skew*** y ***data drift*** con `ML.VALIDATE_DATA_SKEW` y `ML.VALIDATE_DATA_DRIFT`.

---

## 3. Estimación de Costos en la Nube

> [!TIP]
> **Costo total estimado: ~$0.10–0.15 USD**, casi todo por el endpoint. **El endpoint cobra cada hora mientras exista**, aunque nadie lo use: la limpieza es obligatoria y empieza por él.

| Recurso Aprovisionado | Especificación y Cantidad | Precio de Referencia (us-central1) | Costo del Laboratorio |
| :--- | :--- | :--- | :--- |
| **Endpoint de predicción** | 1 nodo `n1-standard-2` durante ~35 min | $0.1095 / nodo-hora | **~$0.06 USD** |
| **Vertex AI Pipelines** | 1 ejecución con 4 componentes de pocos minutos | $0.03 por ejecución + cómputo de los componentes | **~$0.03–0.05 USD** |
| **BigQuery ML** | 2 entrenamientos internos + evaluación, predicción y monitoreo | $312.50 / TiB al entrenar (mínimo 10 MB) | **~$0.01 USD** |
| **Cloud Storage** | Artefactos del pipeline (KB) | Primeros 5 GB gratis | **$0.00 USD** |
| **TOTAL ESTIMADO** | **Ejecutando la limpieza al finalizar** | — | **~$0.10–0.15 USD** |

---

## 4. Paso a Paso del Laboratorio

### Paso 1: Preparar el Entorno (5 min)

#### 1.1. Variables, APIs, Bucket, Datos y Cuenta de Servicio
La cuenta de servicio del pipeline se crea **al principio** a propósito: sus permisos tardan unos minutos en propagarse, y la usaremos en el Paso 3.

```bash
mkdir -p ~/workshop-gcp/lab12
cd ~/workshop-gcp/lab12

# Verificación previa: debe existir un proyecto activo en Cloud Shell
export PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
  echo "ERROR: No hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
fi

cat > env.sh << EOF
export PROJECT_ID="$PROJECT_ID"
export REGION="us-central1"
export BQ_LOCATION="US"
export DATASET="lab12_mlops"
export BUCKET_PIPELINE="gs://${PROJECT_ID}-pipelines-lab12"
export MODELO_REGISTRY="clasificador-ingresos-lab12"
export ENDPOINT_NOMBRE="endpoint-ingresos-lab12"
export SA_PIPELINE="sa-pipeline-lab12@${PROJECT_ID}.iam.gserviceaccount.com"
EOF
source env.sh

gcloud services enable aiplatform.googleapis.com bigquery.googleapis.com storage.googleapis.com compute.googleapis.com

# Bucket para los artefactos del pipeline (pipeline root)
gcloud storage buckets create $BUCKET_PIPELINE --location=$REGION \
  --uniform-bucket-level-access --soft-delete-duration=0

# Dataset y datos del censo (la misma preparación del Lab 11, condensada)
bq mk --location=$BQ_LOCATION --dataset $PROJECT_ID:$DATASET
bq query --use_legacy_sql=false "
CREATE OR REPLACE TABLE \`$PROJECT_ID.$DATASET.census\` AS
SELECT
  age AS edad, TRIM(workclass) AS tipo_empleo, TRIM(education) AS educacion,
  TRIM(marital_status) AS estado_civil, TRIM(occupation) AS ocupacion, TRIM(sex) AS sexo,
  hours_per_week AS horas_semana, capital_gain AS ganancia_capital,
  TRIM(income_bracket) = '>50K' AS gana_mas_50k,
  IF(MOD(ABS(FARM_FINGERPRINT(TO_JSON_STRING(t))), 10) < 8, 'ENTRENAMIENTO', 'PRUEBA') AS particion
FROM \`bigquery-public-data.ml_datasets.census_adult_income\` AS t"

# Cuenta de servicio del pipeline, con mínimo privilegio
gcloud iam service-accounts create sa-pipeline-lab12 --display-name="Pipeline MLOps Lab 12"
for i in $(seq 1 10); do
  gcloud iam service-accounts describe $SA_PIPELINE > /dev/null 2>&1 && break
  echo "Intento $i: la cuenta de servicio aún se propaga, reintentando en 5 s..."; sleep 5
done
for ROL in roles/aiplatform.user roles/bigquery.jobUser; do
  gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_PIPELINE" --role="$ROL" --condition=None --quiet > /dev/null
done
gcloud storage buckets add-iam-policy-binding $BUCKET_PIPELINE \
  --member="serviceAccount:$SA_PIPELINE" --role="roles/storage.objectAdmin" > /dev/null
bq query --use_legacy_sql=false "
GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$PROJECT_ID.$DATASET\` TO 'serviceAccount:$SA_PIPELINE'"
echo "Entorno listo"
```

#### 1.2. Entorno de Python con KFP
El entorno virtual va en `/tmp` para no agotar los 5 GB del `$HOME` de Cloud Shell (si la sesión se reinicia, repite este bloque):

```bash
python3 -m venv /tmp/lab12-venv
source /tmp/lab12-venv/bin/activate
pip install --quiet --no-cache-dir \
  "kfp==2.18.2" "google-cloud-pipeline-components==2.23.0" "google-cloud-aiplatform==1.165.1"
python3 -c "import kfp; print('KFP', kfp.__version__)"
```

---

### Paso 2: Modelo Base y Despliegue en Segundo Plano (5 min)

#### 2.1. Entrenar y Registrar la Versión 1

```bash
source env.sh

bq query --use_legacy_sql=false "
CREATE OR REPLACE MODEL \`$PROJECT_ID.$DATASET.base\`
OPTIONS(
  model_type = 'LOGISTIC_REG', input_label_cols = ['gana_mas_50k'], data_split_method = 'NO_SPLIT',
  model_registry = 'VERTEX_AI', vertex_ai_model_id = '$MODELO_REGISTRY'
) AS
SELECT * EXCEPT(particion) FROM \`$PROJECT_ID.$DATASET.census\` WHERE particion = 'ENTRENAMIENTO'"
```

#### 2.2. Lanzar el Despliegue al Endpoint
`desplegar.sh` crea el endpoint y despliega en él la versión `default` del modelo (la 1) en una máquina `n1-standard-2`. Lo lanzamos con `nohup` para que siga corriendo mientras avanzas:

```bash
cd ~/workshop-gcp/lab12

cat > desplegar.sh << 'EOF'
#!/bin/bash
# Crea un endpoint de Vertex AI y despliega en él la versión "default" del modelo registrado.
# Corre en segundo plano (tarda ~15 min): sigue su avance con  tail -f despliegue.log
source ~/workshop-gcp/lab12/env.sh
API="https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION"
TOKEN() { gcloud auth print-access-token; }

echo "$(date +%T) Creando el endpoint $ENDPOINT_NOMBRE..."
gcloud ai endpoints create --region=$REGION --display-name=$ENDPOINT_NOMBRE --quiet
ENDPOINT_ID=$(gcloud ai endpoints list --region=$REGION --filter="displayName=$ENDPOINT_NOMBRE" \
  --format="value(name.basename())" | head -n 1)
echo "export ENDPOINT_ID=\"$ENDPOINT_ID\"" >> ~/workshop-gcp/lab12/env.sh
echo "$(date +%T) Endpoint creado: $ENDPOINT_ID. Desplegando el modelo (10 a 15 min)..."

# disableExplanations: los modelos de BigQuery ML se registran con explicaciones automáticas
# que el contenedor de predicción no puede preparar; sin esta opción, el despliegue falla.
OPERACION=$(curl -s -X POST -H "Authorization: Bearer $(TOKEN)" -H "Content-Type: application/json" \
  "$API/endpoints/$ENDPOINT_ID:deployModel" -d "{
    \"deployedModel\": {
      \"model\": \"projects/$PROJECT_ID/locations/$REGION/models/$MODELO_REGISTRY\",
      \"displayName\": \"$MODELO_REGISTRY\",
      \"disableExplanations\": true,
      \"dedicatedResources\": {\"machineSpec\": {\"machineType\": \"n1-standard-2\"},
                             \"minReplicaCount\": 1, \"maxReplicaCount\": 1}},
    \"trafficSplit\": {\"0\": 100}}" | python3 -c "import json, sys; print(json.load(sys.stdin)['name'])")

for i in $(seq 1 60); do
  ESTADO=$(curl -s -H "Authorization: Bearer $(TOKEN)" "https://$REGION-aiplatform.googleapis.com/v1/$OPERACION" \
    | python3 -c "import json, sys; d = json.load(sys.stdin); print('ERROR: ' + d['error']['message'] if 'error' in d else ('LISTO' if d.get('done') else 'DESPLEGANDO'))")
  echo "$(date +%T) $ESTADO"
  [ "$ESTADO" != "DESPLEGANDO" ] && break
  sleep 30
done
EOF
chmod +x desplegar.sh

nohup ./desplegar.sh > despliegue.log 2>&1 &
sleep 5 && cat despliegue.log
```

> [!WARNING]
> **¿Por qué `disableExplanations: true` y la API REST?** Los modelos de BigQuery ML se registran con explicaciones automáticas (*Explainable AI*). Al desplegarlos con ellas activas, el despliegue falla tras varios minutos con `Error occurred in Explanation preprocessing ... NodeDef mentions attr 'debug_name'`: la plataforma lee el modelo exportado con una versión de TensorFlow distinta (bug conocido, [issue #2723](https://github.com/GoogleCloudPlatform/vertex-ai-samples/issues/2723)). `gcloud ai endpoints deploy-model` no permite desactivarlas, así que el script usa la API REST, igual que hace la consola.

Puedes revisar el avance en cualquier momento con `cat ~/workshop-gcp/lab12/despliegue.log`.

---

### Paso 3: El Pipeline de MLOps (10 min)

#### 3.1. Definir el Pipeline
El pipeline combina **componentes prediseñados** de Google (`google-cloud-pipeline-components`), que lanzan trabajos de BigQuery ML, con un **componente propio** en Python que lee el AUC. Cada componente corre en su propio contenedor, y KFP pasa los resultados de uno a otro como **artefactos**:

```bash
cd ~/workshop-gcp/lab12 && source /tmp/lab12-venv/bin/activate

cat > pipeline.py << 'EOF'
"""Pipeline de MLOps: entrenar -> evaluar -> (si el AUC alcanza el umbral) predecir por lotes.

Cada paso es un componente de Kubeflow Pipelines (KFP v2) que corre en Vertex AI Pipelines.
"""
import argparse

from kfp import compiler, dsl
from kfp.dsl import Artifact, Input
from google_cloud_pipeline_components.v1.bigquery import (
    BigqueryCreateModelJobOp, BigqueryEvaluateModelJobOp, BigqueryPredictModelJobOp)


@dsl.component(base_image="python:3.12-slim")
def extraer_auc(metricas: Input[Artifact]) -> float:
    """Lee el AUC de la evaluación de BigQuery ML para decidir si el modelo pasa."""
    print("Metadatos de la evaluación:", metricas.metadata)
    filas = metricas.metadata.get("rows", [])
    campos = [c["name"] for c in metricas.metadata["schema"]["fields"]]
    valores = dict(zip(campos, [v["v"] for v in filas[0]["f"]]))
    auc = float(valores["roc_auc"])
    print(f"AUC del modelo candidato: {auc:.4f}")
    return auc


@dsl.pipeline(name="pipeline-ingresos-lab12",
              description="Entrena, evalúa y, si supera el umbral, predice por lotes")
def pipeline_ingresos(proyecto: str, dataset: str, id_registry: str, umbral_auc: float = 0.85):
    entrenar = BigqueryCreateModelJobOp(
        project=proyecto, location="US",
        query=f"""
        CREATE OR REPLACE MODEL `{proyecto}.{dataset}.candidato`
        OPTIONS(model_type = 'LOGISTIC_REG', input_label_cols = ['gana_mas_50k'],
                data_split_method = 'NO_SPLIT',
                model_registry = 'VERTEX_AI', vertex_ai_model_id = '{id_registry}',
                vertex_ai_model_version_aliases = ['candidato']) AS
        SELECT * EXCEPT(particion) FROM `{proyecto}.{dataset}.census`
        WHERE particion = 'ENTRENAMIENTO'""").set_display_name("1-entrenar")

    evaluar = BigqueryEvaluateModelJobOp(
        project=proyecto, location="US", model=entrenar.outputs["model"],
        query_statement=f"SELECT * FROM `{proyecto}.{dataset}.census` WHERE particion = 'PRUEBA'"
    ).set_display_name("2-evaluar")

    auc = extraer_auc(metricas=evaluar.outputs["evaluation_metrics"]).set_display_name("3-extraer-auc")

    with dsl.If(auc.output >= umbral_auc, name="auc-suficiente"):
        BigqueryPredictModelJobOp(
            project=proyecto, location="US", model=entrenar.outputs["model"],
            query_statement=f"SELECT * FROM `{proyecto}.{dataset}.census` WHERE particion = 'PRUEBA'",
            job_configuration_query={
                "destinationTable": {"projectId": proyecto, "datasetId": dataset,
                                     "tableId": "predicciones_lote"},
                "writeDisposition": "WRITE_TRUNCATE"},
        ).set_display_name("4-predecir-por-lotes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--salida", default="pipeline_ingresos.yaml")
    args = parser.parse_args()
    compiler.Compiler().compile(pipeline_ingresos, args.salida)
    print(f"Pipeline compilado en {args.salida}")
EOF

python3 pipeline.py
head -20 pipeline_ingresos.yaml
```

El archivo `pipeline_ingresos.yaml` es el pipeline **compilado**: una especificación portable del DAG, sus parámetros y sus contenedores. Es lo que se versiona y se ejecuta, igual que una imagen de contenedor.

Observa en el código:
- **`1-entrenar`** registra el modelo con el **mismo** `vertex_ai_model_id` del Paso 2: será la **versión 2** del modelo, con el alias `candidato`.
- **`dsl.If`** es la **puerta de calidad**: si el AUC no llega a `umbral_auc`, el paso 4 se omite y no se generan predicciones con un modelo malo.
- **`4-predecir-por-lotes`** escribe todas las predicciones en la tabla `predicciones_lote`: eso es la **inferencia por lotes**.

#### 3.2. Ejecutarlo en Vertex AI Pipelines

```bash
cd ~/workshop-gcp/lab12 && source env.sh && source /tmp/lab12-venv/bin/activate

cat > ejecutar_pipeline.py << 'EOF'
"""Envía el pipeline compilado a Vertex AI Pipelines y muestra el enlace a la consola."""
import argparse

from google.cloud import aiplatform

parser = argparse.ArgumentParser()
parser.add_argument("--proyecto", required=True)
parser.add_argument("--region", required=True)
parser.add_argument("--bucket", required=True, help="gs://BUCKET para el pipeline root")
parser.add_argument("--dataset", required=True)
parser.add_argument("--id-registry", required=True)
parser.add_argument("--cuenta-servicio", required=True)
parser.add_argument("--umbral-auc", type=float, default=0.85)
args = parser.parse_args()

aiplatform.init(project=args.proyecto, location=args.region)
job = aiplatform.PipelineJob(
    display_name="pipeline-ingresos-lab12",
    template_path="pipeline_ingresos.yaml",
    pipeline_root=f"{args.bucket}/raiz",  # Aquí quedan los artefactos de cada paso
    parameter_values={"proyecto": args.proyecto, "dataset": args.dataset,
                      "id_registry": args.id_registry, "umbral_auc": args.umbral_auc},
    enable_caching=False)
job.submit(service_account=args.cuenta_servicio)
print("Pipeline enviado:", job.resource_name.split("/")[-1])
print(f"Consola: https://console.cloud.google.com/vertex-ai/pipelines/locations/{args.region}"
      f"/runs/{job.resource_name.split('/')[-1]}?project={args.proyecto}")
EOF

python3 ejecutar_pipeline.py --proyecto=$PROJECT_ID --region=$REGION --bucket=$BUCKET_PIPELINE \
  --dataset=$DATASET --id-registry=$MODELO_REGISTRY --cuenta-servicio=$SA_PIPELINE
```

Abre el enlace de la consola. La ejecución tarda **entre 7 y 12 minutos**: cada componente arranca su propio contenedor, lo que suma más tiempo que el trabajo de BigQuery en sí. Mientras corre, avanza al Paso 4.

---

### Paso 4: Monitoreo — Skew y Drift (10 min)

En producción, los datos cambian: llega otro tipo de cliente, una app empieza a enviar un campo mal, cambia la economía. Simularemos dos semanas de datos de producción:
- **Semana 1**: personas nuevas, con la misma distribución que el entrenamiento.
- **Semana 2**: la población envejece 15 años, trabaja 12 horas más por semana y la mitad aparece como `Tech-support` (por ejemplo, por un error en un formulario).

```bash
source env.sh

bq query --use_legacy_sql=false "
CREATE OR REPLACE TABLE \`$PROJECT_ID.$DATASET.produccion_semana1\` AS
SELECT * EXCEPT(particion, gana_mas_50k) FROM \`$PROJECT_ID.$DATASET.census\` WHERE particion = 'PRUEBA'"

bq query --use_legacy_sql=false "
CREATE OR REPLACE TABLE \`$PROJECT_ID.$DATASET.produccion_semana2\` AS
SELECT * EXCEPT(edad, horas_semana, ocupacion),
  edad + 15 AS edad, horas_semana + 12 AS horas_semana,
  IF(RAND() < 0.5, 'Tech-support', ocupacion) AS ocupacion
FROM \`$PROJECT_ID.$DATASET.produccion_semana1\`"
```

#### 4.1. Training-Serving Skew: Producción vs. Entrenamiento
`ML.VALIDATE_DATA_SKEW` compara los datos nuevos con las **estadísticas que el modelo guardó al entrenarse**: no hace falta conservar la tabla de entrenamiento.

```bash
source env.sh

for SEMANA in produccion_semana1 produccion_semana2; do
  echo "=== $SEMANA vs. datos de entrenamiento ==="
  bq query --use_legacy_sql=false "
  SELECT input AS columna, metric AS metrica, ROUND(value, 3) AS distancia, threshold AS umbral, is_anomaly AS anomalia
  FROM ML.VALIDATE_DATA_SKEW(MODEL \`$PROJECT_ID.$DATASET.base\`, TABLE \`$PROJECT_ID.$DATASET.$SEMANA\`)
  ORDER BY value DESC"
done
```

- Las columnas numéricas se comparan con la **divergencia de Jensen-Shannon** y las categóricas con la **distancia L-infinito**; ambas valen 0 si las distribuciones son idénticas.
- En la corrida de prueba, la **semana 1** dio distancias menores a 0.01 en todas las columnas: sin anomalías. En la **semana 2**, `ocupacion` (0.476) y `horas_semana` (0.334) superaron el umbral de 0.3 y salieron con `anomalia = true`. `edad` subió a 0.26, pero quedó por debajo del umbral.

#### 4.2. Data Drift: Semana 1 vs. Semana 2
`ML.VALIDATE_DATA_DRIFT` compara dos lotes de **producción** entre sí, sin necesidad del modelo. Prueba el umbral por defecto (0.3) y uno más estricto (0.1):

```bash
source env.sh

bq query --use_legacy_sql=false "
SELECT input AS columna, ROUND(value, 3) AS distancia, is_anomaly AS anomalia_umbral_0_3
FROM ML.VALIDATE_DATA_DRIFT(TABLE \`$PROJECT_ID.$DATASET.produccion_semana1\`, TABLE \`$PROJECT_ID.$DATASET.produccion_semana2\`)
ORDER BY value DESC LIMIT 4"

bq query --use_legacy_sql=false "
SELECT input AS columna, ROUND(value, 3) AS distancia, is_anomaly AS anomalia_umbral_0_1
FROM ML.VALIDATE_DATA_DRIFT(TABLE \`$PROJECT_ID.$DATASET.produccion_semana1\`, TABLE \`$PROJECT_ID.$DATASET.produccion_semana2\`,
  STRUCT(0.1 AS categorical_default_threshold, 0.1 AS numerical_default_threshold))
ORDER BY value DESC LIMIT 4"
```

Con el umbral por defecto salen como anomalías `ocupacion` (0.472) y `horas_semana` (0.332). Con el umbral de 0.1, también `edad` (0.256). **El umbral es una decisión de negocio**: demasiado bajo genera alarmas falsas; demasiado alto deja pasar cambios reales.

> [!TIP]
> En producción, estas consultas se programan (Módulo 09, consultas programadas) y, si alguna columna sale con `is_anomaly = true`, disparan una alerta o directamente el pipeline del Paso 3 para **reentrenar** con datos recientes. Eso cierra el ciclo de MLOps.

---

### Paso 5: Resultados del Pipeline e Inferencia por Lotes (5 min)

Cuando el pipeline termine (estado `Succeeded` en la consola), revisa lo que produjo:

```bash
source env.sh

# Inferencia por lotes: una predicción por cada persona de la partición de prueba
bq query --use_legacy_sql=false "
SELECT COUNT(*) AS predicciones, COUNTIF(predicted_gana_mas_50k) AS predichos_mas_50k
FROM \`$PROJECT_ID.$DATASET.predicciones_lote\`"

# El Registry ahora tiene la v1 (default, la del endpoint) y la v2 (candidato, la del pipeline)
gcloud ai models list-version $MODELO_REGISTRY --region=$REGION \
  --format="table(versionId, versionAliases.list(), versionCreateTime)"
```

En la consola, abre la ejecución en **Agent Platform → Pipelines**:
- El **DAG** muestra los 4 pasos y la condición `auc-suficiente`.
- Haz clic en `3-extraer-auc` → **Logs**: verás el AUC del candidato.
- Haz clic en cualquier artefacto: el **linaje** indica qué paso lo produjo y con qué parámetros. Eso es la **reproducibilidad**.

---

### Paso 6: Inferencia en Línea (5 min)

Comprueba que el despliegue terminó (la última línea debe decir `LISTO`) y envía dos personas al endpoint:

```bash
cd ~/workshop-gcp/lab12 && tail -3 despliegue.log && source env.sh

curl -s -w "\nHTTP %{http_code} en %{time_total} s\n" -X POST \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json" \
  "https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION/endpoints/$ENDPOINT_ID:predict" \
  -d '{"instances": [
    {"edad": 45, "tipo_empleo": "Private", "educacion": "Masters", "estado_civil": "Married-civ-spouse",
     "ocupacion": "Exec-managerial", "sexo": "Female", "horas_semana": 50, "ganancia_capital": 5000},
    {"edad": 22, "tipo_empleo": "Private", "educacion": "HS-grad", "estado_civil": "Never-married",
     "ocupacion": "Handlers-cleaners", "sexo": "Male", "horas_semana": 30, "ganancia_capital": 0}]}'
```

> [!NOTE]
> Si `despliegue.log` todavía dice `DESPLEGANDO`, espera un par de minutos y vuelve a ejecutar el bloque. Si `ENDPOINT_ID` sale vacío, ejecuta `source env.sh` de nuevo: el script lo agrega al terminar de crear el endpoint.

Cada predicción trae la clase (`predicted_gana_mas_50k`) y la probabilidad de cada valor (`gana_mas_50k_probs`, en el orden de `gana_mas_50k_values`). En la corrida de prueba, la primera persona salió con un 79% de probabilidad de ganar más de 50K y la segunda con apenas un 1%, en **0.5 segundos**. El campo `modelVersionId: "1"` confirma que respondió la versión `default`; el AUC del candidato (v2) en el pipeline fue 0.897.

| | **Por lotes (Paso 5)** | **En línea (Paso 6)** |
| :--- | :--- | :--- |
| Volumen | Miles de filas de una vez | Una o pocas por petición |
| Latencia | Minutos (no importa) | Menos de un segundo |
| Costo | Solo mientras corre el trabajo | **Cada hora** que el endpoint existe |
| Uso típico | Puntuar toda la base de clientes cada noche | Aprobar un crédito mientras el cliente espera |

---

## 5. Limpieza de Recursos en Google Cloud (Cleanup)

> [!CAUTION]
> **¡PASO OBLIGATORIO Y EN ORDEN!** Primero el **endpoint** (es lo que cobra por hora). Después los modelos **uno por uno** con `bq rm -m` y solo al final el dataset: si borras el dataset directamente, las versiones quedan **huérfanas** en el Model Registry y Vertex AI no permite borrarlas (Módulo 11).

```bash
# 0. Recuperar las variables del laboratorio
cd ~/workshop-gcp/lab12 && source env.sh

# 1. Endpoint: replegar el modelo y borrar el endpoint (detiene el cobro por hora)
ENDPOINT_ID=$(gcloud ai endpoints list --region=$REGION --filter="displayName=$ENDPOINT_NOMBRE" --format="value(name.basename())" | head -n 1)
if [ -n "$ENDPOINT_ID" ]; then
  for DM in $(gcloud ai endpoints describe $ENDPOINT_ID --region=$REGION --format="value(deployedModels[].id)" | tr ';' ' '); do
    gcloud ai endpoints undeploy-model $ENDPOINT_ID --region=$REGION --deployed-model-id=$DM --quiet
  done
  gcloud ai endpoints delete $ENDPOINT_ID --region=$REGION --quiet
fi

# 2. Modelos de BigQuery ML (borra también sus versiones en el Model Registry)
bq rm -f -m $PROJECT_ID:$DATASET.candidato
bq rm -f -m $PROJECT_ID:$DATASET.base
for i in $(seq 1 20); do
  QUEDA=$(gcloud ai models list --region=$REGION --filter="displayName=$MODELO_REGISTRY" --format="value(name)" 2>/dev/null)
  [ -z "$QUEDA" ] && echo "Model Registry limpio" && break
  echo "Intento $i: el Registry aún tiene el modelo, reintentando en 15 s..."; sleep 15
done

# 3. Ejecuciones del pipeline
for JOB in $(curl -s -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    "https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION/pipelineJobs?filter=display_name=%22pipeline-ingresos-lab12%22" \
    | python3 -c "import json, sys; [print(j['name']) for j in json.load(sys.stdin).get('pipelineJobs', [])]"); do
  curl -s -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    "https://$REGION-aiplatform.googleapis.com/v1/$JOB" > /dev/null && echo "Borrada $JOB"
done

# 4. Bucket, cuenta de servicio con sus permisos, y dataset
gcloud storage rm --recursive $BUCKET_PIPELINE
for ROL in roles/aiplatform.user roles/bigquery.jobUser; do
  gcloud projects remove-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_PIPELINE" --role="$ROL" --condition=None --quiet > /dev/null
done
gcloud iam service-accounts delete $SA_PIPELINE --quiet
bq rm -r -f -d $PROJECT_ID:$DATASET

# 5. Entorno virtual local
deactivate 2>/dev/null; rm -rf /tmp/lab12-venv
```

### Auditoría Final de Limpieza
Todas las secciones deben aparecer vacías:

```bash
source ~/workshop-gcp/lab12/env.sh

echo "=== Endpoints del Lab 12 (lo más importante) ==="
gcloud ai endpoints list --region=$REGION --filter="displayName=$ENDPOINT_NOMBRE" --format="value(name)" 2>/dev/null

echo "=== Modelo del Lab 12 en el Model Registry ==="
gcloud ai models list --region=$REGION --filter="displayName=$MODELO_REGISTRY" --format="value(name)" 2>/dev/null

echo "=== Ejecuciones del pipeline del Lab 12 ==="
curl -s -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  "https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION/pipelineJobs?filter=display_name=%22pipeline-ingresos-lab12%22" | grep '"name"'

echo "=== Bucket, cuenta de servicio y dataset del Lab 12 ==="
gcloud storage buckets list --format="value(name)" | grep lab12
gcloud iam service-accounts list --format="value(email)" | grep lab12
bq ls | grep $DATASET
echo "=== Auditoría terminada ==="
```

---

## 6. Conclusiones

En este laboratorio recorriste el ciclo completo de MLOps en 45 minutos:
- Un **pipeline KFP** reproducible entrenó, evaluó y aplicó una **puerta de calidad** antes de generar predicciones: ningún modelo pasa a producir resultados sin cumplir el AUC mínimo.
- El **Model Registry** quedó con dos versiones (`default` en el endpoint y `candidato` del pipeline), lista la base para promover un modelo con solo mover un alias.
- Comparaste **inferencia por lotes** (miles de filas, se paga mientras corre) con **inferencia en línea** (menos de un segundo, se paga **cada hora**).
- Detectaste ***skew*** y ***drift*** con SQL y viste que el **umbral** define qué cambios disparan una alerta o un reentrenamiento.

---

## 7. Retos Prácticos (Challenges)

1. **Reto 1 — Puerta de Calidad Cerrada**:
   Vuelve a ejecutar el pipeline con `--umbral-auc=0.95`. En el DAG, el paso `4-predecir-por-lotes` debe aparecer como **omitido** (*skipped*). ¿Por qué esto es más seguro que un pipeline que siempre publica el último modelo?

2. **Reto 2 — Despliegue Canary**:
   Despliega la versión `candidato` (v2) en el **mismo** endpoint con `trafficSplit` de 90/10 respecto a la v1, y envía 20 peticiones. Observa en la respuesta el campo `modelVersionId` para ver qué versión respondió cada vez. Recuerda que **cada modelo desplegado suma un nodo por hora**.

3. **Reto 3 — Monitoreo Programado**:
   Convierte la consulta de `ML.VALIDATE_DATA_DRIFT` en una **consulta programada** diaria que inserte en una tabla `alertas_drift` solo las columnas con `is_anomaly = true`, con la fecha de ejecución.

---

## 8. Referencias Oficiales

- **Introducción a Vertex AI Pipelines**: [https://docs.cloud.google.com/vertex-ai/docs/pipelines/introduction](https://docs.cloud.google.com/vertex-ai/docs/pipelines/introduction)
- **Componentes de BigQuery ML para Pipelines**: [https://docs.cloud.google.com/vertex-ai/docs/pipelines/bigqueryml-component](https://docs.cloud.google.com/vertex-ai/docs/pipelines/bigqueryml-component)
- **SDK de Kubeflow Pipelines (KFP v2)**: [https://www.kubeflow.org/docs/components/pipelines/](https://www.kubeflow.org/docs/components/pipelines/)
- **Desplegar un Modelo en un Endpoint**: [https://docs.cloud.google.com/vertex-ai/docs/general/deployment](https://docs.cloud.google.com/vertex-ai/docs/general/deployment)
- **Monitoreo de Modelos en BigQuery ML**: [https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview)
- **Función `ML.VALIDATE_DATA_SKEW`**: [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew)
- **Precios de Vertex AI (Agent Platform)**: [https://cloud.google.com/vertex-ai/pricing](https://cloud.google.com/vertex-ai/pricing)
