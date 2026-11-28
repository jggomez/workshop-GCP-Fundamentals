# Laboratorio 14: Del Problema a la Nube — El Asistente del Curso, Diseñado por Ti y Construido con IA

- **Duración estimada**: 45 minutos
- **Nivel**: Intermedio-Avanzado / Arquitectura de soluciones
- **Entorno de trabajo**: **Google Cloud Shell** (`gcloud`, `bq`, `curl`) + **Claude Code** con el plugin `senior-dev` y las skills oficiales de Google (`google/skills`)

---

## 1. Objetivo del Laboratorio

Recorrer el método completo de un arquitecto de nube con un caso real, **en este orden**:
1. **Entender el problema** y convertirlo en requisitos.
2. **Diseñar la arquitectura**, justificando cada servicio frente a sus alternativas.
3. **Estimar el costo** con precios oficiales, y dejar que ese número corrija el diseño.
4. **Escribir la especificación**, el contrato con quien construye.
5. **Construir con IA**: Claude Code implementa y despliega lo que dice la especificación.
6. **Verificar con evidencia**: funcionalidad, seguridad y costo real frente al estimado.

> [!IMPORTANT]
> La herramienta de IA aparece hasta el **Paso 5**. Los cuatro primeros pasos son los que hacen que el resultado sea bueno, seguro y barato: el agente construye rápido, pero **las decisiones son tuyas**.

---

## 2. ¿Qué aprenderá el estudiante?

Al finalizar este laboratorio, serás capaz de:
1. Separar **requisitos funcionales** y **no funcionales**, y usar los segundos para elegir servicios.
2. Justificar una arquitectura con una **tabla de decisiones** que diga para qué sirve cada servicio y qué se descartó.
3. Construir una **estimación de costos** con supuestos explícitos y precios oficiales.
4. Redactar una **especificación** con criterios de aceptación verificables.
5. Dirigir a un **agente de IA** (Claude Code + skills) para construir y desplegar, revisando su plan y sus comandos.
6. **Verificar** contra el servicio desplegado, no contra lo que dice el agente.

---

## 3. Estimación de Costos del Laboratorio

> [!TIP]
> **Costo total en Google Cloud: menos de $0.05 USD.** Claude Code se paga aparte, con una suscripción de Claude (Pro o Max) o con créditos de la API de Anthropic. El cálculo del costo **mensual** de la solución es parte del laboratorio (Paso 3).

| Recurso Aprovisionado | Especificación y Cantidad | Precio de Referencia | Costo del Laboratorio |
| :--- | :--- | :--- | :--- |
| **BigQuery + Gemini** | 205 embeddings y unas 10 preguntas | Ver la tabla del Paso 3 | **~$0.02 USD** |
| **Cloud Run** | 1 servicio con escalado a cero, 512 MiB | Capa gratuita mensual | **$0.00 USD** |
| **Cloud Build y Artifact Registry** | 1 o 2 compilaciones (~1 min); imagen de ~200 MB | 2,500 min y 0.5 GB gratis al mes | **$0.00 USD** |
| **TOTAL ESTIMADO** | **Ejecutando la limpieza al finalizar** | — | **< $0.05 USD** |

---

## 4. Paso a Paso del Laboratorio

### Paso 0: Preparar el Entorno Mientras Lees (3 min)

La base de conocimiento del asistente es el RAG en BigQuery del **Lab 13**. Este bloque la recrea con un script y la deja lista en unos 2 minutos, mientras lees el problema:

```bash
mkdir -p ~/workshop-gcp/lab14
cd ~/workshop-gcp/lab14

# Verificación previa: debe existir un proyecto activo en Cloud Shell
export PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
  echo "ERROR: No hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
fi

cat > env.sh << EOF
export PROJECT_ID="$PROJECT_ID"
export REGION="us-central1"
export BQ_LOCATION="US"
export DATASET="lab14_asistente"
export CONEXION="conexion_lab14"
export MODELO_TEXTO="gemini-3.1-flash-lite"
export MODELO_EMBEDDINGS="gemini-embedding-001"
export SERVICIO="asistente-curso"
export SA_APP="sa-asistente-lab14@${PROJECT_ID}.iam.gserviceaccount.com"
export SA_BUILD="sa-build-lab14@${PROJECT_ID}.iam.gserviceaccount.com"
EOF
source env.sh

# El material del curso: es la base de conocimiento y trae la especificación y la app de referencia
git clone --depth 1 https://github.com/jggomez/workshop-GCP-Fundamentals.git curso

# Base RAG en segundo plano (dataset, conexión, modelos remotos y embeddings)
nohup ./curso/14-del-problema-a-la-nube-con-ia/base-rag/preparar_base.sh > base.log 2>&1 &
echo "Preparando la base en segundo plano: revisa luego con 'cat ~/workshop-gcp/lab14/base.log'"
```

