# Playbook 12: MLOps — Pipelines Reproducibles, Inferencia Escalable y Monitoreo Continuo

## 1. Introducción: El Modelo Es Solo el Principio

En el Módulo 11 entrenamos un buen modelo con una consulta SQL. En la vida real, ese es el **paso fácil**. Google lo resumió en un artículo célebre (*Hidden Technical Debt in Machine Learning Systems*): en un sistema de ML en producción, el código del modelo es una caja pequeña rodeada de mucha más infraestructura. Datos que llegan cada día, validaciones, reentrenamientos, despliegues, monitoreo y alertas.

**MLOps** aplica al Machine Learning las prácticas de DevOps (automatización, versionado, pruebas, despliegue continuo y observabilidad, Módulo 08), más dos problemas propios del ML:
- **El comportamiento depende de los datos**, no solo del código: el mismo código con datos distintos produce un modelo distinto.
- **Los modelos se degradan solos**: el mundo cambia y un modelo que era bueno en enero puede ser malo en junio sin que nadie toque una línea.

```mermaid
flowchart LR
    DATA["🗄️ Datos"] --> PIPE["🔁 Pipeline\nentrenar · evaluar · validar"]
    PIPE -->|"Pasa la puerta\nde calidad"| REG["📚 Model Registry\nversiones y alias"]
    REG --> BATCH["📦 Inferencia por lotes"]
    REG --> ONLINE["⚡ Endpoint en línea"]
    BATCH --> MON["📈 Monitoreo\nskew · drift · métricas"]
    ONLINE --> MON
    MON -->|"Anomalía: reentrenar"| PIPE
```

---

## 2. Reproducibilidad en Machine Learning

Un resultado de ML es **reproducible** si otra persona (o tú mismo dentro de seis meses) puede volver a obtenerlo exactamente. Para eso hay que versionar **cuatro cosas**, no solo el código:

| Qué versionar | Ejemplo | Herramienta en Google Cloud |
| :--- | :--- | :--- |
| **Código** | La definición del pipeline y de los componentes | Git + pipeline compilado (YAML) |
| **Datos** | Qué filas se usaron para entrenar y para probar | Tablas o *snapshots* de BigQuery, división con *hash* reproducible |
| **Parámetros** | Tipo de modelo, hiperparámetros, umbrales | Parámetros del pipeline |
| **Artefactos** | El modelo entrenado, sus métricas, sus predicciones | Model Registry y metadatos de Vertex AI (linaje) |

Un notebook ejecutado a mano, celda por celda, en el orden que se le ocurrió a alguien, **no es reproducible**. Un **pipeline** sí: es la receta escrita, que se ejecuta siempre en el mismo orden, con los mismos contenedores, y deja registro de cada paso.

---

## 3. Kubeflow Pipelines sobre Vertex AI Pipelines

### 3.1. Conceptos de KFP v2
**Kubeflow Pipelines (KFP)** es un estándar abierto para describir flujos de ML como un **DAG** (grafo acíclico dirigido) de pasos. Se escribe en Python con el SDK `kfp`:

| Concepto | Qué es | En código |
| :--- | :--- | :--- |
| **Componente** | Un paso autónomo que corre en **su propio contenedor**, con entradas y salidas tipadas | `@dsl.component` o un componente prediseñado |
| **Pipeline** | La función que conecta componentes; las dependencias salen de usar la salida de uno como entrada de otro | `@dsl.pipeline` |
| **Parámetro** | Un valor simple (texto, número) que entra o sale de un paso | `umbral_auc: float` |
| **Artefacto** | Un resultado con datos o archivos (un modelo, unas métricas, un dataset), guardado en el *pipeline root* | `Input[Artifact]`, `Output[Model]` |
| **Control de flujo** | Condiciones, bucles y manejo de errores | `dsl.If`, `dsl.ParallelFor`, `dsl.ExitHandler` |
| **Compilación** | Convertir el pipeline de Python en una especificación portable (YAML) | `compiler.Compiler().compile(...)` |

**Componentes prediseñados**: el paquete `google-cloud-pipeline-components` trae componentes listos para lanzar trabajos de Google Cloud, como los de BigQuery ML (`BigqueryCreateModelJobOp`, `BigqueryEvaluateModelJobOp`, `BigqueryPredictModelJobOp`), entrenamiento personalizado, despliegue en endpoints o predicción por lotes. Escribes solo la lógica que es tuya.

### 3.2. Vertex AI Pipelines: KFP sin Administrar Kubernetes
KFP nació sobre Kubernetes, pero mantener un clúster solo para orquestar pipelines es costoso. **Vertex AI Pipelines** ejecuta el mismo YAML de KFP de forma **serverless**:

