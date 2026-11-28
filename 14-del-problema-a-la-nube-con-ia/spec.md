# Especificación: Asistente del Curso de Google Cloud

> Contrato entre el equipo (quien diseña) y el agente de IA (quien construye). Todo lo que no está aquí está **fuera de alcance**.
> Los valores `${...}` (proyecto, región, dataset, servicio y cuentas de servicio) están en `~/workshop-gcp/lab14/env.sh`.

## 1. Problema
Los estudiantes del curso (14 módulos, más de 100 personas) tienen dudas cuando repasan fuera de clase, por ejemplo "¿cuál es la diferencia entre una región y una zona?" o "¿cuándo conviene usar Cloud Run en lugar de GKE?". Las respuestas están en el material del curso (los `teoria.md`), pero repartidas en cientos de secciones, y hoy las dudas le llegan al docente a cualquier hora. Se necesita un **asistente web tipo chat** que responda **usando solo el material del curso** y diga **de qué módulo** sale cada respuesta.

## 2. Arquitectura decidida (no cambiarla sin actualizar esta especificación)

### 2.1. Componentes
- **Cómputo**: un servicio de **Cloud Run** (`${SERVICIO}`, región `${REGION}`) con **FastAPI**, que sirve la página del chat y la API. Se construye desde el código fuente con `gcloud run deploy --source` (buildpack de Python con `Procfile`, sin Dockerfile).
- **RAG**: se hace **completo dentro de BigQuery**, con **una sola consulta SQL parametrizada**. **No usar frameworks de RAG** (LangChain, LlamaIndex u otros) ni llamar a la API de Gemini desde Python: la app solo envía la consulta y lee el resultado.
- **Base de conocimiento (ya existe, no modificarla)**, en el dataset `${DATASET}`:
  - tabla `fragmentos_vectores`: los playbooks del curso cortados en fragmentos (`id`, `modulo`, `titulo`, `contenido`) con su `embedding` de 768 dimensiones;
  - modelo remoto `embeddings` (`gemini-embedding-001`) y modelo remoto `gemini` (`gemini-3.1-flash-lite`).
- **Identidad**: cuenta de servicio dedicada `${SA_APP}` con **solo** `roles/bigquery.jobUser` y `roles/bigquery.connectionUser` (proyecto) y `roles/bigquery.dataViewer` (sobre el dataset). La compilación usa otra cuenta dedicada, `${SA_BUILD}`, con `roles/run.builder`.
- **Configuración**: por variables de entorno `PROJECT_ID` y `DATASET`. Sin claves ni secretos en el código.

### 2.2. Flujo de una pregunta
1. El navegador envía `POST /preguntar` con la pregunta.
2. FastAPI ejecuta en BigQuery una consulta con la pregunta como parámetro `@pregunta`, que en orden:
   1. **vectoriza la pregunta** con `AI.GENERATE_EMBEDDING` sobre el modelo `embeddings` (`task_type` `RETRIEVAL_QUERY`, `output_dimensionality` 768);
   2. **recupera** los 3 fragmentos más parecidos con `VECTOR_SEARCH` sobre `fragmentos_vectores` (columna `embedding`, `top_k` 3, distancia `COSINE`);
   3. **genera** la respuesta con `AI.GENERATE_TEXT` sobre el modelo `gemini` (temperatura 0.2, máximo 512 tokens de salida), con un prompt que contiene las instrucciones, los 3 fragmentos (título y contenido) y la pregunta. Las instrucciones exigen español, máximo 5 viñetas, usar **solo** el contexto, citar los módulos al final y, si el contexto no alcanza, responder exactamente el texto de RF-4.
3. La consulta devuelve la respuesta y los títulos de los 3 fragmentos (las fuentes), y la API responde con JSON.

## 3. Alcance funcional
| ID | Requisito |
| :--- | :--- |
| RF-1 | `GET /` devuelve la **página de chat** descrita en **`DESIGN.md`** (tokens de color, tipografía, componentes y estados): encabezado, bienvenida con 3 preguntas de ejemplo, burbujas de chat, fuentes como píldoras, indicador de carga y barra de pregunta fija. Seguir `DESIGN.md` al pie de la letra. |
| RF-2 | `POST /preguntar` recibe `{"pregunta": "..."}` y devuelve `{"respuesta": "...", "fuentes": ["Módulo NN > sección", ...], "ms": 1234}`. |
| RF-3 | La respuesta está en español, en máximo 5 viñetas, y termina citando entre corchetes los módulos usados. |
| RF-4 | Si el material no alcanza para responder, la respuesta es exactamente `No encuentro esa información en el material del curso.` y `fuentes` es una lista vacía. |
| RF-5 | `GET /salud` devuelve `{"estado": "ok"}`. |

**Fuera de alcance**: usuarios e inicio de sesión, historial de conversación, carga de documentos nuevos, streaming.

## 4. Requisitos no funcionales
| ID | Requisito |
| :--- | :--- |
| RNF-1 | **Seguridad**: la pregunta viaja como **parámetro** de BigQuery (`@pregunta`), nunca concatenada en el SQL. Los errores internos no se muestran al usuario (HTTP 502 con un mensaje genérico). |
| RNF-2 | **Validación**: una pregunta con menos de 3 o más de 500 caracteres se rechaza con HTTP 422. |
| RNF-3 | **Latencia**: menos de 8 segundos por respuesta. |
| RNF-4 | **Costo**: `max-instances=1`, 512 MiB de memoria y escalado a cero. Objetivo: menos de $5 USD al mes con 100 estudiantes. |
| RNF-5 | **Calidad**: pruebas automáticas con `pytest` para RF-2, RF-4, RF-5, RNF-1 y RNF-2 (BigQuery se reemplaza por un doble de prueba **solo en las pruebas unitarias**). |

## 5. Stack
Python 3.12, FastAPI, Uvicorn y `google-cloud-bigquery`, con un `Procfile` para el buildpack de Cloud Run. Frontend: HTML, CSS y JavaScript en un solo archivo (`static/index.html`), sin frameworks ni recursos externos, con el diseño de `DESIGN.md`.

## 6. Criterios de aceptación (se verifican contra el servicio desplegado)
| ID | Prueba | Resultado esperado |
| :--- | :--- | :--- |
| CA-1 | `curl $URL/salud` | `{"estado":"ok"}` |
| CA-2 | Preguntar "¿Cuándo conviene usar Cloud Run en lugar de GKE?" | Respuesta en viñetas que cita el **Módulo 05** y `fuentes` no vacía |
| CA-3 | Preguntar "¿Quién ganó el mundial de 2022?" | `No encuentro esa información en el material del curso.` con `fuentes: []` |
| CA-4 | Enviar una pregunta vacía | HTTP 422 |
| CA-5 | Revisar los roles de `sa-asistente-lab14` | Solo los tres roles de la sección 2 |
| CA-6 | Medir el tiempo de CA-2 | Menos de 8 s |
| CA-7 | `pytest` | Todas las pruebas en verde |
| CA-8 | Abrir la URL en el navegador (móvil y escritorio) | La página cumple `DESIGN.md`: bienvenida con 3 preguntas, burbujas, viñetas como lista, fuentes como píldoras, sin scroll horizontal, en modo claro y oscuro |
