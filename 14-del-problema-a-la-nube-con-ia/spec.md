# Especificación: Asistente del Curso de Google Cloud

> Contrato entre el equipo (quien diseña) y el agente de IA (quien construye). Lo que no está aquí está **fuera de alcance**. La arquitectura no se cambia sin actualizar antes esta especificación.
> Los valores `${...}` (proyecto, región, dataset, conexión, servicio y cuentas de servicio) están en `~/workshop-gcp/lab14/env.sh`. El material del curso está clonado en `~/workshop-gcp/lab14/curso`.

## 1. Problema y usuarios
Los estudiantes del curso (14 módulos, más de 100 personas) tienen dudas cuando repasan fuera de clase, por ejemplo "¿cuál es la diferencia entre una región y una zona?" o "¿cuándo conviene usar Cloud Run en lugar de GKE?". Las respuestas están en el material (los `teoria.md`), pero repartidas en cientos de secciones, y hoy las dudas le llegan al docente a cualquier hora. Se necesita un **asistente web tipo chat** que converse con naturalidad, responda **solo con el material del curso** y diga **de qué módulo** sale cada respuesta.

| Usuario | Qué necesita |
| :--- | :--- |
| **Estudiante** | Resolver dudas en cualquier momento, desde el celular o el computador, y saber dónde estudiar el tema |
| **Docente** | Que el asistente no invente, cargar el material con un comando y que no haya sorpresas en la factura |

## 2. Historias de usuario y criterios de aceptación

**HU-01. Preguntar sobre un tema del curso.** *Como* estudiante que repasa fuera de clase, *quiero* preguntar en lenguaje natural sobre un tema del curso, *para* entenderlo y saber en qué módulo estudiarlo.
- **CA-01**: *Dado* que la base de conocimiento está cargada, *cuando* pregunto "¿Cuándo conviene usar Cloud Run en lugar de GKE?", *entonces* recibo en español máximo 5 viñetas que terminan citando `[Módulo 05]`, con `tipo` = `curso`.
- **CA-02**: *Dado* una respuesta del curso, *entonces* las fuentes se muestran como píldoras ("**Módulo 05** · sección") y son **solo** fragmentos recuperados de los módulos que la respuesta cita, seguidas del tiempo de respuesta.

**HU-02. Conversar con naturalidad.** *Como* estudiante, *quiero* saludar y hacer preguntas de seguimiento sin repetir el contexto, *para* que se sienta como hablar con un tutor.
- **CA-03**: *Cuando* escribo "hola", *entonces* el asistente saluda con cordialidad en máximo 2 frases, ofrece ayuda con el curso y **no** muestra fuentes (`tipo` = `conversacion`, `fuentes: []`).
- **CA-04**: *Dado* que acabo de preguntar por Cloud Run, *cuando* escribo "¿y cuánto cuesta?", *entonces* la respuesta habla del costo **de Cloud Run** (entendió el tema anterior) y cita los módulos usados.
- **CA-05**: *Cuando* pulso "Nueva conversación" o recargo la página, *entonces* el asistente olvida la conversación y vuelve la bienvenida. Nada se guarda en el servidor.

**HU-03. No inventar.** *Como* docente, *quiero* que el asistente diga cuándo el material no tiene la respuesta, *para* que nadie estudie información inventada.
- **CA-06**: *Cuando* pregunto "¿Quién ganó el mundial de 2022?", *entonces* la respuesta es exactamente `No encuentro esa información en el material del curso.`, con `fuentes: []` y `tipo` = `sin_informacion`.

**HU-04. Usar el chat en cualquier pantalla.** *Como* estudiante, *quiero* una interfaz clara y atractiva en el celular y en el computador, *para* estudiar cómodo.
- **CA-07**: *Cuando* abro la URL a 375 px y a 1280 px, en modo claro y oscuro, *entonces* la página cumple `DESIGN.md` (bienvenida con 3 preguntas de ejemplo, burbujas, viñetas como lista, píldoras de fuentes, indicador de carga) y no hay scroll horizontal.
- **CA-08**: *Cuando* envío un mensaje vacío o de más de 500 caracteres, *entonces* la interfaz no lo envía y la API lo rechaza con HTTP 422.