> [!NOTE]
> **¿Vienes del Lab 13 sin haberlo limpiado?** No hay conflicto: este laboratorio crea su propia base con otros nombres (`lab14_asistente`, `conexion_lab14`) y con el modelo `gemini-3.1-flash-lite`, que se elige por costo en el Paso 3. Al terminar, ejecuta la limpieza de este laboratorio **y también** la del Lab 13.

---

### Paso 1: El Problema (5 min)

> **Caso.** Este curso de Google Cloud tiene 14 módulos y más de 100 estudiantes. Fuera de clase, los estudiantes repasan y les surgen dudas sobre los temas vistos, por ejemplo:
> - "¿Cuál es la diferencia entre una región y una zona?"
> - "¿Cuándo conviene usar Cloud Run en lugar de GKE?"
> - "¿Cómo evito que me cobren por recursos que ya no uso?"
>
> Las respuestas ya están en el material del curso (los `teoria.md` de cada módulo), pero repartidas en cientos de secciones, y buscarlas a mano toma tiempo. Hoy las dudas le llegan al docente por correo o chat a cualquier hora, y responde lo mismo muchas veces. El curso no tiene presupuesto para infraestructura ni a nadie que administre servidores.
>
> **Se necesita**: un asistente web al que el estudiante le escriba su duda y que responda **con el material del curso**, indicando de qué módulo sale la respuesta para que pueda ir a estudiarlo.

**Antes de pensar en tecnología**, extrae los requisitos. Intenta escribirlos tú y después compara:

| ID | Requisito funcional (qué hace) |
| :--- | :--- |
| RF-1 | El estudiante pregunta en lenguaje natural desde el navegador o el celular |
| RF-2 | La respuesta sale **solo** del material del curso y **cita** el módulo de origen |
| RF-3 | Si el material no tiene la respuesta, lo dice en lugar de inventar |

| ID | Requisito no funcional (cómo de bien) | Por qué |
| :--- | :--- | :--- |
| RNF-1 | Respuesta en **menos de 8 s** | Es una consulta de estudio, no una transacción en tiempo real |
| RNF-2 | **Menos de $5 USD al mes** con 100 estudiantes | Sin presupuesto de infraestructura |
| RNF-3 | **Cero servidores que administrar** | Nadie puede parchar ni vigilar máquinas |
| RNF-4 | **Mínimo privilegio** y nada sensible expuesto | Buenas prácticas del Módulo 02 |
| RNF-5 | Tráfico con **picos** antes de los exámenes y **casi nulo** en vacaciones | Determina el modelo de cobro conveniente |

> [!NOTE]
> Fíjate en que los RF no dicen nada de Cloud Run ni de Gemini. **Los RNF son los que van a elegir los servicios**: con 50 ms de latencia o con un presupuesto de $500 al mes, la arquitectura sería otra.

---

### Paso 2: La Solución y sus Decisiones (10 min)

#### 2.1. La Arquitectura

```mermaid
flowchart LR
    U["👩‍🎓 Estudiante\n(navegador o celular)"] -->|"HTTPS"| RUN["⚡ Cloud Run\nasistente-curso\nFastAPI + página de chat"]
    RUN -->|"1 consulta SQL parametrizada\ncomo sa-asistente-lab14"| BQ["🗄️ BigQuery\nlab14_asistente"]
    subgraph BQ_RAG["RAG dentro de BigQuery"]
        BQ --> EMB["AI.GENERATE_EMBEDDING\n(embedding de la pregunta)"]
        EMB --> VS["VECTOR_SEARCH\ntop 3 en fragmentos_vectores"]
        VS --> GEN["AI.GENERATE_TEXT\nrespuesta con citas"]
    end
    EMB -. "conexión" .-> V["🤖 Vertex AI\ngemini-embedding-001\ngemini-3.1-flash-lite"]
    GEN -. "conexión" .-> V
    GIT["📚 Playbooks del curso\n(teoria.md)"] -->|"preparar_base.sh\n(una vez)"| BQ
```

