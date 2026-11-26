# Laboratorio 13: El Asistente del Curso — RAG con Gemini y Búsqueda Vectorial en BigQuery

- **Duración estimada**: 45 minutos
- **Nivel**: Intermedio / IA Generativa
- **Entorno de trabajo**: **Google Cloud Shell (`bq`, `gcloud`, `curl`, `python3`)** + Verificaciones visuales en **Model Garden** y **BigQuery Studio**

---

## 1. Objetivo del Laboratorio

Construir un **asistente que responde preguntas sobre este mismo curso**, usando como base de conocimiento los 11 playbooks de teoría. Aplicarás el patrón **RAG** (*Retrieval-Augmented Generation*) completo, sin salir de BigQuery:
1. **Fragmentar** los documentos por sección.
2. Convertir cada fragmento en un **embedding** con `gemini-embedding-001`.
3. **Recuperar** los fragmentos más parecidos a una pregunta con `VECTOR_SEARCH`.
4. **Generar** la respuesta con **Gemini**, usando solo esos fragmentos y citando el módulo de origen.

```text
[Repo del curso: 11 teoria.md] ──► fragmentar.py ──► [BigQuery: fragmentos]
                                                          │ AI.GENERATE_EMBEDDING (gemini-embedding-001)
                                                          ▼
[Pregunta] ──► embedding ──► VECTOR_SEARCH (top 3) ──► [contexto] ──► AI.GENERATE_TEXT (Gemini) ──► Respuesta con citas
```

---

## 2. ¿Qué aprenderá el estudiante?

Al finalizar este laboratorio, serás capaz de:
1. Recorrer **Model Garden** y distinguir un modelo consumido como API (Gemini) de uno que se despliega en tu propia GPU (Gemma).
2. Llamar a **Gemini** por API REST y leer el consumo de **tokens**.
3. Conectar BigQuery con Vertex AI mediante una **conexión de recurso** y **modelos remotos**.
4. Generar **embeddings** y hacer **búsqueda semántica** con `VECTOR_SEARCH`.
5. Construir un **RAG** en SQL y comprobar cómo el contexto evita las **alucinaciones**.

---

## 3. Estimación de Costos en la Nube

> [!TIP]
> **Costo total estimado: menos de $0.05 USD.** Unos 180 embeddings y una decena de llamadas a Gemini. **No despliegues Gemma** desde Model Garden: reservaría una GPU que cobra por hora.

| Recurso Aprovisionado | Especificación y Cantidad | Precio de Referencia | Costo del Laboratorio |
| :--- | :--- | :--- | :--- |
| **Embeddings (`gemini-embedding-001`)** | ~180 fragmentos (~190,000 caracteres) + unas 10 preguntas | Por token de entrada | **< $0.01 USD** |
| **Gemini (`gemini-3.5-flash`)** | ~10 llamadas de ~3,000 tokens de entrada cada una | Por millón de tokens de entrada y de salida | **< $0.03 USD** |
| **BigQuery** | 2 tablas de pocos MB y consultas `VECTOR_SEARCH` | Dentro de la capa gratuita | **$0.00 USD** |
| **Conexión de BigQuery** | 1 conexión `CLOUD_RESOURCE` | Sin costo propio | **$0.00 USD** |
| **TOTAL ESTIMADO** | **Ejecutando la limpieza al finalizar** | — | **< $0.05 USD** |

---

## 4. Paso a Paso del Laboratorio

### Paso 1: Preparar el Entorno (5 min)