**HU-05. Cargar el material del curso.** *Como* docente, *quiero* crear o actualizar la base de conocimiento con un solo comando, *para* que el asistente responda con el material vigente.
- **CA-09**: *Cuando* ejecuto `./ingesta/preparar_base.sh`, *entonces* termina con unos 200 fragmentos de los 14 módulos y 0 errores de embedding; si lo ejecuto de nuevo, no falla ni duplica fragmentos.

**HU-06. Operar sin sorpresas.** *Como* docente, *quiero* saber si el servicio está vivo y cómo se usa, *para* detectar problemas sin leer las conversaciones.
- **CA-10**: *Cuando* consulto `GET /api/salud`, *entonces* recibo `{"estado": "ok"}`.
- **CA-11**: *Dado* cualquier mensaje, *entonces* queda un registro JSON en Cloud Logging con `tipo`, número de fuentes y `ms`, **sin** el texto del estudiante.

## 3. Restricciones (no negociables)
| ID | Restricción |
| :--- | :--- |
| R-01 | **Nube y ubicación**: Google Cloud, proyecto `${PROJECT_ID}`, Cloud Run en `${REGION}` (us-central1), BigQuery en `US`. |
| R-02 | **Presupuesto**: menos de **$5 USD al mes** con 100 estudiantes. |
| R-03 | **Operación**: cero servidores que administrar; nadie en el equipo parcha ni vigila máquinas. |
| R-04 | **RAG**: completo dentro de BigQuery, en **una sola consulta SQL parametrizada**. Prohibido usar frameworks de RAG (LangChain, LlamaIndex u otros) o llamar a la API de Gemini desde Python. |
| R-05 | **Modelos**: `gemini-embedding-001` (768 dimensiones) y `gemini-3.1-flash-lite`, como modelos remotos de BigQuery. |
| R-06 | **Stack**: Python 3.13 (el *buildpack* actual de Cloud Run no ofrece versiones anteriores), FastAPI, Uvicorn y `google-cloud-bigquery`. Frontend en HTML, CSS y JavaScript sin frameworks, sin paso de compilación y sin recursos externos. |
| R-07 | **Despliegue**: `gcloud run deploy --source` con el *buildpack* de Python y un `Procfile`, sin Dockerfile. |
| R-08 | **Identidad**: la app usa `${SA_APP}` con **solo** `roles/bigquery.jobUser` y `roles/bigquery.connectionUser` (proyecto) y `roles/bigquery.dataViewer` (sobre el dataset). La compilación usa `${SA_BUILD}` con `roles/run.builder`. Sin claves ni secretos en el código: la configuración llega por las variables de entorno `PROJECT_ID` y `DATASET`. |
| R-09 | **Privacidad**: la conversación vive solo en el navegador; no se guarda en ninguna base de datos ni se escribe en los registros. |

## 4. Atributos de calidad (escenarios medibles)
| ID | Atributo | Escenario: estímulo → respuesta esperada | Cómo lo logra la arquitectura |
| :--- | :--- | :--- | :--- |
| AQ-1 | **Latencia** | Un estudiante envía un mensaje con el servicio activo → respuesta completa en **menos de 8 s**. | Una sola consulta (un viaje a BigQuery), cliente de BigQuery reutilizado, modelo pequeño, 3 fragmentos y máximo 512 tokens de salida. |
| AQ-2 | **Escalabilidad** | 20 estudiantes escriben a la vez la noche antes del examen → **0 errores** para el usuario y todas las respuestas en **menos de 20 s**; una sola instancia los atiende. Más instancias se agregan **cambiando `max-instances`**, sin tocar el código. | Backend **sin estado** (la memoria la envía el navegador) y concurrencia de 80 peticiones por instancia. El límite real es la cuota de BigQuery de **consultas simultáneas con funciones de IA generativa** por proyecto: no desactivar el reintento automático de la librería `google-cloud-bigquery`, que reencola los trabajos rechazados con `rateLimitExceeded`. |
| AQ-3 | **Disponibilidad** | Objetivo del **99 % mensual** (es material de estudio, no un sistema transaccional). Tras horas sin uso, la primera respuesta llega en **menos de 15 s** (arranque en frío). Si BigQuery o Gemini fallan → HTTP 502 con un mensaje en español y la interfaz deja reintentar **sin perder la conversación**. | Cloud Run regional administrado, escalado a cero y errores controlados. |
| AQ-4 | **Seguridad** | Alguien envía `'; DROP TABLE x; --` o `<script>` → se trata como **texto**. Un error interno → mensaje genérico, sin detalles. | Parámetros de BigQuery (`@mensaje`), `textContent` en la interfaz, límites de tamaño (422) y mínimo privilegio (R-08). |
| AQ-5 | **Costo** | Alguien abusa del servicio público → el gasto tiene **techo**. Lo medido por mensaje en `INFORMATION_SCHEMA.JOBS` coincide con lo estimado. | `max-instances=1`, 512 MiB, escalado a cero, modelo Flash Lite y memoria corta (últimos 6 mensajes). |
| AQ-6 | **Observabilidad** | El docente quiere saber cuántas preguntas quedan sin respuesta → lo filtra en Cloud Logging por `tipo`. | Un registro JSON por mensaje (CA-11). |
| AQ-7 | **Mantenibilidad** | Cambiar el prompt o el modelo toca **un solo archivo**, y las pruebas dicen si algo se rompió. | Estructura de la sección 6 y pruebas con `pytest` (BigQuery reemplazado por dobles **solo** en las pruebas unitarias). |
| AQ-8 | **Usabilidad y accesibilidad** | La página se usa con una mano en un celular de 375 px, con contraste WCAG AA y foco visible. | `DESIGN.md`. |

