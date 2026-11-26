# Playbook 13: Inteligencia Artificial Generativa — Model Garden, Búsqueda Vectorial y RAG

## 1. Introducción: De Predecir a Generar

En los Módulos 11 y 12 entrenamos modelos que **predicen** un número o una categoría a partir de columnas. La IA generativa hace algo distinto: **produce contenido nuevo** (texto, código, imágenes) a partir de una instrucción en lenguaje natural, el *prompt*. Detrás hay **modelos fundacionales**: redes gigantes entrenadas una sola vez, por su fabricante, sobre enormes cantidades de datos, que luego se reutilizan para miles de tareas sin entrenarlas de nuevo.

Para una empresa, el reto no es usar el modelo, sino que responda **con sus propios datos**: sus políticas, sus manuales, sus productos. Un modelo fundacional no los conoce y, si se le pregunta, puede **inventar** una respuesta convincente. La solución más usada es la arquitectura **RAG** (*Retrieval-Augmented Generation*), que conecta el modelo con una base de conocimiento mediante **búsqueda vectorial**:

```mermaid
flowchart LR
    DOCS["📄 Documentos de la empresa"] -->|"Fragmentar y\nvectorizar"| VDB["🧭 Base vectorial\n(embeddings)"]
    Q["❓ Pregunta del usuario"] -->|"Vectorizar"| VDB
    VDB -->|"Fragmentos más\nparecidos"| LLM["✨ Gemini\npregunta + contexto"]
    Q --> LLM
    LLM --> R["💬 Respuesta con citas"]
```

---

## 2. Model Garden: El Catálogo de Modelos

**Model Garden** es el catálogo de modelos de Vertex AI (hoy **Agent Platform**, ver Módulo 11). Reúne en un solo lugar modelos de Google, modelos abiertos y modelos de terceros, con su ficha técnica, su licencia y el botón para usarlos.

| Familia | Ejemplos | Cómo se usa | Cómo se cobra |
| :--- | :--- | :--- | :--- |
| **Modelos de Google como servicio** | Gemini (texto, código, imagen, audio y video), `gemini-embedding-001` | Llamada a la API; Google administra la infraestructura (*Model as a Service*) | **Por token** de entrada y de salida |
| **Modelos abiertos de Google** | **Gemma** (Gemma 4, Gemma 3, Gemma 3n) y variantes como MedGemma o CodeGemma | Se **despliegan** en un endpoint propio con GPU o TPU (o en GKE) | **Por hora** de máquina y acelerador, haya o no tráfico |
| **Modelos abiertos de terceros** | Llama, Mistral y otros | Despliegue propio o, para algunos, como API | Por hora o por token, según el modelo |
| **Modelos de socios** | Claude y otros modelos comerciales | API administrada | Por token |

### 2.1. Gemini vs. Gemma: ¿API o Modelo Propio?

| Criterio | **Gemini (API)** | **Gemma (abierto, autodesplegado)** |
| :--- | :--- | :--- |
| Puesta en marcha | Inmediata: una llamada REST | Desplegar un endpoint con GPU, de varios minutos a más de una hora según el tamaño |
| Capacidad | Modelos más grandes y multimodales | Modelos más pequeños y eficientes (desde 1B hasta ~31B parámetros) |
| Control | Configuración por petición | Pesos descargables: ajuste fino (*fine-tuning*) completo, despliegue en tu red o en el borde |
| Datos | Viajan a la API de Google Cloud | Pueden quedarse en tu propia infraestructura |
| Costo con poco tráfico | Bajo: solo pagas lo que usas | Alto: la GPU cobra cada hora aunque no haya peticiones |
| Costo con tráfico masivo y constante | Crece con cada token | Puede salir más barato al amortizar la GPU |

> [!WARNING]
> Desplegar Gemma desde Model Garden es un solo clic, pero reserva una **GPU** (por ejemplo, una NVIDIA L4) que cobra **por hora** mientras el endpoint exista. Es el mismo problema de los endpoints del Módulo 12, con hardware más caro.

### 2.2. Conceptos de un Modelo Generativo

| Concepto | Qué es | Por qué importa |
| :--- | :--- | :--- |
| **Token** | Unidad de texto que procesa el modelo (en español, ~3–4 caracteres por token en promedio) | Es la unidad de **cobro** y de límite |
| **Ventana de contexto** | Máximo de tokens que el modelo considera en una petición (prompt + contexto + respuesta) | Limita cuánto contexto de RAG cabe |
| **Temperatura** | Aleatoriedad de la respuesta: 0 = predecible, valores altos = creativa | En asistentes factuales se usa baja (0–0.3) |
| ***Max output tokens*** | Tope de tokens de la respuesta | Controla costo y longitud |
| **Alucinación** | Respuesta falsa dicha con total confianza | El riesgo principal en usos empresariales |
| ***Grounding*** | Anclar la respuesta a fuentes verificables (documentos propios o la web) | La defensa contra la alucinación |