#### 2.2. ¿Cómo Funciona por Dentro?
La app **no usa ningún framework de RAG** (como LangChain o LlamaIndex). Tiene solo dos piezas: **FastAPI** en Cloud Run, que sirve la página y recibe la pregunta, y **BigQuery**, que hace todo el RAG en **una sola consulta SQL**, como en el Lab 13. Hay dos momentos:

**A. Preparación (una sola vez, con `preparar_base.sh` en el Paso 0)**
1. Se toman los `teoria.md` de los 14 módulos y se cortan en **fragmentos** por sección (unos 200).
2. Cada fragmento se convierte en un **embedding**: un vector de 768 números que representa su significado (`AI.GENERATE_EMBEDDING` con `gemini-embedding-001`).
3. Los fragmentos y sus vectores quedan en la tabla `fragmentos_vectores` de BigQuery: es la **base de conocimiento**.

**B. Cada vez que un estudiante pregunta**
1. El navegador envía la pregunta a `POST /preguntar` en Cloud Run.
2. FastAPI ejecuta **una consulta SQL** en BigQuery, con la pregunta como parámetro. Dentro de esa consulta pasan tres cosas, en orden:
   - **Vectorizar la pregunta** (`AI.GENERATE_EMBEDDING`): la pregunta se convierte en un vector con el mismo modelo.
   - **Recuperar** (`VECTOR_SEARCH`): se buscan los **3 fragmentos** cuyo vector es más parecido al de la pregunta, es decir, los que hablan de lo mismo aunque usen otras palabras.
   - **Generar** (`AI.GENERATE_TEXT` con `gemini-3.1-flash-lite`): Gemini recibe la instrucción "responde usando **solo** este contexto y cita los módulos", los 3 fragmentos y la pregunta.
3. BigQuery devuelve la respuesta y los títulos de los 3 fragmentos (las **fuentes**), y FastAPI se los entrega al navegador como JSON.

Recuperar primero y generar después es lo que evita que Gemini **invente**: solo puede responder con lo que está en los fragmentos, y si no encuentra nada útil dice "No encuentro esa información en el material del curso".

#### 2.3. La Tabla de Decisiones
Para cada necesidad, el servicio elegido, **por qué** y **qué se descartó**. Este es el corazón del laboratorio: discútanlo en grupo antes de seguir.

| Necesidad | Servicio elegido | Por qué (requisito que cumple) | Alternativas descartadas y por qué |
| :--- | :--- | :--- | :--- |
| **Ejecutar la app web** | **Cloud Run** (Módulo 05) | Sin servidores (RNF-3); **escala a cero** y cobra por uso, ideal para picos y vacaciones (RNF-5); HTTPS incluido | **GKE**: un clúster que administrar y pagar 24/7. **VM**: parches y costo fijo. **Cloud Run functions**: viable, pero queremos servir también la página web |
| **Buscar los fragmentos relevantes** | **`VECTOR_SEARCH` en BigQuery** (Módulo 13) | Los datos ya viven en BigQuery; con ~200 fragmentos una búsqueda exacta es instantánea; se paga por consulta (RNF-2) | **Vertex AI Vector Search**: nodos encendidos que cobran por hora, pensado para millones de vectores. **AlloyDB + pgvector**: otra base de datos que operar |
| **Generar la respuesta** | **Gemini 3.1 Flash Lite** como modelo remoto de BigQuery | Respuestas cortas a partir de un contexto ya recuperado: un modelo pequeño basta, y es **6 veces más barato** que Gemini 3.5 Flash (Paso 3) | **Gemini 3.5 Flash**: mejor razonamiento, pero se sale del presupuesto. **Gemma autodesplegado**: una GPU 24/7 (Módulo 13) |
| **Orquestar el RAG** | **Una sola consulta SQL** en BigQuery (`AI.GENERATE_EMBEDDING` → `VECTOR_SEARCH` → `AI.GENERATE_TEXT`), sin framework | Menos código y menos piezas: la app no maneja vectores ni llama a la API de Gemini directamente; los datos no salen de BigQuery | **LangChain o LlamaIndex** en la app: más dependencias y código para un flujo de tres pasos. **Vertex AI RAG Engine**: RAG administrado, útil con muchos documentos y formatos (PDF, Drive), pero agrega otro servicio cuando los datos ya están en BigQuery |
| **Identidad de la app** | **Cuenta de servicio dedicada** `sa-asistente-lab14` con 3 roles de BigQuery | Mínimo privilegio (RNF-4): solo puede leer el dataset y ejecutar consultas | **Cuenta de Compute por defecto**: compartida por todo el proyecto y con más permisos de los necesarios |
| **Construir la imagen** | **`gcloud run deploy --source`** (Cloud Build + Artifact Registry) con una **cuenta de compilación dedicada** `sa-build-lab14` | Sin Dockerfile que mantener: el *buildpack* detecta Python; la compilación también usa mínimo privilegio | Construir y subir la imagen a mano: más pasos para el mismo resultado |
| **Acceso de los estudiantes** | **Servicio público** (`--allow-unauthenticated`) con `max-instances=1` | Es material público del curso; `max-instances` **pone techo al costo** si alguien abusa | **IAP o Firebase Auth**: lo correcto con datos privados (Reto 1) |