## 5. Arquitectura decidida

### 5.1. Componentes
- **Cómputo**: un servicio de **Cloud Run** (`${SERVICIO}`) con **FastAPI**, que sirve el frontend y la API. Configuración: `--allow-unauthenticated`, `--max-instances=1`, `--memory=512Mi`, `--concurrency=80`.
- **Base de conocimiento** (dataset `${DATASET}`, la crea la ingesta):
  - conexión de BigQuery `${CONEXION}` (tipo `CLOUD_RESOURCE`, ubicación `US`); su cuenta de servicio recibe `roles/aiplatform.user`;
  - tabla `fragmentos` (`id`, `modulo`, `titulo`, `contenido`): los `teoria.md` cortados por sección (`##` y `###`), con títulos del tipo `Módulo 05 > 3. Sección`;
  - modelo remoto `embeddings` (`${MODELO_EMBEDDINGS}`) y modelo remoto `gemini` (`${MODELO_TEXTO}`);
  - tabla `fragmentos_vectores`: los fragmentos con su columna `embedding` (768 dimensiones, `task_type` `RETRIEVAL_DOCUMENT`).

### 5.2. Flujo de un mensaje
1. El navegador envía `POST /api/chat` con el mensaje y los **últimos 6 mensajes** de la conversación.
2. El backend arma el **texto de búsqueda**: la pregunta anterior del estudiante más el mensaje actual, para que un seguimiento como "¿y cuánto cuesta?" encuentre el tema correcto.
3. El backend ejecuta **una consulta SQL** con los parámetros `@busqueda`, `@conversacion`, `@mensaje` e `@instrucciones`. En orden, la consulta:
   1. vectoriza `@busqueda` con `AI.GENERATE_EMBEDDING` (`RETRIEVAL_QUERY`, 768);
   2. recupera los **3 fragmentos** más parecidos con `VECTOR_SEARCH` (`top_k` 3, distancia `COSINE`);
   3. genera la respuesta con `AI.GENERATE_TEXT` (temperatura 0.2, máximo 512 tokens). El prompt contiene las instrucciones, el contexto (título y contenido de los 3 fragmentos), la conversación previa y el mensaje.
4. Las **instrucciones**, en este orden:
   1. A un mensaje que es **solo** un saludo, despedida, agradecimiento o pregunta sobre el asistente: máximo 2 frases cordiales, sin citar módulos. Si además trae una pregunta, se aplica la regla 2.
   2. A una pregunta del curso: solo con el contexto, máximo 5 viñetas que empiezan con `- `, y una línea final que cita los módulos entre corchetes.
   3. La conversación previa se usa solo para entender los seguimientos.
   4. Si el contexto no alcanza: exactamente el texto de CA-06.
5. El backend clasifica la respuesta:
   - `sin_informacion`: contiene el texto de CA-06.
   - `curso`: cita al menos un módulo. Las fuentes son los fragmentos recuperados de los módulos citados.
   - `conversacion`: el resto, sin fuentes.

