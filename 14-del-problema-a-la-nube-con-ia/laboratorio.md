# Laboratorio 14: Del Problema a la Nube — El Asistente del Curso, Diseñado por Ti y Construido con IA

- **Duración estimada**: 45 minutos
- **Nivel**: Intermedio-Avanzado / Arquitectura de soluciones
- **Entorno de trabajo**: **Google Cloud Shell** (`gcloud`, `bq`, `curl`) + **Claude Code** con el plugin `senior-dev` y las skills oficiales de Google (`google/skills`)

---

## 1. Objetivo del Laboratorio

Construir **desde cero** un asistente tipo chat para el curso, recorriendo el método completo de un arquitecto de nube **en este orden**:
1. **Entender el problema** y escribirlo como **historias de usuario** con criterios de aceptación, **restricciones** y **atributos de calidad**.
2. **Diseñar la arquitectura**, registrando cada decisión con sus alternativas y cuándo revisarla.
3. **Estimar el costo** con precios oficiales, y dejar que ese número corrija el diseño.
4. **Escribir la especificación**, el contrato con quien construye, incluida la estructura del proyecto.
5. **Construir con IA**: Claude Code implementa, carga la base de conocimiento y despliega lo que dice la especificación.
6. **Verificar con evidencia**: cada criterio de aceptación y cada atributo de calidad, contra el servicio desplegado.

> [!IMPORTANT]
> La herramienta de IA aparece hasta el **Paso 5**. Los cuatro primeros pasos son los que hacen que el resultado sea bueno, seguro y barato: el agente construye rápido, pero **las decisiones son tuyas**.

---

## 2. ¿Qué aprenderá el estudiante?

Al finalizar este laboratorio, serás capaz de:
1. Escribir **historias de usuario** con criterios de aceptación verificables (*Dado / Cuando / Entonces*).
2. Distinguir **restricciones** (se cumplen, no se negocian) de **atributos de calidad** (se diseñan y se miden): latencia, escalabilidad, disponibilidad, seguridad y costo.
3. Registrar **decisiones de arquitectura** con las alternativas descartadas y la condición que obligaría a revisarlas.
4. Construir una **estimación de costos** con supuestos explícitos y precios oficiales.
5. Dirigir a un **agente de IA** con una especificación que fija la arquitectura, el contrato de la API y la estructura de carpetas.
6. **Verificar** contra el servicio desplegado, no contra lo que dice el agente.

---

## 3. Estimación de Costos del Laboratorio

> [!TIP]
> **Costo total en Google Cloud: menos de $0.10 USD.** Claude Code se paga aparte, con una suscripción de Claude (Pro o Max) o con créditos de la API de Anthropic. El cálculo del costo **mensual** de la solución es parte del laboratorio (Paso 3).

| Recurso Aprovisionado | Especificación y Cantidad | Precio de Referencia | Costo del Laboratorio |
| :--- | :--- | :--- | :--- |
| **BigQuery + Gemini** | ~217 embeddings y unos 40 mensajes (incluye la prueba de carga) | Ver la tabla del Paso 3 | **~$0.05 USD** |
| **Cloud Run** | 1 servicio con escalado a cero, 512 MiB | Capa gratuita mensual | **$0.00 USD** |
| **Cloud Build y Artifact Registry** | 1 o 2 compilaciones (~1.5 min); imagen de ~200 MB | 2,500 min y 0.5 GB gratis al mes | **$0.00 USD** |
| **TOTAL ESTIMADO** | **Ejecutando la limpieza al finalizar** | — | **< $0.10 USD** |

---

## 4. Paso a Paso del Laboratorio

### Paso 0: Preparar el Entorno (2 min)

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