> [!TIP]
> Esta tabla es, en la práctica, un conjunto de **ADR** (teoría §3.1). Si dentro de un año el curso tiene un millón de fragmentos, la fila de `VECTOR_SEARCH` dice exactamente qué revisar.

---

### Paso 3: Estimación de Costos (5 min)

**Supuestos**, medidos en la corrida de prueba de este laboratorio:
- 100 estudiantes × 10 preguntas por semana ≈ **4,300 preguntas al mes**.
- Por pregunta: unos **1,000 tokens de entrada** (instrucciones, 3 fragmentos y la pregunta) y unos **250 de salida**.
- Por pregunta, BigQuery factura **31.5 MB** (el mínimo es de 10 MB por cada tabla y modelo que lee la consulta).
- Cloud Run: unos 4 s de CPU por pregunta.

Precios oficiales (API del catálogo de Cloud Billing, noviembre de 2026):

| Servicio | Unidad de cobro | Cálculo mensual | Costo / mes |
| :--- | :--- | :--- | :--- |
| **Gemini 3.1 Flash Lite** | $0.25 / M tokens de entrada; $1.50 / M de salida | 4.3 M × $0.25 + 1.08 M × $1.50 | **~$2.69** |
| *Si fuera Gemini 3.5 Flash* | *$1.50 / M de entrada; $9.00 / M de salida* | *4.3 M × $1.50 + 1.08 M × $9.00* | ***~$16.17*** ❌ |
| **Embeddings de las preguntas** | Por token de entrada | 4,300 × ~25 tokens ≈ 0.1 M tokens | **< $0.02** |
| **BigQuery** | $6.25 / TiB procesado; **1 TiB gratis al mes** | 4,300 × 31.5 MB ≈ 135 GB | **$0.00** (sin capa gratuita: ~$0.84) |
| **Cloud Run** | Por vCPU-segundo y GiB-segundo; **180,000 vCPU-s y 2 M de peticiones gratis al mes** | 4,300 × 4 s ≈ 17,200 vCPU-s | **$0.00** |
| **Cloud Build + Artifact Registry** | 2,500 min de compilación y 0.5 GB gratis al mes | Unos pocos despliegues de ~1 min; imagen de ~200 MB | **$0.00** |
| **TOTAL** | | | **~$2.70 / mes** ✅ (RNF-2: < $5) |

> [!IMPORTANT]
> **El costo decidió el modelo.** Con Gemini 3.5 Flash la solución costaría unos $16 al mes y no cumpliría RNF-2. Por eso la tabla del Paso 2 elige Flash Lite: es la flecha "¿se pasa del presupuesto?" de la teoría, de vuelta a la arquitectura, **antes** de escribir código.

---

### Paso 4: La Especificación (5 min)