### 5.3. Contrato de la API
| Ruta | Entrada | Salida |
| :--- | :--- | :--- |
| `GET /` | — | El frontend (`index.html`, `estilos.css`, `app.js`). |
| `GET /api/salud` | — | `{"estado": "ok"}` |
| `POST /api/chat` | `{"mensaje": "...", "historial": [{"rol": "usuario" \| "asistente", "texto": "..."}]}`. El `mensaje` tiene entre 1 y 500 caracteres sin contar los espacios de los extremos. El `historial` es opcional, de máximo 10 elementos, cada uno de máximo 4,000 caracteres. | `200`: `{"respuesta": "...", "fuentes": ["Módulo 05 > ..."], "tipo": "curso" \| "conversacion" \| "sin_informacion", "ms": 1234}`. `422`: entrada inválida. `502`: `{"detail": "El asistente no está disponible. Intenta de nuevo."}` |

## 6. Estructura del proyecto
Cada carpeta tiene una sola responsabilidad. No crear archivos fuera de esta estructura sin actualizar la especificación.

```text
asistente/
├── spec.md, DESIGN.md      # el contrato (no los modifica el agente)
├── README.md               # cómo preparar la base, probar y desplegar
├── backend/                # API en FastAPI
│   ├── __init__.py
│   ├── main.py             # solo rutas HTTP, registros y montaje del frontend; sin lógica de negocio
│   ├── esquemas.py         # modelos de Pydantic de la sección 5.3
│   ├── asistente.py        # instrucciones, texto de búsqueda, memoria corta y clasificación de la respuesta
│   ├── bigquery_rag.py     # único módulo que importa google.cloud.bigquery
│   └── consulta_rag.sql    # la consulta de la sección 5.2, con parámetros
├── frontend/               # se sirve tal cual: sin compilación ni dependencias
│   ├── index.html
│   ├── estilos.css         # tokens y componentes de DESIGN.md
│   └── app.js              # chat, memoria de la conversación y llamadas a /api/chat
├── ingesta/                # HU-05: se ejecuta una vez o cuando cambia el material
│   ├── fragmentar.py       # teoria.md -> fragmentos.jsonl
│   └── preparar_base.sh    # dataset, conexión, permisos, modelos y embeddings (idempotente)
├── infra/
│   └── desplegar.sh        # cuentas de servicio, roles exactos (R-08) y gcloud run deploy (idempotente)
├── tests/                  # pytest: test_api.py (contrato HTTP) y test_asistente.py (lógica y parámetros)
├── requirements.txt        # dependencias de producción, con versiones fijas
├── requirements-dev.txt    # -r requirements.txt + pytest + httpx
├── pytest.ini              # pythonpath = .
├── Procfile                # web: uvicorn backend.main:app --host 0.0.0.0 --port $PORT
├── .python-version         # 3.13
└── .gcloudignore           # al despliegue suben solo backend/, frontend/ y los archivos de arranque
```

## 7. Fuera de alcance
Usuarios e inicio de sesión, guardar conversaciones, carga de documentos desde la interfaz, streaming de la respuesta, otros idiomas y panel de administración.

## 8. Definición de terminado
El trabajo termina cuando **cada criterio de aceptación** se verifica con evidencia contra el **servicio desplegado**, no cuando el agente lo dice.

| Criterios | Cómo se verifica |
| :--- | :--- |
| CA-01, CA-02, CA-03, CA-04, CA-06 | `curl` a `POST $URL/api/chat`; CA-04 envía el `historial` de CA-01 |
| CA-08, CA-10 | `curl`: mensaje vacío → 422; `GET $URL/api/salud` |
| CA-05, CA-07 | Navegador a 375 y 1280 px, modo claro y oscuro |
| CA-09 | Salida de `./ingesta/preparar_base.sh`, ejecutado dos veces |
| CA-11 | `gcloud logging read` del servicio |
| AQ-1, AQ-2 | Tiempo de CA-01 menor a 8 s; 20 mensajes simultáneos sin errores |
| AQ-4, R-08 | Pruebas de `pytest` y roles reales de `${SA_APP}` |
| AQ-7 | `python -m pytest`: todas las pruebas en verde |