# El material del curso: es la fuente de la base de conocimiento y trae la especificación y la app de referencia
git clone --depth 1 https://github.com/jggomez/workshop-GCP-Fundamentals.git curso
ls curso/14-del-problema-a-la-nube-con-ia
```

---

### Paso 1: El Problema, Convertido en Requisitos (7 min)

> **Caso.** Este curso de Google Cloud tiene 14 módulos y más de 100 estudiantes. Fuera de clase, los estudiantes repasan y les surgen dudas sobre los temas vistos, por ejemplo:
> - "¿Cuál es la diferencia entre una región y una zona?"
> - "¿Cuándo conviene usar Cloud Run en lugar de GKE?"
> - "¿Cómo evito que me cobren por recursos que ya no uso?"
>
> Las respuestas ya están en el material del curso (los `teoria.md` de cada módulo), pero repartidas en cientos de secciones, y buscarlas a mano toma tiempo. Hoy las dudas le llegan al docente por correo o chat a cualquier hora, y responde lo mismo muchas veces. El curso no tiene presupuesto para infraestructura ni a nadie que administre servidores.
>
> **Se necesita**: un asistente web **tipo chat**, que salude, entienda preguntas de seguimiento y responda **con el material del curso**, indicando de qué módulo sale la respuesta para que el estudiante pueda ir a estudiarlo.

**Antes de pensar en tecnología**, escribe los requisitos. Intenta hacerlo tú y después compara con lo que sigue.

#### 1.1. Historias de Usuario
Una historia de usuario dice **quién** necesita **qué** y **para qué**. Sus **criterios de aceptación** dicen cómo sabremos que está terminada, en formato *Dado / Cuando / Entonces*. Por ejemplo, la historia que convierte al asistente en un chat:

> **HU-02. Conversar con naturalidad.** *Como* estudiante, *quiero* saludar y hacer preguntas de seguimiento sin repetir el contexto, *para* que se sienta como hablar con un tutor.
> - **CA-03**: *Cuando* escribo "hola", *entonces* el asistente saluda en máximo 2 frases, ofrece ayuda con el curso y **no** muestra fuentes.
> - **CA-04**: *Dado* que acabo de preguntar por Cloud Run, *cuando* escribo "¿y cuánto cuesta?", *entonces* la respuesta habla del costo **de Cloud Run** y cita los módulos.
> - **CA-05**: *Cuando* pulso "Nueva conversación" o recargo la página, *entonces* el asistente olvida la conversación. Nada se guarda en el servidor.

Las seis historias del sistema (los criterios completos están en la sección 2 de [`spec.md`](./spec.md)):

| Historia | Usuario | Lo esencial de sus criterios de aceptación |
| :--- | :--- | :--- |
| **HU-01** Preguntar sobre un tema del curso | Estudiante | Máximo 5 viñetas en español que citan el módulo; fuentes como píldoras, solo de los módulos citados |
| **HU-02** Conversar con naturalidad | Estudiante | Responde al saludo sin fuentes; entiende seguimientos; "Nueva conversación" olvida todo |
| **HU-03** No inventar | Docente | Fuera del material: `No encuentro esa información en el material del curso.` y sin fuentes |
| **HU-04** Usar el chat en cualquier pantalla | Estudiante | Cumple `DESIGN.md` a 375 y 1280 px, en modo claro y oscuro; mensaje vacío o de más de 500 caracteres → 422 |
| **HU-05** Cargar el material del curso | Docente | Un comando crea la base: ~200 fragmentos de 14 módulos, 0 errores, y se puede repetir sin duplicar |
| **HU-06** Operar sin sorpresas | Docente | `GET /api/salud`; un registro por mensaje con el tipo y el tiempo, **sin** el texto del estudiante |

#### 1.2. Restricciones: lo que no se negocia
| ID | Restricción | De dónde sale |
| :--- | :--- | :--- |
| R-02 | **Menos de $5 USD al mes** con 100 estudiantes | No hay presupuesto de infraestructura |
| R-03 | **Cero servidores que administrar** | Nadie puede parchar ni vigilar máquinas |
| R-04 | RAG dentro de BigQuery, **sin frameworks de RAG** | El curso ya enseñó BigQuery (Módulo 09) y queremos pocas piezas |
| R-08 | **Mínimo privilegio**: cuentas de servicio dedicadas con roles exactos | Buenas prácticas del Módulo 02 |
| R-09 | **Privacidad**: la conversación no se guarda en ningún servidor | Son dudas de estudiantes, no hace falta conservarlas |

#### 1.3. Atributos de Calidad: lo que se diseña y se mide
Un atributo de calidad no es un deseo ("que sea rápido") sino un **escenario medible**: un estímulo, la respuesta esperada y una medida.

| ID | Atributo | Escenario medible |
| :--- | :--- | :--- |
| AQ-1 | **Latencia** | Un estudiante envía un mensaje → respuesta completa en **menos de 8 s** |
| AQ-2 | **Escalabilidad** | 20 estudiantes escriben a la vez la noche antes del examen → **0 errores** y todas las respuestas en **menos de 20 s** |
| AQ-3 | **Disponibilidad** | Objetivo del **99 % mensual**; tras horas sin uso, la primera respuesta en **menos de 15 s**; si falla BigQuery, un mensaje en español y se puede reintentar **sin perder la conversación** |
| AQ-4 | **Seguridad** | Un `'; DROP TABLE x; --` o un `<script>` se tratan como **texto**; un error interno no muestra detalles |
| AQ-5 | **Costo** | Si alguien abusa del servicio público, el gasto tiene **techo**; lo medido por mensaje coincide con lo estimado |
| AQ-6 | **Observabilidad** | El docente puede contar las preguntas sin respuesta **sin leer** las conversaciones |
| AQ-7 | **Mantenibilidad** | Cambiar el prompt o el modelo toca **un solo archivo** y las pruebas dicen si algo se rompió |