```bash
mkdir -p ~/workshop-gcp/lab13
cd ~/workshop-gcp/lab13

# Verificación previa: debe existir un proyecto activo en Cloud Shell
export PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
  echo "ERROR: No hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
fi

cat > env.sh << EOF
export PROJECT_ID="$PROJECT_ID"
export BQ_LOCATION="US"
export DATASET="lab13_rag"
export CONEXION="conexion_lab13"
export MODELO_TEXTO="gemini-3.5-flash"
export MODELO_EMBEDDINGS="gemini-embedding-001"
EOF
source env.sh

gcloud services enable bigquery.googleapis.com bigqueryconnection.googleapis.com aiplatform.googleapis.com

# Dataset y conexión de recurso: la "llave" con la que BigQuery llama a Vertex AI
bq mk --location=$BQ_LOCATION --dataset $PROJECT_ID:$DATASET
bq mk --connection --location=$BQ_LOCATION --connection_type=CLOUD_RESOURCE $CONEXION

# La conexión tiene su propia cuenta de servicio: darle permiso para usar Vertex AI
export SA_CONEXION=$(bq show --format=json --connection $PROJECT_ID.us.$CONEXION \
  | python3 -c "import json, sys; print(json.load(sys.stdin)['cloudResource']['serviceAccountId'])")
echo "export SA_CONEXION=\"$SA_CONEXION\"" >> env.sh
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_CONEXION" --role="roles/aiplatform.user" --condition=None --quiet > /dev/null
echo "Conexión lista. Cuenta de servicio: $SA_CONEXION"
```

---

### Paso 2: Model Garden y tu Primera Llamada a Gemini (5 min)

#### 2.1. Recorrido por Model Garden
En la consola, ve a **Agent Platform (antes Vertex AI) → Model Garden**:
1. Busca **Gemini** y abre su ficha: es un modelo **como servicio** (*Model as a Service*). No hay servidores: se paga por token y se usa con una llamada a la API.
2. Busca **Gemma** y abre su ficha: es un modelo **abierto** de Google. Observa el botón **Deploy**: desplegarlo crea un endpoint con **GPU** propia que cobra **por hora** aunque nadie lo use. **No lo despliegues** en este laboratorio.
3. Fíjate en los filtros por tarea (generación, embeddings, visión) y por proveedor (Google, abiertos, terceros).

#### 2.2. Llamar a Gemini por API

```bash
source env.sh

curl -s -X POST \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json" \
  "https://aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/global/publishers/google/models/${MODELO_TEXTO}:generateContent" \
  -d '{"contents": [{"role": "user", "parts": [{"text": "En dos frases: ¿qué es la Retrieval-Augmented Generation (RAG)?"}]}]}' \
  | python3 -c "import json, sys; d = json.load(sys.stdin); print(d['candidates'][0]['content']['parts'][0]['text']); print('Tokens:', d['usageMetadata'])"
```

Observa `usageMetadata`: los **tokens de entrada** (`promptTokenCount`) y de **salida** (`candidatesTokenCount`) son lo que se factura.

---

### Paso 3: La Base de Conocimiento (10 min)

#### 3.1. Descargar y Fragmentar los Playbooks
Un modelo de embeddings funciona mejor con fragmentos cortos y con un solo tema. El script divide cada `teoria.md` por sus títulos `##` y `###`, y guarda con cada fragmento la **ruta de títulos** para poder citarla:

```bash
cd ~/workshop-gcp/lab13
git clone --depth 1 https://github.com/jggomez/workshop-GCP-Fundamentals.git

cat > fragmentar.py << 'EOF'
"""Divide los playbooks del curso (teoria.md) en fragmentos por sección para la base de conocimiento del RAG.

Cada fragmento lleva el módulo y la ruta de títulos ("Módulo 09 > 3. Particionamiento") para que el modelo
pueda citar la fuente. Salida: fragmentos.jsonl, listo para `bq load`.
"""
import glob
import json
import re
import sys

MAX_CARACTERES = 2500  # Fragmentos más largos se cortan por párrafos

repo = sys.argv[1] if len(sys.argv) > 1 else "workshop-GCP-Fundamentals"
fragmentos = []
for ruta in sorted(glob.glob(f"{repo}/[0-9][0-9]-*/teoria.md")):
    carpeta = ruta.split("/")[-2]
    modulo = carpeta[:2]
    titulo_modulo, seccion, subseccion, lineas = "", "", "", []

    def guardar():
        texto = "\n".join(lineas).strip()
        if len(texto) < 80:  # Ignorar encabezados sin contenido
            return
        partes, actual = [], ""
        for parrafo in texto.split("\n\n"):
            if len(actual) + len(parrafo) > MAX_CARACTERES and actual:
                partes.append(actual)
                actual = ""
            actual += parrafo + "\n\n"
        partes.append(actual)
        for parte in partes:
            fragmentos.append({
                "id": f"{modulo}-{len(fragmentos):04d}",
                "modulo": modulo,
                "titulo": " > ".join(t for t in (f"Módulo {modulo}", seccion, subseccion) if t),
                "contenido": parte.strip(),
            })

    for linea in open(ruta, encoding="utf-8"):
        linea = linea.rstrip("\n")
        if linea.startswith("# "):
            titulo_modulo = linea[2:].strip()
        elif linea.startswith("## ") or linea.startswith("### "):
            guardar()
            lineas = []
            if linea.startswith("## "):
                seccion, subseccion = linea[3:].strip(), ""
            else:
                subseccion = linea[4:].strip()
        else:
            lineas.append(linea)
    guardar()

with open("fragmentos.jsonl", "w", encoding="utf-8") as salida:
    for f in fragmentos:
        salida.write(json.dumps(f, ensure_ascii=False) + "\n")

por_modulo = {}
for f in fragmentos:
    por_modulo[f["modulo"]] = por_modulo.get(f["modulo"], 0) + 1
print(f"{len(fragmentos)} fragmentos escritos en fragmentos.jsonl")
print("Por módulo:", dict(sorted(por_modulo.items())))
EOF

python3 fragmentar.py workshop-GCP-Fundamentals
head -c 600 fragmentos.jsonl; echo
```

#### 3.2. Cargar los Fragmentos en BigQuery

```bash
source env.sh

bq load --source_format=NEWLINE_DELIMITED_JSON --replace \
  $PROJECT_ID:$DATASET.fragmentos fragmentos.jsonl \
  id:STRING,modulo:STRING,titulo:STRING,contenido:STRING

bq query --use_legacy_sql=false "
SELECT modulo, COUNT(*) AS fragmentos, ROUND(AVG(LENGTH(contenido))) AS caracteres_promedio
FROM \`$PROJECT_ID.$DATASET.fragmentos\`
GROUP BY modulo ORDER BY modulo"
```

---

### Paso 4: Embeddings y Búsqueda Semántica (10 min)

#### 4.1. Crear los Modelos Remotos
Un **modelo remoto** es un puntero desde BigQuery hacia un modelo de Vertex AI: BigQuery le envía los datos por la conexión y recibe la respuesta.

```bash
source env.sh

# El permiso de la conexión puede tardar 1 o 2 minutos en propagarse: reintentar
for i in $(seq 1 10); do
  bq query --use_legacy_sql=false "
  CREATE OR REPLACE MODEL \`$PROJECT_ID.$DATASET.embeddings\`
  REMOTE WITH CONNECTION \`$PROJECT_ID.us.$CONEXION\`
  OPTIONS(ENDPOINT = '$MODELO_EMBEDDINGS')" > /dev/null 2>&1 && echo "Modelo de embeddings creado" && break
  echo "Intento $i: el permiso de la conexión aún se propaga, reintentando en 20 s..."; sleep 20
done

bq query --use_legacy_sql=false "
CREATE OR REPLACE MODEL \`$PROJECT_ID.$DATASET.gemini\`
REMOTE WITH CONNECTION \`$PROJECT_ID.us.$CONEXION\`
OPTIONS(ENDPOINT = '$MODELO_TEXTO')"
```