- **Sin clúster**: cada componente corre en una máquina administrada que se crea y se destruye para ese paso.
- ***Pipeline root***: un bucket de Cloud Storage donde quedan los artefactos de cada ejecución.
- **Linaje y metadatos**: cada artefacto registra qué paso lo produjo, con qué parámetros y en qué ejecución. Puedes responder "¿con qué datos se entrenó el modelo que está en producción?".
- **Caché**: si un paso se ejecuta con las mismas entradas que antes, puede reutilizar el resultado anterior en lugar de recalcularlo.
- **Cuenta de servicio**: cada ejecución usa una identidad propia, con los permisos mínimos para BigQuery, Cloud Storage y Vertex AI (Módulo 02).
- **Programación**: un pipeline se puede ejecutar con una agenda (*schedule*) tipo cron, o dispararse por un evento.

> [!NOTE]
> Cada componente arranca su propio contenedor, y eso toma de uno a varios minutos. Un pipeline de cuatro pasos sobre datos pequeños puede tardar más de 10 minutos, aunque el trabajo real sea de segundos. Es el precio del aislamiento y la reproducibilidad, y no importa en un reentrenamiento nocturno.

### 3.3. La Puerta de Calidad (*Quality Gate*)
El patrón más importante de un pipeline de MLOps es **no publicar un modelo malo**. Después de evaluar, una condición (`dsl.If`) compara la métrica contra un umbral (por ejemplo, AUC ≥ 0.85) y contra el modelo actual en producción (el *champion*). Solo si el nuevo modelo (el *challenger*) gana, se registra como candidato, se despliega o se usa para predecir.

---

## 4. Estrategias de Inferencia

### 4.1. Por Lotes vs. en Línea

| Criterio | **Inferencia por lotes** (*Batch Prediction*) | **Inferencia en línea** (*Online Endpoints*) |
| :--- | :--- | :--- |
| **Cómo funciona** | Un trabajo lee miles o millones de filas, predice todas y escribe el resultado en una tabla o en archivos | Un servidor siempre encendido responde cada petición por API REST o gRPC |
| **Latencia** | Minutos u horas; no importa | Milisegundos a menos de un segundo |
| **Costo** | Solo mientras corre el trabajo | **Por hora de nodo**, haya o no peticiones |
| **Escala** | Paralelismo masivo | Autoescalado de réplicas según el tráfico |
| **Casos de uso** | Puntuar toda la base de clientes cada noche, campañas de marketing, reportes de riesgo | Aprobar un crédito o detectar fraude mientras el cliente espera, recomendaciones en una app |
| **En Google Cloud** | `ML.PREDICT` en BigQuery, *Batch Prediction* de Vertex AI, componentes de pipeline | Endpoints de Vertex AI |

> [!TIP]
> **Pregunta primero si de verdad necesitas tiempo real.** Muchos casos que parecen "en línea" se resuelven precalculando las predicciones por lotes y guardándolas en una tabla o en una base de baja latencia. Es mucho más barato que un endpoint 24/7.

### 4.2. Anatomía de un Endpoint de Vertex AI
- **Endpoint**: la URL estable que consumen las aplicaciones. Puede tener **varios modelos desplegados** a la vez.
- **Modelo desplegado**: una versión del Model Registry cargada en nodos con un **tipo de máquina** (CPU o GPU) y un mínimo y un máximo de **réplicas**. El mínimo nunca baja de 1 en un endpoint estándar: por eso cobra aunque no haya tráfico.
- **División de tráfico** (*traffic split*): reparte las peticiones entre modelos desplegados, por ejemplo 90% a la v1 y 10% a la v2. Es la base del **despliegue canary**: se prueba la nueva versión con tráfico real limitado antes de pasarle el 100%.
- **Autoescalado**: entre el mínimo y el máximo de réplicas, según el uso de CPU o de acelerador.

```mermaid
flowchart LR
    APP["📱 Aplicación"] -->|"POST :predict"| EP["🚪 Endpoint\n(URL estable)"]
    EP -->|"90%"| V1["🟢 Modelo v1\n(champion)\n1–3 réplicas"]
    EP -->|"10%"| V2["🟡 Modelo v2\n(canary)\n1 réplica"]
```

---

## 5. Monitoreo Continuo

### 5.1. Por Qué se Degrada un Modelo

| Fenómeno | Qué cambia | Ejemplo | Cómo se detecta |
| :--- | :--- | :--- | :--- |
| ***Training-serving skew*** | Los datos de producción **difieren de los de entrenamiento** desde el primer día | La app envía la edad en meses en lugar de años | Comparar producción vs. estadísticas de entrenamiento |
| ***Data drift*** (deriva de datos) | La **distribución de las entradas** cambia con el tiempo | Una campaña atrae clientes más jóvenes | Comparar ventanas de producción entre sí (esta semana vs. la anterior) |
| ***Concept drift*** (deriva de concepto) | Cambia la **relación** entre entradas y resultado, aunque las entradas se vean iguales | Tras una crisis, el mismo perfil que antes pagaba ahora no paga | Medir las **métricas del modelo** con las etiquetas reales cuando llegan |