> [!NOTE]
> Fíjate en que las historias no dicen nada de Cloud Run ni de Gemini. **Las restricciones descartan opciones y los atributos de calidad eligen entre las que quedan**. Con 50 ms de latencia o con un presupuesto de $500 al mes, la arquitectura sería otra.

---

### Paso 2: La Solución y sus Decisiones (9 min)

#### 2.1. La Arquitectura

```mermaid
flowchart LR
    U["👩‍🎓 Estudiante\nnavegador o celular\n(recuerda los últimos 6 mensajes)"] -->|"HTTPS\nPOST /api/chat"| RUN["⚡ Cloud Run\nasistente-curso\nFastAPI: frontend + API\n(sin estado)"]
    RUN -->|"1 consulta SQL parametrizada\ncomo sa-asistente-lab14"| BQ["🗄️ BigQuery\nlab14_asistente"]
    subgraph BQ_RAG["RAG dentro de BigQuery"]
        BQ --> EMB["AI.GENERATE_EMBEDDING\n(vector de la búsqueda)"]
        EMB --> VS["VECTOR_SEARCH\ntop 3 en fragmentos_vectores"]
        VS --> GEN["AI.GENERATE_TEXT\nrespuesta con citas"]
    end
    EMB -. "conexión" .-> V["🤖 Vertex AI\ngemini-embedding-001\ngemini-3.1-flash-lite"]
    GEN -. "conexión" .-> V
    DOC["👨‍🏫 Docente"] -->|"ingesta/preparar_base.sh\n(una vez o al cambiar el material)"| BQ
    GIT["📚 teoria.md\nde los 14 módulos"] --> DOC
```

#### 2.2. ¿Cómo Funciona por Dentro?
La app **no usa ningún framework de RAG** (como LangChain o LlamaIndex). Tiene dos piezas: **FastAPI** en Cloud Run, que sirve la página y recibe los mensajes, y **BigQuery**, que hace todo el RAG en **una sola consulta SQL**. Hay dos momentos:

**A. Ingesta (HU-05: una vez, o cuando cambia el material)**
1. Se toman los `teoria.md` de los 14 módulos y se cortan en **fragmentos** por sección (unos 200), con títulos como `Módulo 05 > 3. Google Cloud Run`.
2. Cada fragmento se convierte en un **embedding**: un vector de 768 números que representa su significado (`AI.GENERATE_EMBEDDING` con `gemini-embedding-001`).
3. Los fragmentos y sus vectores quedan en la tabla `fragmentos_vectores`: es la **base de conocimiento**.

**B. Cada vez que el estudiante escribe**
1. El navegador envía a `POST /api/chat` el mensaje **y los últimos 6 mensajes** de la conversación. El servidor no guarda nada: la memoria la trae cada petición.
2. FastAPI arma el **texto de búsqueda**: la pregunta anterior más la actual. Así, "¿y cuánto cuesta?" busca sobre Cloud Run y no sobre cualquier cosa.
3. FastAPI ejecuta **una consulta SQL** con todo como parámetros. Dentro de esa consulta:
   - **Vectorizar** la búsqueda (`AI.GENERATE_EMBEDDING`).
   - **Recuperar** (`VECTOR_SEARCH`) los **3 fragmentos** con el vector más parecido, es decir, los que hablan de lo mismo aunque usen otras palabras.
   - **Generar** (`AI.GENERATE_TEXT` con `gemini-3.1-flash-lite`). Gemini recibe las instrucciones, los 3 fragmentos, la conversación previa y el mensaje. Las instrucciones dicen:
     - a un saludo, responde con cordialidad y sin fuentes;
     - a una pregunta del curso, responde **solo** con el contexto y cita los módulos;
     - si no encuentras la respuesta, di "No encuentro esa información en el material del curso".
4. FastAPI clasifica la respuesta (`curso`, `conversacion` o `sin_informacion`) y devuelve como fuentes solo los fragmentos de los módulos que la respuesta cita.

Recuperar primero y generar después es lo que evita que Gemini **invente**: solo puede responder con lo que está en los fragmentos.

#### 2.3. Las Decisiones de Arquitectura
Cada decisión responde a una **necesidad**, la guían **restricciones y atributos de calidad** concretos, compara alternativas y dice **cuándo habría que revisarla**. Este es el corazón del laboratorio: discútanlo en grupo antes de seguir.