#### 4.2. Vectorizar la Base de Conocimiento
Cada fragmento (título + contenido) se convierte en un vector de **768 números**. Usamos `task_type = 'RETRIEVAL_DOCUMENT'` porque son documentos que se van a buscar:

```bash
source env.sh

bq query --use_legacy_sql=false "
CREATE OR REPLACE TABLE \`$PROJECT_ID.$DATASET.fragmentos_vectores\` AS
SELECT id, modulo, titulo, contenido, embedding, status
FROM AI.GENERATE_EMBEDDING(
  MODEL \`$PROJECT_ID.$DATASET.embeddings\`,
  (SELECT id, modulo, titulo, contenido, CONCAT(titulo, '\n\n', contenido) AS content
   FROM \`$PROJECT_ID.$DATASET.fragmentos\`),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality))"

bq query --use_legacy_sql=false "
SELECT COUNT(*) AS fragmentos, COUNTIF(status != '') AS con_error, ANY_VALUE(ARRAY_LENGTH(embedding)) AS dimensiones
FROM \`$PROJECT_ID.$DATASET.fragmentos_vectores\`"
```

#### 4.3. Palabras Clave vs. Significado
Busca la misma idea de dos formas. Primero por **palabras clave**:

```bash
source env.sh

bq query --use_legacy_sql=false "
SELECT titulo FROM \`$PROJECT_ID.$DATASET.fragmentos\`
WHERE LOWER(contenido) LIKE '%encendidos sin usar%'"
```

Ahora por **significado**: la pregunta se vectoriza con `task_type = 'RETRIEVAL_QUERY'` y `VECTOR_SEARCH` devuelve los 5 fragmentos más cercanos por **distancia coseno** (0 = idénticos):

```bash
source env.sh

bq query --use_legacy_sql=false "
SELECT base.titulo, ROUND(distance, 3) AS distancia
FROM VECTOR_SEARCH(
  TABLE \`$PROJECT_ID.$DATASET.fragmentos_vectores\`, 'embedding',
  (SELECT embedding FROM AI.GENERATE_EMBEDDING(MODEL \`$PROJECT_ID.$DATASET.embeddings\`,
     (SELECT '¿Cómo evito que me cobren por recursos que dejé encendidos sin usar?' AS content),
     STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality))),
  'embedding', top_k => 5, distance_type => 'COSINE')
ORDER BY distancia"
```

La búsqueda por palabras clave no devuelve **ninguna fila**: ningún playbook usa esa frase exacta. La búsqueda semántica encuentra secciones de **varios módulos** que hablan de la misma idea con otras palabras: el ciclo de vida de las VM y su costo (Módulo 04), los endpoints y nodos que cobran por hora (Módulo 11), los slots de BigQuery (Módulo 09).

> [!NOTE]
> Con 180 filas, `VECTOR_SEARCH` compara la pregunta contra **todos** los vectores (búsqueda exacta, *brute force*). Con millones de filas crearías un **índice vectorial** (`CREATE VECTOR INDEX`) para búsqueda aproximada, o usarías **Vertex AI Vector Search** si necesitas latencia de milisegundos a gran escala (ver la teoría).

---

### Paso 5: El RAG Completo (10 min)

#### 5.1. Preguntar con Contexto
La consulta une todo el patrón: vectoriza la pregunta, recupera los 3 fragmentos más cercanos, los pega en el *prompt* y le pide a Gemini que responda **solo** con ese contexto y que cite los módulos. Guárdala como script para reutilizarla:

```bash
cd ~/workshop-gcp/lab13 && source env.sh

cat > preguntar.sh << 'EOF'
#!/bin/bash
# Uso: ./preguntar.sh "tu pregunta"
source ~/workshop-gcp/lab13/env.sh
bq query --use_legacy_sql=false --format=json \
  --parameter="pregunta:STRING:$1" "
WITH contexto AS (
  SELECT STRING_AGG(FORMAT('[%s]\n%s', base.titulo, base.contenido), '\n\n---\n\n' ORDER BY distance) AS texto
  FROM VECTOR_SEARCH(
    TABLE \`$PROJECT_ID.$DATASET.fragmentos_vectores\`, 'embedding',
    (SELECT embedding FROM AI.GENERATE_EMBEDDING(MODEL \`$PROJECT_ID.$DATASET.embeddings\`,
       (SELECT @pregunta AS content),
       STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality))),
    'embedding', top_k => 3, distance_type => 'COSINE'))
SELECT result AS respuesta
FROM AI.GENERATE_TEXT(MODEL \`$PROJECT_ID.$DATASET.gemini\`,
  (SELECT CONCAT(
     'Eres el asistente del curso de Google Cloud. Responde en español, en máximo 5 viñetas, ',
     'usando SOLO el contexto. Al final indica entre corchetes los módulos que usaste. ',
     'Si el contexto no alcanza para responder, dilo.\n\nCONTEXTO:\n', texto,
     '\n\nPREGUNTA: ', @pregunta) AS prompt
   FROM contexto),
  STRUCT(0.2 AS temperature, 1024 AS max_output_tokens))" \
  | python3 -c "import json, sys; print(json.load(sys.stdin)[0]['respuesta'])"
EOF
chmod +x preguntar.sh

./preguntar.sh "¿Cómo evito que me cobren por recursos que dejé encendidos sin usar?"
```

La respuesta combina información de varios módulos y termina con las **citas** entre corchetes. `temperature = 0.2` hace la respuesta más predecible: en un asistente factual no queremos creatividad.

#### 5.2. La Prueba de la Alucinación
Haz una pregunta cuya respuesta **solo existe en este curso**. Primero, a Gemini **sin contexto**:

```bash
source env.sh

bq query --use_legacy_sql=false --format=json "
SELECT result AS respuesta
FROM AI.GENERATE_TEXT(MODEL \`$PROJECT_ID.$DATASET.gemini\`,
  (SELECT 'En el laboratorio 10 del curso de Google Cloud, ¿con qué motivo se envía a cuarentena un pago que llega con más de 60 minutos de retraso? Responde en una frase.' AS prompt),
  STRUCT(0.2 AS temperature, 256 AS max_output_tokens))" \
  | python3 -c "import json, sys; print(json.load(sys.stdin)[0]['respuesta'])"
```

Ahora con el RAG:

```bash
cd ~/workshop-gcp/lab13
./preguntar.sh "En el laboratorio 10, ¿con qué motivo se envía a cuarentena un pago que llega con más de 60 minutos de retraso?"
```

Sin contexto, Gemini **inventa** una respuesta que suena razonable. En la corrida de prueba dijo que era «para evitar el procesamiento de transacciones fuera de línea o sospechosas»: no conoce el curso, pero no lo admite. Con el RAG responde el motivo exacto, `EVENTO_TARDIO`, y cita el Módulo 10. Esa es la promesa del RAG: el modelo responde con **tus** datos, actualizados y citables, **sin reentrenarlo**.

#### 5.3. Tu Turno
Prueba tus propias preguntas y observa qué módulos cita:

```bash
cd ~/workshop-gcp/lab13
./preguntar.sh "¿Cuál es la diferencia entre drain y cancel en Dataflow?"
./preguntar.sh "¿Qué es el training-serving skew y cómo lo evito?"
```

---

## 5. Limpieza de Recursos en Google Cloud (Cleanup)

> [!CAUTION]
> **¡PASO OBLIGATORIO!** Los modelos remotos no cobran por existir, pero la conexión mantiene un permiso de Vertex AI en tu proyecto. Bórralo todo.