---

## 3. Embeddings: El Significado como Vector

Un **embedding** es una lista de números (un **vector**) que representa el **significado** de un texto. Un modelo de embeddings, como `gemini-embedding-001`, está entrenado para que textos con significado parecido queden **cerca** en ese espacio, aunque no compartan palabras:

| Texto | ¿Cerca de "¿cómo dejo de pagar por recursos sin usar?"? |
| :--- | :--- |
| "Al detener una VM sigues pagando por sus discos" | **Sí**: habla de costos de recursos inactivos |
| "Los endpoints cobran por hora aunque no reciban tráfico" | **Sí** |
| "Cómo crear una subred en una VPC" | No |

- **Alta dimensionalidad**: `gemini-embedding-001` produce por defecto **3,072 dimensiones**, y se puede reducir (por ejemplo, a 768) con poca pérdida de calidad y con menos almacenamiento y cómputo.
- **Distancia**: la cercanía se mide con la **distancia coseno** (el ángulo entre vectores: 0 = mismo significado) o con la distancia euclidiana.
- **Tipo de tarea** (*task type*): el mismo modelo genera vectores ligeramente distintos para un **documento** que se va a buscar (`RETRIEVAL_DOCUMENT`) y para una **pregunta** (`RETRIEVAL_QUERY`); indicarlo mejora la búsqueda.

### 3.1. Búsqueda Exacta vs. Aproximada (ANN)
Comparar la pregunta contra **todos** los vectores (búsqueda exacta o *brute force*) es perfecto y simple con miles de filas, pero imposible con miles de millones y latencia de milisegundos. Los índices de **vecinos más cercanos aproximados** (*Approximate Nearest Neighbor*, ANN) agrupan o comprimen los vectores para revisar solo una fracción de ellos, a cambio de perder un poco de exactitud (*recall*).

---

## 4. Búsqueda Vectorial en Google Cloud

### 4.1. Vertex AI Vector Search
**Vector Search** (en Agent Platform) es la base vectorial administrada de Google, construida sobre **ScaNN** (*Scalable Nearest Neighbors*), el algoritmo de búsqueda de vecinos aproximados desarrollado por Google Research.

```mermaid
flowchart LR
    EMB["🔢 Embeddings\n(archivos en Cloud Storage\no actualizaciones en streaming)"] -->|"Construir"| IDX["🗂️ Índice ANN\n(ScaNN)"]
    IDX -->|"Desplegar"| EP["🚀 Index endpoint\n(público o privado)"]
    APP["📱 Aplicación"] -->|"Consulta: vector + filtros"| EP
    EP -->|"IDs de los vecinos\nen milisegundos"| APP
```

- **Índice**: la colección de vectores organizada para búsqueda ANN. Admite **filtros** (*restricts*, por ejemplo "solo documentos del área legal") y **búsqueda híbrida** (vectores densos de significado + vectores dispersos de palabras clave).
- **Actualización**: por lotes (reconstruir el índice desde archivos) o en **streaming** (insertar vectores casi en tiempo real).
- **Index endpoint**: el índice se **despliega** en nodos que responden consultas con latencia de milisegundos y escalan a miles de millones de vectores.
- **Costo y tiempo**: los nodos del endpoint cobran **por hora** mientras el índice esté desplegado, y construir y desplegar un índice toma de decenas de minutos a horas. Por eso el laboratorio usa la búsqueda vectorial de BigQuery.

### 4.2. Búsqueda Vectorial en BigQuery
BigQuery guarda los embeddings como una columna `ARRAY<FLOAT64>` y los busca con la función **`VECTOR_SEARCH`**:
- **Sin índice**: búsqueda exacta (*brute force*). Ideal para tablas pequeñas y medianas.
- **Con índice** (`CREATE VECTOR INDEX`): **IVF** (agrupa los vectores con k-means) o **TreeAH** (basado en ScaNN, optimizado para lotes de muchas consultas). BigQuery **no llena** un índice en tablas de menos de 10 MB y sigue usando la búsqueda exacta.
- **Ventaja**: los vectores viven junto a los datos de negocio y se combinan con SQL (filtros, JOINs, permisos de BigQuery), sin otra base de datos que mantener.

### 4.3. ¿Cuál Elegir?

| Necesidad | Opción recomendada |
| :--- | :--- |
| Prototipo, análisis o RAG interno sobre datos que ya están en BigQuery | **`VECTOR_SEARCH` en BigQuery** |
| Búsqueda por lotes (recomendaciones nocturnas, deduplicación) | **BigQuery** con índice TreeAH |
| Aplicación de cara al usuario con latencia de milisegundos y alto tráfico | **Vertex AI Vector Search** |
| La aplicación ya usa una base transaccional PostgreSQL | **AlloyDB o Cloud SQL con `pgvector`** |

---