| # | Necesidad | Decisión | La guían | Alternativas descartadas | Revisar si... |
| :--- | :--- | :--- | :--- | :--- | :--- |
| D1 | Ejecutar la app web | **Cloud Run** (Módulo 05) | R-03, AQ-5: sin servidores, **escala a cero** y cobra por uso, ideal para picos antes de exámenes y vacaciones sin tráfico | **GKE**: un clúster que operar y pagar 24/7. **Compute Engine**: parches y costo fijo. **Cloud Run functions**: viable, pero queremos servir también el frontend | El tráfico es constante y alto, y una instancia encendida sale más barata |
| D2 | Encontrar los fragmentos relevantes | **`VECTOR_SEARCH` en BigQuery** | R-02, AQ-1: con ~200 fragmentos la búsqueda exacta tarda milisegundos y se paga por consulta | **Vertex AI Vector Search**: nodos que cobran por hora, pensado para millones de vectores. **AlloyDB + pgvector**: otra base de datos que operar | Hay más de un millón de fragmentos o se exige latencia de milisegundos |
| D3 | Generar la respuesta | **Gemini 3.1 Flash Lite** como modelo remoto de BigQuery | R-02 (el Paso 3 lo decide), AQ-1: respuestas cortas desde un contexto ya recuperado | **Gemini 3.5 Flash**: mejor razonamiento, pero unas 6 veces más caro y se sale del presupuesto. **Gemma autodesplegado**: una GPU 24/7 (Módulo 13) | Las respuestas se quedan cortas en preguntas que mezclan varios módulos |
| D4 | Orquestar el RAG | **Una sola consulta SQL** (embedding → búsqueda → generación) | R-04, AQ-1 (un solo viaje de red), AQ-7 (todo el RAG en un archivo `.sql`) | **LangChain o LlamaIndex**: más dependencias y código para un flujo de tres pasos. **Vertex AI RAG Engine**: útil con PDF, Drive y muchos formatos, pero es otro servicio | Se agregan fuentes que no son texto en BigQuery (PDF, Drive, sitios web) |
| D5 | Recordar la conversación | **En el navegador**: últimos 6 mensajes enviados con cada petición | AQ-2: el backend **sin estado** escala solo agregando instancias. R-09: nada se guarda. AQ-5: memoria corta = tokens acotados | **Firestore**: otra base de datos, datos personales que proteger y borrar. **Memoria en el servidor**: se pierde al escalar a cero y no funciona con varias instancias | Se pide retomar conversaciones en otro dispositivo (usar Firestore, Reto 4) |
| D6 | Identidad de la app | **Cuentas de servicio dedicadas**: `sa-asistente-lab14` con 3 roles de BigQuery y `sa-build-lab14` para compilar | R-08, AQ-4: si alguien compromete la app, solo puede leer el dataset y ejecutar consultas | **Cuenta de Compute por defecto**: compartida por todo el proyecto y con más permisos de los necesarios | La app necesita escribir datos (un rol más, nunca `editor`) |
| D7 | Construir y desplegar | **`gcloud run deploy --source`** (*buildpack* + `Procfile`) desde un script idempotente | AQ-7: sin Dockerfile que mantener; el mismo comando publica cada versión | **Dockerfile + `docker push`**: más pasos y una imagen base que actualizar | Se necesitan dependencias del sistema operativo que el *buildpack* no trae |
| D8 | Acceso de los estudiantes | **Servicio público** con `max-instances=1` | AQ-5: el material es público y `max-instances` **pone techo al costo** si alguien abusa | **IAP o Firebase Auth**: lo correcto con datos privados (Reto 1) | El asistente responde sobre material privado o notas |
| D9 | Organizar el código | **`backend/`, `frontend/`, `ingesta/`, `infra/` y `tests/`**, una responsabilidad por carpeta | AQ-7: cambiar el prompt toca `asistente.py`; cambiar el RAG, `consulta_rag.sql`; la interfaz, `frontend/` | Todo en un archivo: funciona el primer día y nadie lo quiere tocar el segundo | El proyecto crece a varios servicios |

Cada fila es un **ADR** resumido (teoría §3.1). Así se ve completo el de la decisión más nueva, D5:

```text
ADR-05: La memoria de la conversación vive en el navegador.
Contexto:     El asistente debe entender seguimientos ("¿y cuánto cuesta?") sin guardar conversaciones (R-09)
              y escalar sin cambios de código (AQ-2).
Decisión:     El navegador guarda la conversación en memoria y envía los últimos 6 mensajes en cada
              POST /api/chat. El backend no guarda estado.
Alternativas: Firestore (otra base de datos con datos personales), memoria del servidor (se pierde al
              escalar a cero y no se comparte entre instancias).
Consecuencias: (+) Cualquier instancia atiende cualquier mensaje; nada que borrar ni proteger.
              (-) Al recargar la página se pierde la conversación (aceptado: CA-05).
              (-) El historial viene del cliente: se valida su tamaño (máximo 10 mensajes de 4,000 caracteres).
Revisar si:   Se pide retomar conversaciones en otro dispositivo.
```

---

### Paso 3: Estimación de Costos (4 min)

**Supuestos**, medidos en la corrida de prueba de este laboratorio:
- 100 estudiantes × 10 mensajes por semana ≈ **4,300 mensajes al mes**.
- Por mensaje: unos **1,100 tokens de entrada** sin historial (instrucciones, 3 fragmentos y el mensaje). Con la memoria de 6 mensajes se suponen **1,500**. La salida medida fue de 35 a 150 tokens; se suponen **250**, para tener margen.
- Por mensaje, BigQuery factura **31.5 MB**: el mínimo es de 10 MB por cada tabla y modelo que lee la consulta.
- Cloud Run: unos 4 s de CPU por mensaje.