```bash
# 0. Recuperar las variables del laboratorio
cd ~/workshop-gcp/lab13 && source env.sh

# 1. Modelos remotos y dataset (tablas de fragmentos y vectores)
bq rm -f -m $PROJECT_ID:$DATASET.gemini
bq rm -f -m $PROJECT_ID:$DATASET.embeddings
bq rm -r -f -d $PROJECT_ID:$DATASET

# 2. Permiso de la cuenta de servicio de la conexión y la conexión
gcloud projects remove-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_CONEXION" --role="roles/aiplatform.user" --condition=None --quiet > /dev/null
bq rm -f --connection $PROJECT_ID.us.$CONEXION

# 3. Archivos locales
rm -rf ~/workshop-gcp/lab13/workshop-GCP-Fundamentals ~/workshop-gcp/lab13/fragmentos.jsonl
```

### Auditoría Final de Limpieza
Todas las secciones deben aparecer vacías:

```bash
source ~/workshop-gcp/lab13/env.sh

echo "=== Dataset del Lab 13 ==="
bq ls | grep $DATASET

echo "=== Conexión del Lab 13 ==="
bq ls --connection --location=$BQ_LOCATION | grep $CONEXION

echo "=== Permiso de Vertex AI de la conexión ==="
gcloud projects get-iam-policy $PROJECT_ID --format=json | grep "$SA_CONEXION"
```

---

## 6. Conclusiones

En este laboratorio construiste un asistente de IA generativa con **tus propios datos**:
- Distinguiste en **Model Garden** un modelo como servicio (**Gemini**, pago por token) de uno abierto que se despliega en tu infraestructura (**Gemma**, pago por hora de GPU).
- Convertiste un corpus de documentos en **embeddings** y comprobaste que la **búsqueda semántica** encuentra ideas, no solo palabras.
- Armaste un **RAG** completo en SQL: recuperación con `VECTOR_SEARCH` y generación con Gemini, con citas de la fuente.
- Viste en vivo cómo el contexto recuperado **evita alucinaciones** en preguntas que el modelo no puede saber por sí solo.

---

## 7. Retos Prácticos (Challenges)

1. **Reto 1 — Índice Vectorial**:
   Crea un índice con `CREATE VECTOR INDEX ... OPTIONS(index_type = 'IVF', distance_type = 'COSINE')` sobre `fragmentos_vectores` y revisa su estado en `INFORMATION_SCHEMA.VECTOR_INDEXES`. BigQuery no llena un índice vectorial en tablas de menos de **10 MB**: mide el tamaño de la tabla y explica por qué, con 180 fragmentos, la búsqueda exacta es la opción correcta.

2. **Reto 2 — Tamaño del Fragmento**:
   Cambia `MAX_CARACTERES` en `fragmentar.py` a 800 y vuelve a cargar y vectorizar. ¿Mejoran o empeoran las respuestas de `preguntar.sh`? ¿Por qué un fragmento demasiado corto pierde contexto y uno demasiado largo diluye el tema?

3. **Reto 3 — Más Fuentes**:
   Agrega también los archivos `laboratorio.md` a la base de conocimiento, con un campo `tipo` (`teoria` o `laboratorio`), y modifica el prompt para que la cita indique si la información viene de la teoría o del laboratorio.

---

## 8. Referencias Oficiales

- **Model Garden**: [https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-garden/explore-models](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-garden/explore-models)
- **Modelos Remotos de Gemini en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model)
- **Generar Embeddings con `AI.GENERATE_EMBEDDING`**: [https://docs.cloud.google.com/bigquery/docs/generate-text-embedding](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding)
- **Función `VECTOR_SEARCH`**: [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions#vector_search](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions#vector_search)
- **Búsqueda Vectorial en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/vector-search-intro](https://docs.cloud.google.com/bigquery/docs/vector-search-intro)
- **Permisos para Funciones de IA en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/permissions-for-ai-functions](https://docs.cloud.google.com/bigquery/docs/permissions-for-ai-functions)
- **Precios de IA Generativa en Vertex AI**: [https://cloud.google.com/vertex-ai/generative-ai/pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