Todo lo anterior se condensa en dos archivos, el **contrato** que recibirá el agente:
- [`spec.md`](./spec.md): problema, arquitectura decidida, alcance y fuera de alcance, requisitos no funcionales como reglas, y **criterios de aceptación** verificables.
- [`DESIGN.md`](./DESIGN.md): el **diseño de la interfaz** (colores, tipografía, componentes y estados). Sigue el formato abierto `DESIGN.md` de Google (tokens en YAML + 8 secciones), que entienden tanto el agente como herramientas de diseño como Stitch. Sin él, cada agente inventaría una interfaz distinta; con él, el resultado es predecible y atractivo.

Ábrelos y léelos completos:

```bash
cd ~/workshop-gcp/lab14
for ARCHIVO in spec.md DESIGN.md; do
  cloudshell edit curso/14-del-problema-a-la-nube-con-ia/$ARCHIVO 2>/dev/null || cat curso/14-del-problema-a-la-nube-con-ia/$ARCHIVO
done
```

Fíjate en tres cosas:
- La sección **2** fija los servicios, los nombres de los recursos y los roles exactos, y describe paso a paso el **flujo de una pregunta** (el mismo de la sección 2.2 de este lab): el agente **no** debe elegir otros servicios ni agregar un framework de RAG.
- La sección **3** dice qué queda **fuera de alcance**: sin esto, un agente tiende a agregar inicio de sesión, historial y otras cosas que nadie pidió.
- La sección **6** dice cómo sabremos que terminó: son las pruebas del Paso 6.
- En `DESIGN.md`, la sección **Components** describe cada pantalla y cada estado (bienvenida, cargando, sin información, error). La regla de *Do's and Don'ts* "nunca `innerHTML` con el texto del modelo" es **seguridad**, no estética.

---

### Paso 5: Construir con Claude Code (12 min)

#### 5.1. Comprobar la Base de Conocimiento

```bash
cat ~/workshop-gcp/lab14/base.log
```

La última línea debe decir `Base de conocimiento lista`, con unos 200 fragmentos de 14 módulos y `con_error = 0`.

#### 5.2. Instalar Claude Code, el Kit `senior-dev` y las Skills de Google
Se instala en un directorio nuevo, que solo tiene la especificación y el diseño:

```bash
cd ~/workshop-gcp/lab14 && source env.sh
mkdir -p asistente && cp curso/14-del-problema-a-la-nube-con-ia/{spec.md,DESIGN.md} asistente/
cd asistente && git init -q

# Claude Code (instalador oficial)
curl -fsSL https://claude.ai/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"

# Plugin senior-dev: orquestador, plan antes del código, TDD, QA y revisión
claude plugin marketplace add jggomez/expert-ai-developer-skills
claude plugin install senior-dev@expert-ai-developer-skills

# Skills oficiales de Google para este proyecto: Cloud Run, BigQuery AI, Gemini y gcloud
npx -y skills add google/skills --skill cloud-run-basics --skill bigquery-ai-ml \
  --skill gemini-api --skill gcloud -a claude-code -y
ls .claude/skills
```

> [!NOTE]
> La primera vez que ejecutes `claude`, te pedirá iniciar sesión: copia la URL en tu navegador, autoriza y pega el código en Cloud Shell. Necesitas una cuenta de Claude (Pro o Max) o una API key de Anthropic.

#### 5.3. Un Solo Prompt: la Especificación Hace el Resto

```bash
cd ~/workshop-gcp/lab14/asistente && source ../env.sh
claude --agent senior-dev:senior-dev-orchestrator
```

Dentro de Claude Code, pega este prompt:

```text
Construye y despliega la aplicación que describe spec.md, siguiéndola al pie de la letra.
La interfaz debe seguir exactamente DESIGN.md (tokens, componentes y estados).
Los valores del proyecto (PROJECT_ID, REGION, DATASET, SERVICIO, SA_APP y SA_BUILD) están en ../env.sh.
La base de conocimiento de BigQuery ya existe: no la modifiques.
Antes de escribir código, muéstrame tu plan y espera mi aprobación.
Al final, verifica cada criterio de aceptación de la sección 6 contra el servicio desplegado y muéstrame la evidencia.
```

Durante la construcción, tu papel es el de **revisor**:

| Punto de control | Qué revisar antes de aprobar |
| :--- | :--- |
| **El plan** | ¿Respeta la arquitectura de la sección 2 y el diseño de `DESIGN.md`? ¿Agrega algo fuera de alcance? |
| **Las pruebas** | ¿Cubren RNF-1 (la pregunta como parámetro) y RNF-2 (validación)? ¿Pasan? |
| **Los comandos de `gcloud`** | ¿Usa las cuentas de servicio dedicadas y **solo** los roles de la especificación? ¿Pone `max-instances=1`? |
| **El final** | ¿Te mostró la URL y la evidencia de cada criterio? |

> [!TIP]
> Observa qué skills usa el agente: las de `google/skills` le dan la guía **actual** de Cloud Run y BigQuery, en lugar de lo que recuerde de su entrenamiento. El orquestador `senior-dev` es el que exige plan, pruebas y verificación antes de dar el trabajo por terminado.

#### 5.4. Plan B: Desplegar la App de Referencia
Si no tienes Claude Code o el tiempo no alcanza, este bloque despliega la app de referencia: es lo que se obtiene a partir de la misma especificación. Hace exactamente lo que debería hacer el agente:

```bash
cd ~/workshop-gcp/lab14 && source env.sh
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# Identidades con mínimo privilegio: una para la app y otra para compilar
gcloud iam service-accounts create sa-asistente-lab14 --display-name="Asistente del curso (Lab 14)"
gcloud iam service-accounts create sa-build-lab14 --display-name="Compilación del Lab 14"
for i in $(seq 1 10); do
  gcloud iam service-accounts describe $SA_BUILD > /dev/null 2>&1 && break
  echo "Intento $i: las cuentas de servicio aún se propagan, reintentando en 5 s..."; sleep 5
done
for ROL in roles/bigquery.jobUser roles/bigquery.connectionUser; do
  gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_APP" --role="$ROL" --condition=None --quiet > /dev/null
done
bq query --use_legacy_sql=false "
GRANT \`roles/bigquery.dataViewer\` ON SCHEMA \`$PROJECT_ID.$DATASET\` TO 'serviceAccount:$SA_APP'"
gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_BUILD" --role="roles/run.builder" --condition=None --quiet > /dev/null

# Compilar desde el código fuente y desplegar (reintenta si los permisos aún se propagan)
cd curso/14-del-problema-a-la-nube-con-ia/app-referencia
for i in 1 2 3; do
  gcloud run deploy $SERVICIO --source . --region=$REGION \
    --service-account=$SA_APP --build-service-account=projects/$PROJECT_ID/serviceAccounts/$SA_BUILD \
    --allow-unauthenticated --max-instances=1 --memory=512Mi \
    --set-env-vars=PROJECT_ID=$PROJECT_ID,DATASET=$DATASET --quiet && break
  echo "Intento $i: reintentando en 30 s (propagación de permisos)..."; sleep 30
done
```

> [!WARNING]
> **¿Por qué `--build-service-account`?** En proyectos nuevos, la compilación usa por defecto la cuenta de servicio de Compute, que ya **no** recibe permisos amplios automáticamente. Sin una cuenta de compilación con `roles/run.builder`, el despliegue falla con `Build failed because the default service account is missing required IAM permissions`. Lo correcto no es darle más permisos a la cuenta compartida, sino usar una **dedicada**.

---

### Paso 6: Verificación con Evidencia (8 min)

"El agente dice que terminó" **no** es una verificación. Comprueba los criterios de aceptación de la especificación contra el **servicio desplegado**:

```bash
cd ~/workshop-gcp/lab14 && source env.sh
export URL=$(gcloud run services describe $SERVICIO --region=$REGION --format="value(status.url)")
echo "URL del asistente: $URL"

preguntar() {
  curl -s -w "\n   -> HTTP %{http_code} en %{time_total} s\n" -X POST "$URL/preguntar" \
    -H "Content-Type: application/json" -d "{\"pregunta\": \"$1\"}"
}

echo "=== CA-1: salud ===";                       curl -s "$URL/salud"; echo
echo "=== CA-2 y CA-6: pregunta del curso ===";    preguntar "¿Cuándo conviene usar Cloud Run en lugar de GKE?"
echo "=== CA-3: pregunta fuera del curso ===";     preguntar "¿Quién ganó el mundial de 2022?"
echo "=== CA-4: pregunta vacía (debe dar 422) ==="; preguntar ""
```