Precios oficiales (API del catálogo de Cloud Billing, noviembre de 2026):

| Servicio | Unidad de cobro | Cálculo mensual | Costo / mes |
| :--- | :--- | :--- | :--- |
| **Gemini 3.1 Flash Lite** | $0.25 / M tokens de entrada; $1.50 / M de salida | 6.45 M × $0.25 + 1.08 M × $1.50 | **~$3.23** |
| *Si fuera Gemini 3.5 Flash* | *$1.50 / M de entrada; $9.00 / M de salida* | *6.45 M × $1.50 + 1.08 M × $9.00* | ***~$19.35*** ❌ |
| **Embeddings de las búsquedas** | Por token de entrada | 4,300 × ~50 tokens ≈ 0.2 M tokens | **< $0.05** |
| **BigQuery** | $6.25 / TiB procesado; **1 TiB gratis al mes** | 4,300 × 31.5 MB ≈ 135 GB | **$0.00** (sin capa gratuita: ~$0.84) |
| **Cloud Run** | Por vCPU-segundo y GiB-segundo; **180,000 vCPU-s y 2 M de peticiones gratis al mes** | 4,300 × 4 s ≈ 17,200 vCPU-s | **$0.00** |
| **Cloud Build + Artifact Registry** | 2,500 min de compilación y 0.5 GB gratis al mes | Unos pocos despliegues de ~1.5 min; imagen de ~200 MB | **$0.00** |
| **TOTAL** | | | **~$3.30 / mes** ✅ (R-02: < $5) |

> [!IMPORTANT]
> **El costo decidió el modelo** (D3). Con Gemini 3.5 Flash la solución costaría unos $19 al mes y no cumpliría R-02. También **acotó la memoria** (D5): si se enviara toda la conversación, cada mensaje cargaría miles de tokens más y el costo crecería con cada pregunta. Es la flecha "¿se pasa del presupuesto?" de la teoría, de vuelta a la arquitectura, **antes** de escribir código.

---

### Paso 4: La Especificación (4 min)

Todo lo anterior se condensa en dos archivos, el **contrato** que recibirá el agente:
- [`spec.md`](./spec.md): historias de usuario, restricciones, atributos de calidad, arquitectura decidida, contrato de la API, estructura del proyecto y definición de terminado.
- [`DESIGN.md`](./DESIGN.md): el **diseño de la interfaz** (colores, tipografía, componentes y estados). Sigue el formato abierto `DESIGN.md` de Google (tokens en YAML + 8 secciones), que entienden tanto el agente como herramientas de diseño como Stitch. Sin él, cada agente inventaría una interfaz distinta; con él, el resultado es predecible y atractivo.

Ábrelos y léelos completos:

```bash
cd ~/workshop-gcp/lab14
for ARCHIVO in spec.md DESIGN.md; do
  cloudshell edit curso/14-del-problema-a-la-nube-con-ia/$ARCHIVO 2>/dev/null || cat curso/14-del-problema-a-la-nube-con-ia/$ARCHIVO
done
```

Fíjate en esto:
- **Secciones 2 a 4**: son los pasos 1 y 2 de este laboratorio escritos como reglas. Cada criterio (CA) y cada atributo (AQ) se puede verificar.
- **Sección 5**: fija los servicios, el flujo de un mensaje y el **contrato de la API** (`POST /api/chat` con `mensaje` e `historial`). El agente **no** elige otros servicios ni agrega un framework de RAG.
- **Sección 6, la estructura del proyecto**: dice qué va en cada carpeta y qué **no** (por ejemplo, "solo `bigquery_rag.py` importa BigQuery"). Sin ella, un agente suele dejar todo en dos o tres archivos enormes, difíciles de revisar y de mantener.
- **Sección 7**: lo que queda **fuera de alcance**. Sin esto, un agente tiende a agregar inicio de sesión, historial guardado y otras cosas que nadie pidió.
- **`DESIGN.md`**: la sección *Components* describe cada estado (bienvenida, cargando, respuesta del curso, conversación, sin información, error). La regla "nunca `innerHTML` con el texto del modelo" es **seguridad** (AQ-4), no estética.

---

### Paso 5: Construir con Claude Code (13 min)

#### 5.1. Instalar Claude Code, el Kit `senior-dev` y las Skills de Google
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

#### 5.2. Un Solo Prompt: la Especificación Hace el Resto

```bash
cd ~/workshop-gcp/lab14/asistente && source ../env.sh
claude --agent senior-dev:senior-dev-orchestrator
```

Dentro de Claude Code, pega este prompt:

```text
Construye desde cero el sistema que describe spec.md, siguiéndola al pie de la letra:
la estructura de carpetas de la sección 6, la ingesta, el backend, el frontend y el despliegue.
La interfaz debe seguir exactamente DESIGN.md (tokens, componentes y estados).
Los valores del proyecto (PROJECT_ID, REGION, DATASET, CONEXION, SERVICIO, SA_APP, SA_BUILD
y los modelos) están en ../env.sh, y el material del curso está en ../curso.
Antes de escribir código, muéstrame tu plan y espera mi aprobación.
Al final, verifica cada criterio de aceptación contra el servicio desplegado (sección 8)
y muéstrame la evidencia.
```

Durante la construcción, tu papel es el de **revisor**:

| Punto de control | Qué revisar antes de aprobar |
| :--- | :--- |
| **El plan** | ¿Respeta la arquitectura (sección 5), la estructura de carpetas (sección 6) y `DESIGN.md`? ¿Agrega algo fuera de alcance? |
| **La ingesta** | ¿Termina con unos 200 fragmentos de 14 módulos y 0 errores (CA-09)? |
| **Las pruebas** | ¿Cubren los parámetros de BigQuery (AQ-4), la validación (CA-08), el saludo y el seguimiento (HU-02)? ¿Pasan? |
| **Los comandos de `gcloud`** | ¿Usa las cuentas de servicio dedicadas y **solo** los roles de R-08? ¿Pone `max-instances=1`? |
| **El final** | ¿Te mostró la URL y la evidencia de cada criterio? |

> [!TIP]
> Observa qué skills usa el agente: las de `google/skills` le dan la guía **actual** de Cloud Run y BigQuery, en lugar de lo que recuerde de su entrenamiento. El orquestador `senior-dev` es el que exige plan, pruebas y verificación antes de dar el trabajo por terminado.

#### 5.3. Plan B: Desplegar la App de Referencia
Si no tienes Claude Code o el tiempo no alcanza, la **app de referencia** es lo que se obtiene a partir de la misma especificación, con la estructura de la sección 6. Sus dos scripts hacen exactamente lo que debería hacer el agente:

```bash
cd ~/workshop-gcp/lab14 && source env.sh
cd curso/14-del-problema-a-la-nube-con-ia/app-referencia

./ingesta/preparar_base.sh   # HU-05: dataset, conexión, modelos remotos y embeddings (~2 min)
./infra/desplegar.sh         # R-08 y D7: cuentas de servicio, roles exactos y Cloud Run (~2 min)
```

Mientras corren, ábrelos con `cloudshell edit` y léelos: cada bloque tiene un comentario que lo relaciona con la especificación.

> [!WARNING]
> **¿Por qué `--build-service-account`?** En proyectos nuevos, la compilación usa por defecto la cuenta de servicio de Compute, que ya **no** recibe permisos amplios automáticamente. Sin una cuenta de compilación con `roles/run.builder`, el despliegue falla con `Build failed because the default service account is missing required IAM permissions`. Lo correcto no es darle más permisos a la cuenta compartida, sino usar una **dedicada** (D6).

---

### Paso 6: Verificación con Evidencia (6 min)

"El agente dice que terminó" **no** es una verificación. Comprueba la definición de terminado (sección 8 de la especificación) contra el **servicio desplegado**:

```bash
cd ~/workshop-gcp/lab14 && source env.sh
export URL=$(gcloud run services describe $SERVICIO --region=$REGION --format="value(status.url)")
echo "URL del asistente: $URL"

chat() {
  curl -s -w "\n   -> HTTP %{http_code} en %{time_total} s\n" -X POST "$URL/api/chat" \
    -H "Content-Type: application/json" -d "$1"
}

echo "=== CA-10: salud ===";                              curl -s "$URL/api/salud"; echo
echo "=== CA-03: saludo (sin fuentes) ===";               chat '{"mensaje": "hola"}'
echo "=== CA-01, CA-02 y AQ-1: pregunta del curso ===";   chat '{"mensaje": "¿Cuándo conviene usar Cloud Run en lugar de GKE?"}'
echo "=== CA-04: seguimiento CON memoria ===";            chat '{"mensaje": "¿y cuánto cuesta?", "historial": [
  {"rol": "usuario", "texto": "¿Qué es Cloud Run?"},
  {"rol": "asistente", "texto": "- Es un servicio para ejecutar contenedores sin administrar servidores. [Módulo 05]"}]}'
echo "=== El mismo seguimiento SIN memoria ===";          chat '{"mensaje": "¿y cuánto cuesta?"}'
echo "=== CA-06: fuera del curso ===";                    chat '{"mensaje": "¿Quién ganó el mundial de 2022?"}'
echo "=== CA-08: mensaje vacío (debe dar 422) ===";       chat '{"mensaje": "   "}'
```