## 5. Arquitectura RAG

**RAG** combina un **buscador** (que encuentra la información correcta) con un **generador** (que la redacta en lenguaje natural). El modelo no necesita "saber" la respuesta: la **lee** del contexto en cada petición.

### 5.1. Las Dos Fases

| Fase | Pasos | Cuándo ocurre |
| :--- | :--- | :--- |
| **Indexación** (*offline*) | 1. **Fragmentar** los documentos (*chunking*). 2. Generar el **embedding** de cada fragmento. 3. Guardarlos en la base vectorial. | Una vez, y cada vez que cambian los documentos |
| **Consulta** (*online*) | 1. Vectorizar la pregunta. 2. **Recuperar** los *k* fragmentos más cercanos. 3. Construir el prompt: instrucciones + contexto + pregunta. 4. **Generar** la respuesta con citas. | En cada pregunta |

### 5.2. Decisiones de Diseño

| Decisión | Recomendación |
| :--- | :--- |
| **Tamaño del fragmento** | Por secciones lógicas (títulos) mejor que por número fijo de caracteres. Muy corto pierde contexto; muy largo mezcla temas y diluye el embedding. |
| **Metadatos** | Guardar con cada fragmento su origen (documento, sección, fecha) para **citar** y **filtrar** |
| ***Top-k*** | 3 a 5 fragmentos suele bastar; más contexto cuesta más tokens y puede distraer al modelo |
| **Instrucciones del prompt** | "Responde **solo** con el contexto", "cita la fuente", "si no está, dilo": reducen las alucinaciones |
| **Temperatura** | Baja (0–0.3) para respuestas factuales |
| **Actualización** | Al cambiar un documento, se vuelven a vectorizar solo sus fragmentos: **no hay que reentrenar el modelo** |

### 5.3. RAG vs. Ajuste Fino (*Fine-Tuning*)

| | **RAG** | **Ajuste fino** |
| :--- | :--- | :--- |
| Qué cambia | El **contexto** de cada petición | Los **pesos** del modelo |
| Conocimiento nuevo o que cambia seguido | **Ideal**: basta con actualizar la base vectorial | Malo: hay que reentrenar |
| Citar fuentes | Sí | No |
| Cambiar el estilo, el formato o la tarea | Limitado | **Ideal** |
| Costo inicial | Bajo | Entrenamiento |

En la práctica se combinan: RAG para **qué** decir (los datos) y ajuste fino, si hace falta, para **cómo** decirlo.

### 5.4. Opciones Administradas
Además de construir el RAG a mano (como en el laboratorio), Google Cloud ofrece piezas administradas: el ***grounding*** de Gemini con Google Search o con tus propios datos, y motores de RAG y de búsqueda empresarial que fragmentan, vectorizan e indexan por ti. Construirlo una vez a mano es la mejor forma de entender qué automatizan.

---

## 6. Costos (FinOps)

| Recurso | Cómo se cobra | Palanca de ahorro |
| :--- | :--- | :--- |
| **Gemini (API)** | Por millón de tokens de entrada y de salida (la salida es más cara) | Prompts y contextos concisos, *top-k* pequeño, `max_output_tokens`, modelos *Flash* o *Lite* para tareas simples |
| **Embeddings** | Por token de entrada | Vectorizar solo una vez y volver a vectorizar solo lo que cambia |
| **BigQuery `VECTOR_SEARCH`** | Bytes procesados, como cualquier consulta | Reducir dimensiones (768 en vez de 3,072) y usar índices en tablas grandes |
| **Vertex AI Vector Search** | Construcción del índice + **nodos por hora** mientras esté desplegado | Replegar los índices sin uso; elegir bien el tamaño de *shard* |
| **Gemma autodesplegado** | **Hora de GPU o TPU** mientras el endpoint exista | Usar la API de Gemini mientras el tráfico no justifique una GPU dedicada; borrar el endpoint al terminar |

---

## 7. Referencias Oficiales

- **Explorar Model Garden**: [https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-garden/explore-models](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-garden/explore-models)
- **Usar Gemma en Vertex AI**: [https://docs.cloud.google.com/vertex-ai/generative-ai/docs/open-models/use-gemma](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/open-models/use-gemma)
- **Vector Search: Visión General**: [https://docs.cloud.google.com/vertex-ai/docs/vector-search/overview](https://docs.cloud.google.com/vertex-ai/docs/vector-search/overview)
- **Búsqueda Vectorial en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/vector-search-intro](https://docs.cloud.google.com/bigquery/docs/vector-search-intro)
- **Índices Vectoriales en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/vector-index](https://docs.cloud.google.com/bigquery/docs/vector-index)
- **Generar Embeddings en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/generate-text-embedding](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding)
- **Modelos Remotos de Gemini en BigQuery**: [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model)
- **Precios de IA Generativa**: [https://cloud.google.com/vertex-ai/generative-ai/pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