**CA-8**: abre la URL en el navegador y en el celular. Prueba una de las preguntas de ejemplo y compara la página con `DESIGN.md`: bienvenida, burbujas, viñetas como lista, fuentes como píldoras y modo oscuro.

#### 6.1. Seguridad: ¿Qué Permisos Tiene Realmente la App?

```bash
source ~/workshop-gcp/lab14/env.sh

echo "=== CA-5: roles de la app en el proyecto (deben ser solo jobUser y connectionUser) ==="
gcloud projects get-iam-policy $PROJECT_ID --flatten="bindings[].members" \
  --filter="bindings.members:serviceAccount:$SA_APP" --format="value(bindings.role)"

echo "=== Permisos sobre el dataset (debe aparecer dataViewer para la app) ==="
bq query --use_legacy_sql=false "
SELECT object_name AS dataset, privilege_type AS rol, grantee AS cuenta
FROM \`$PROJECT_ID.region-us\`.INFORMATION_SCHEMA.OBJECT_PRIVILEGES
WHERE object_name = '$DATASET' AND grantee LIKE '%sa-asistente-lab14%'"

echo "=== ¿Quién puede invocar el servicio? (allUsers = público, previsto en la especificación) ==="
gcloud run services get-iam-policy $SERVICIO --region=$REGION --format="value(bindings.members)"
```

#### 6.2. Costo: Real vs. Estimado

```bash
source ~/workshop-gcp/lab14/env.sh

bq query --use_legacy_sql=false "
SELECT COUNT(*) AS consultas,
       ROUND(SUM(total_bytes_billed) / 1e6 / COUNT(*), 1) AS mb_facturados_por_pregunta,
       ROUND(SUM(total_bytes_billed) / POW(1024, 4) * 6.25, 4) AS usd_sin_capa_gratuita
FROM \`region-us\`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
  AND user_email = '$SA_APP'"
```

Compara los **MB por pregunta** con el supuesto del Paso 3 (31.5 MB; en la corrida de prueba salió exactamente eso). Si coincide, la estimación mensual es confiable. Si no, corrige el supuesto, que es justamente para lo que sirve medir.

> [!NOTE]
> Para el costo de **Gemini**, revisa **Billing → Reports** filtrando por el servicio Vertex AI. Los cargos aparecen con unas horas de retraso. Para no llevarse sorpresas en un proyecto real, crea un **presupuesto con alertas** (Reto 3).

---

## 5. Limpieza de Recursos en Google Cloud (Cleanup)

> [!CAUTION]
> **¡PASO OBLIGATORIO!** El servicio de Cloud Run es público: bórralo para que nadie más genere consultas a Gemini con tu proyecto. `gcloud run deploy --source` creó además un repositorio en Artifact Registry y un bucket de Cloud Storage que también hay que borrar.

```bash
# 0. Recuperar las variables del laboratorio
cd ~/workshop-gcp/lab14 && source env.sh

# 1. Servicio de Cloud Run (lo público)
gcloud run services delete $SERVICIO --region=$REGION --quiet

# 2. Lo que creó --source: imagen en Artifact Registry y bucket con el código fuente
gcloud artifacts repositories delete cloud-run-source-deploy --location=$REGION --quiet
gcloud storage rm --recursive gs://run-sources-${PROJECT_ID}-${REGION}

# 3. Cuentas de servicio y sus permisos
for ROL in roles/bigquery.jobUser roles/bigquery.connectionUser; do
  gcloud projects remove-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_APP" --role="$ROL" --condition=None --quiet > /dev/null
done
gcloud projects remove-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_BUILD" --role="roles/run.builder" --condition=None --quiet > /dev/null
gcloud iam service-accounts delete $SA_APP --quiet
gcloud iam service-accounts delete $SA_BUILD --quiet

# 4. Base de conocimiento: dataset con los modelos remotos, permiso y conexión
source env.sh
bq rm -r -f -d $PROJECT_ID:$DATASET
gcloud projects remove-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_CONEXION" --role="roles/aiplatform.user" --condition=None --quiet > /dev/null
bq rm -f --connection $PROJECT_ID.us.$CONEXION

# 5. Archivos locales (incluye el repositorio clonado y la app que construyó el agente)
cd ~ && rm -rf ~/workshop-gcp/lab14
```