El *data drift* y el *skew* se detectan **sin esperar las etiquetas reales**, solo mirando las entradas. El *concept drift* exige saber qué pasó de verdad (si el cliente pagó), y eso puede tardar semanas. Por eso se monitorean ambos.

### 5.2. Cómo se Mide la Distancia entre Distribuciones

| Métrica | Para qué tipo de columna | Idea |
| :--- | :--- | :--- |
| **Distancia L-infinito** | Categóricas | La mayor diferencia de proporción en alguna categoría (por ejemplo, `Tech-support` pasó del 3% al 50%) |
| **Divergencia de Jensen-Shannon** | Numéricas | Qué tanto difieren dos histogramas (0 = idénticos) |
| **PSI** (*Population Stability Index*) | Ambas, clásica en banca | Suma de diferencias por tramos; > 0.2 suele considerarse un cambio importante |

### 5.3. Herramientas en Google Cloud
- **Vertex AI Model Monitoring**: monitoreo administrado para modelos del Model Registry, desplegados en endpoints o usados en predicción por lotes. Programa análisis periódicos de *skew* y *drift* por variable, de la importancia de las variables y de los resultados, con umbrales y **alertas** por correo o Cloud Monitoring.
- **BigQuery ML**: funciones SQL para monitorear modelos y datos que viven en BigQuery:
  - `ML.VALIDATE_DATA_SKEW`: compara datos nuevos con las **estadísticas guardadas al entrenar** el modelo.
  - `ML.VALIDATE_DATA_DRIFT`: compara dos lotes de producción entre sí.
  - `ML.DESCRIBE_DATA` y `ML.TFDV_DESCRIBE` / `ML.TFDV_VALIDATE`: estadísticas detalladas y validación al estilo de TensorFlow Data Validation.
  - Si el modelo está registrado en Vertex AI, los resultados se pueden ver también en la consola.
- **Cierre del ciclo**: una consulta programada o un *schedule* ejecuta el monitoreo y, si hay anomalías, dispara una alerta o el **pipeline de reentrenamiento**.

---

## 6. Costos (FinOps)

| Recurso | Cómo se cobra | Palanca de ahorro |
| :--- | :--- | :--- |
| **Vertex AI Pipelines** | **$0.03 por ejecución** + el cómputo de cada componente | Caché, menos componentes en flujos simples, ejecutar solo cuando hay datos nuevos o drift |
| **Endpoints** | **Por hora de nodo** (por ejemplo, `n1-standard-2` a $0.1095/h en us-central1), haya o no tráfico | Predicción por lotes cuando no se necesita tiempo real; replegar los endpoints sin uso; ajustar el mínimo de réplicas |
| **Predicción por lotes** | Cómputo mientras corre el trabajo | Agrupar en un solo trabajo diario |
| **Model Monitoring** | Por volumen de datos analizados | Muestrear y ajustar la frecuencia |
| **BigQuery ML** | Bytes procesados (Módulo 11) | Entrenar sobre datos filtrados |

> [!WARNING]
> Un solo endpoint `n1-standard-2` olvidado cuesta unos **$80 USD al mes**, y uno con GPU puede costar cientos. Es el error de costos más común en ML.

---

## 7. Referencias Oficiales

- **Introducción a Vertex AI Pipelines**: [https://docs.cloud.google.com/vertex-ai/docs/pipelines/introduction](https://docs.cloud.google.com/vertex-ai/docs/pipelines/introduction)
- **Construir un Pipeline**: [https://docs.cloud.google.com/vertex-ai/docs/pipelines/build-pipeline](https://docs.cloud.google.com/vertex-ai/docs/pipelines/build-pipeline)
- **Componentes de BigQuery ML para Pipelines**: [https://docs.cloud.google.com/vertex-ai/docs/pipelines/bigqueryml-component](https://docs.cloud.google.com/vertex-ai/docs/pipelines/bigqueryml-component)
- **SDK de Kubeflow Pipelines**: [https://www.kubeflow.org/docs/components/pipelines/](https://www.kubeflow.org/docs/components/pipelines/)
- **Desplegar un Modelo en un Endpoint**: [https://docs.cloud.google.com/vertex-ai/docs/general/deployment](https://docs.cloud.google.com/vertex-ai/docs/general/deployment)
- **Predicción por Lotes**: [https://docs.cloud.google.com/vertex-ai/docs/predictions/get-batch-predictions](https://docs.cloud.google.com/vertex-ai/docs/predictions/get-batch-predictions)
- **Vertex AI Model Monitoring**: [https://docs.cloud.google.com/vertex-ai/docs/model-monitoring/overview](https://docs.cloud.google.com/vertex-ai/docs/model-monitoring/overview)
- **Monitoreo de Modelos en BigQuery ML**: [https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview)
- **Precios de Vertex AI (Agent Platform)**: [https://cloud.google.com/vertex-ai/pricing](https://cloud.google.com/vertex-ai/pricing)