Compara los dos seguimientos. Con memoria, "¿y cuánto cuesta?" habla de Cloud Run. Sin memoria, el asistente no sabe de qué le hablas y responde que no encuentra la información. **Eso es D5 funcionando**.

**CA-05 y CA-07**: abre la URL en el navegador y en el celular. Saluda, haz una pregunta de ejemplo y luego un seguimiento. Después pulsa "Nueva conversación". Compara la página con `DESIGN.md`: bienvenida, burbujas, viñetas como lista, píldoras de fuentes y modo oscuro.

#### 6.1. Escalabilidad: 20 Estudiantes a la Vez (AQ-2)

```bash
source ~/workshop-gcp/lab14/env.sh
PREGUNTAS=("¿Qué es una VPC?" "¿Qué es IAM?" "¿Qué es BigQuery?" "¿Qué es Pub/Sub?" "¿Qué es una región?")
for i in $(seq 0 19); do
  curl -s -o /dev/null -w "%{http_code} %{time_total}\n" -X POST "$URL/api/chat" \
    -H "Content-Type: application/json" -d "{\"mensaje\": \"${PREGUNTAS[$((i % 5))]}\"}" &
done > carga.txt; wait
echo "Códigos HTTP:"; cut -d' ' -f1 carga.txt | sort | uniq -c
echo "Segundos (del más rápido al más lento):"; cut -d' ' -f2 carga.txt | sort -n | tr '\n' ' '; echo

echo "=== ¿Qué pasó dentro de BigQuery? ==="
bq query --use_legacy_sql=false "
SELECT IFNULL(error_result.reason, 'ok') AS resultado, COUNT(*) AS trabajos
FROM \`region-us\`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 10 MINUTE)
  AND user_email = '$SA_APP'
GROUP BY resultado"
```

En la corrida de prueba, las 20 peticiones respondieron con HTTP 200, entre 3 y 17 s. Pero BigQuery **rechazó decenas de trabajos** con `rateLimitExceeded`: hay un límite de **consultas simultáneas con funciones de IA generativa** por proyecto. La librería de BigQuery los reintentó sola, y por eso el estudiante no vio errores, solo más espera.

> [!IMPORTANT]
> **El cuello de botella no es Cloud Run.** Una instancia aguanta 80 peticiones a la vez, pero BigQuery limita cuántas consultas de IA corren en paralelo. Es el tipo de hallazgo que solo aparece **midiendo**: AQ-2 se cumple (0 errores, < 20 s), pero si el curso creciera 10 veces habría que revisar D4 (Reto 2).

#### 6.2. Seguridad y Observabilidad: ¿Qué Permisos Tiene la App y Qué Registra?

```bash
source ~/workshop-gcp/lab14/env.sh

echo "=== R-08: roles de la app en el proyecto (deben ser solo jobUser y connectionUser) ==="
gcloud projects get-iam-policy $PROJECT_ID --flatten="bindings[].members" \
  --filter="bindings.members:serviceAccount:$SA_APP" --format="value(bindings.role)"

echo "=== Permisos sobre el dataset (debe aparecer dataViewer para la app) ==="
bq query --use_legacy_sql=false "
SELECT object_name AS dataset, privilege_type AS rol, grantee AS cuenta
FROM \`$PROJECT_ID.region-us\`.INFORMATION_SCHEMA.OBJECT_PRIVILEGES
WHERE object_name = '$DATASET' AND grantee LIKE '%sa-asistente-lab14%'"

echo "=== ¿Quién puede invocar el servicio? (allUsers = público, previsto en D8) ==="
gcloud run services get-iam-policy $SERVICIO --region=$REGION --format="value(bindings.members)"

echo "=== CA-11 y AQ-6: mensajes por tipo, sin el texto del estudiante ==="
gcloud logging read "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"$SERVICIO\" AND jsonPayload.evento=\"chat\"" \
  --freshness=1h --format="value(jsonPayload.tipo)" | sort | uniq -c
```

#### 6.3. Costo: Real vs. Estimado (AQ-5)

```bash
source ~/workshop-gcp/lab14/env.sh

bq query --use_legacy_sql=false "
SELECT COUNT(*) AS consultas,
       ROUND(SUM(total_bytes_billed) / 1e6 / COUNT(*), 1) AS mb_facturados_por_mensaje,
       ROUND(SUM(total_bytes_billed) / POW(1024, 4) * 6.25, 4) AS usd_sin_capa_gratuita
FROM \`region-us\`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
  AND user_email = '$SA_APP' AND error_result IS NULL"
```

Compara los **MB por mensaje** con el supuesto del Paso 3 (31.5 MB; en la corrida de prueba salió exactamente eso). Si coincide, la estimación mensual es confiable. Si no, corrige el supuesto: para eso sirve medir. Los trabajos rechazados por el límite de concurrencia no facturan bytes; por eso se excluyen.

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