> [!NOTE]
> Si usaste el plan B, el paso 3 borra las cuentas que creó el bloque. Si construiste con Claude Code y el agente creó recursos con otros nombres, revísalos en la auditoría y bórralos también.

### Auditoría Final de Limpieza
Todas las secciones deben aparecer vacías:

```bash
export PROJECT_ID=$(gcloud config get-value project 2>/dev/null)

echo "=== Servicios de Cloud Run ==="
gcloud run services list --region=us-central1 --format="value(metadata.name)" | grep asistente

echo "=== Repositorios de Artifact Registry y buckets del despliegue ==="
gcloud artifacts repositories list --location=us-central1 --format="value(name)" | grep cloud-run-source-deploy
gcloud storage buckets list --format="value(name)" | grep run-sources

echo "=== Cuentas de servicio del Lab 14 ==="
gcloud iam service-accounts list --format="value(email)" | grep lab14

echo "=== Dataset y conexión del Lab 14 ==="
bq ls | grep lab14_asistente
bq ls --connection --location=US --project_id=$PROJECT_ID | grep conexion_lab14
echo "=== Auditoría terminada ==="
```

---

## 6. Conclusiones

- **El problema y los requisitos no funcionales eligieron la arquitectura**, no la moda: sin servidores, escalado a cero, pago por uso y mínimo privilegio.
- **La estimación de costos cambió el diseño antes del código**: Gemini 3.5 Flash no cabía en el presupuesto y Flash Lite sí, unas 6 veces más barato.
- **La especificación convirtió al agente de IA en un equipo de desarrollo disciplinado**: construyó lo decidido, con pruebas, y sin agregar lo que estaba fuera de alcance.
- **La verificación con evidencia** cerró el ciclo en tres dimensiones: funcionalidad, seguridad y costo real frente al estimado.
- Este es el oficio que integra todo el curso: **IAM, redes, contenedores, BigQuery e IA** (Módulos 01 a 13), puestos al servicio de un problema real.

---

## 7. Retos Prácticos (Challenges)

1. **Reto 1 — Solo Estudiantes del Curso**:
   Actualiza **primero** `spec.md` para que el servicio exija autenticación (por ejemplo, con IAP o Firebase Auth) y agrega el criterio de aceptación correspondiente. Después pídele a Claude Code que implemente el cambio a partir de la especificación. ¿Qué filas de la tabla de decisiones cambian?

2. **Reto 2 — Diez Veces Más Estudiantes**:
   Rehaz la estimación del Paso 3 para 1,000 estudiantes. ¿Sigue cabiendo BigQuery en la capa gratuita? ¿Cuánto costaría con Gemini 3.5 Flash? ¿En qué punto conviene un índice vectorial o Vertex AI Vector Search? Escríbelo como un ADR.

3. **Reto 3 — Que la Factura No Sorprenda**:
   Crea en **Billing → Budgets & alerts** un presupuesto mensual de $5 USD con alertas al 50%, 90% y 100%, y agrégalo a la especificación como requisito operativo.

---

## 8. Referencias Oficiales

- **Desplegar en Cloud Run desde el código fuente**: [https://docs.cloud.google.com/run/docs/deploying-source-code](https://docs.cloud.google.com/run/docs/deploying-source-code)
- **Cuenta de servicio de compilación en Cloud Run**: [https://docs.cloud.google.com/run/docs/configuring/services/build-service-account](https://docs.cloud.google.com/run/docs/configuring/services/build-service-account)
- **Precios de Cloud Run**: [https://cloud.google.com/run/pricing](https://cloud.google.com/run/pricing)
- **Precios de la IA generativa en Vertex AI**: [https://cloud.google.com/vertex-ai/generative-ai/pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- **API del catálogo de Cloud Billing**: [https://docs.cloud.google.com/billing/v1/how-tos/catalog-api](https://docs.cloud.google.com/billing/v1/how-tos/catalog-api)
- **Presupuestos y alertas**: [https://docs.cloud.google.com/billing/docs/how-to/budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets)
- **Configurar Claude Code**: [https://code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup)
- **Skills oficiales de Google (`google/skills`)**: [https://github.com/google/skills](https://github.com/google/skills)
- **Senior AI Dev Kit (plugin `senior-dev`)**: [https://github.com/jggomez/expert-ai-developer-skills](https://github.com/jggomez/expert-ai-developer-skills)