# 4. Base de conocimiento: permiso de la conexión, conexión y dataset con los modelos remotos
SA_CONEXION=$(bq show --format=json --connection $PROJECT_ID.us.$CONEXION \
  | python3 -c "import json, sys; print(json.load(sys.stdin)['cloudResource']['serviceAccountId'])")
gcloud projects remove-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA_CONEXION" --role="roles/aiplatform.user" --condition=None --quiet > /dev/null
bq rm -f --connection $PROJECT_ID.us.$CONEXION
bq rm -r -f -d $PROJECT_ID:$DATASET

# 5. Archivos locales (incluye el repositorio clonado y la app que construyó el agente)
cd ~ && rm -rf ~/workshop-gcp/lab14
```

> [!NOTE]
> Si el agente creó recursos con otros nombres que los de la especificación, aparecerán en la auditoría: bórralos también, y anota el desvío. Es un criterio que la especificación debió dejar más claro.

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

- **Las historias de usuario dijeron qué construir; las restricciones y los atributos de calidad dijeron cómo**: sin servidores, escalado a cero, pago por uso, mínimo privilegio y un backend sin estado.
- **Cada decisión quedó registrada** con sus alternativas y la condición para revisarla: el diseño se puede discutir y cambiar sin depender de la memoria de nadie.
- **La estimación de costos cambió el diseño antes del código**: eligió Flash Lite en lugar de Gemini 3.5 Flash y acotó la memoria de la conversación.
- **La especificación, con su estructura de carpetas, convirtió al agente de IA en un equipo disciplinado**: construyó lo decidido, ordenado y con pruebas, sin agregar lo que estaba fuera de alcance.
- **Medir encontró lo que el diseño no veía**: con 20 estudiantes a la vez, el límite estaba en la concurrencia de BigQuery, no en Cloud Run.
- Este es el oficio que integra todo el curso: **IAM, contenedores, BigQuery e IA** (Módulos 01 a 13), puestos al servicio de un problema real.

---

## 7. Retos Prácticos (Challenges)

1. **Reto 1 — Solo Estudiantes del Curso**:
   Actualiza **primero** `spec.md` para que el servicio exija autenticación (por ejemplo, con IAP o Firebase Auth): una historia de usuario nueva, sus criterios de aceptación y el cambio en D8. Después pídele a Claude Code que implemente el cambio a partir de la especificación.

2. **Reto 2 — Diez Veces Más Estudiantes**:
   Rehaz la estimación del Paso 3 para 1,000 estudiantes y repite la prueba de 6.1 con 100 peticiones simultáneas. ¿Sigue cumpliéndose AQ-2? Propón un cambio, por ejemplo guardar en caché las respuestas a las preguntas frecuentes, o un índice vectorial. Escríbelo como un ADR con alternativas y consecuencias.

3. **Reto 3 — Que la Factura No Sorprenda**:
   Crea en **Billing → Budgets & alerts** un presupuesto mensual de $5 USD con alertas al 50%, 90% y 100%, y agrégalo a la especificación como restricción operativa.

4. **Reto 4 — Retomar la Conversación en Otro Dispositivo**:
   El docente pide que un estudiante pueda seguir su conversación en el celular. Escribe la historia de usuario y revisa D5: ¿qué cambia con Firestore en R-09 (privacidad), AQ-2 (escalabilidad) y AQ-5 (costo)? ¿Qué nueva historia aparece para borrar los datos?

---

## 8. Referencias Oficiales

- **Desplegar en Cloud Run desde el código fuente**: [https://docs.cloud.google.com/run/docs/deploying-source-code](https://docs.cloud.google.com/run/docs/deploying-source-code)
- **Cuenta de servicio de compilación en Cloud Run**: [https://docs.cloud.google.com/run/docs/configuring/services/build-service-account](https://docs.cloud.google.com/run/docs/configuring/services/build-service-account)
- **Cuotas y límites de BigQuery**: [https://docs.cloud.google.com/bigquery/quotas](https://docs.cloud.google.com/bigquery/quotas)
- **Precios de Cloud Run**: [https://cloud.google.com/run/pricing](https://cloud.google.com/run/pricing)
- **Precios de la IA generativa en Vertex AI**: [https://cloud.google.com/vertex-ai/generative-ai/pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- **API del catálogo de Cloud Billing**: [https://docs.cloud.google.com/billing/v1/how-tos/catalog-api](https://docs.cloud.google.com/billing/v1/how-tos/catalog-api)
- **Presupuestos y alertas**: [https://docs.cloud.google.com/billing/docs/how-to/budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets)
- **Configurar Claude Code**: [https://code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup)
- **Skills oficiales de Google (`google/skills`)**: [https://github.com/google/skills](https://github.com/google/skills)
- **Senior AI Dev Kit (plugin `senior-dev`)**: [https://github.com/jggomez/expert-ai-developer-skills](https://github.com/jggomez/expert-ai-developer-skills)
