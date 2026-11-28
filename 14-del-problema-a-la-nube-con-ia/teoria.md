# Playbook 14: Del Problema a la Nube — Analizar, Diseñar, Estimar, Construir con IA y Verificar

## 1. Introducción: La IA Escribe el Código, Tú Tomas las Decisiones

Hoy un agente de programación puede escribir una aplicación completa, configurar los permisos y desplegarla en minutos. Eso **no** hace innecesario al arquitecto de nube: hace que sus decisiones pesen más. Si le pides a un agente "hazme un chatbot", va a elegir por ti el servicio, el modelo, los permisos y, sin saberlo, tu factura. Si le entregas una **especificación** con la arquitectura decidida, el costo estimado y los criterios de aceptación, el agente se vuelve un equipo de desarrollo muy rápido que construye lo que **tú** diseñaste.

Este módulo cierra el curso con el método completo que usa un arquitecto:

```mermaid
flowchart LR
    P["1️⃣ Problema\n¿qué duele y a quién?"] --> R["2️⃣ Requisitos\nfuncionales y no funcionales"]
    R --> A["3️⃣ Arquitectura\nun servicio por necesidad"]
    A --> C["4️⃣ Costos\nsupuestos y estimación"]
    C -->|"¿Se pasa del presupuesto?"| A
    C --> S["5️⃣ Especificación\nel contrato"]
    S --> B["6️⃣ Construcción\ncon un agente de IA"]
    B --> V["7️⃣ Verificación\ncontra los criterios"]
    V -->|"No cumple"| B
```

Fíjate en las dos flechas que regresan: el **costo puede cambiar la arquitectura** antes de escribir una línea de código, y la **verificación puede devolver la construcción**. Es mucho más barato descubrir un problema en el diseño que en producción.

---

## 2. Entender el Problema Antes de la Solución

El error más común es empezar por la tecnología ("usemos Kubernetes y un LLM") en lugar del problema. Las preguntas iniciales:
- **¿Qué duele y a quién?** ¿Quién es el usuario y qué hace hoy sin la solución?
- **¿Cómo sabremos que funcionó?** Una métrica o un comportamiento observable.
- **¿Qué restricciones hay?** Presupuesto, plazos, datos sensibles, equipo disponible para operarlo.

### 2.1. Requisitos Funcionales y No Funcionales

| Tipo | Qué describe | Ejemplos |
| :--- | :--- | :--- |
| **Funcionales (RF)** | **Qué** hace el sistema | "Responde preguntas citando el módulo", "rechaza preguntas vacías" |
| **No funcionales (RNF)** | **Cómo de bien** lo hace: las *cualidades* | Latencia menor a 8 s, costo menor a $5/mes, mínimo privilegio, cero servidores que administrar |

Los no funcionales son los que **eligen los servicios**. Dos sistemas con los mismos RF pueden tener arquitecturas totalmente distintas si uno necesita 50 ms de latencia y el otro aguanta 5 segundos.

---

## 3. Diseñar la Arquitectura: Decidir y Justificar

Cada servicio debe responder a una necesidad concreta. Para cada decisión, compara al menos dos alternativas con criterios explícitos:

| Criterio | Pregunta |
| :--- | :--- |
| **Carga operativa** | ¿Quién parcha, escala y monitorea? ¿Hay alguien en el equipo para eso? |
| **Escala y patrón de tráfico** | ¿Tráfico constante o con picos y largos periodos sin uso? |
| **Latencia** | ¿Qué tiempo de respuesta exige el usuario? |
| **Costo** | ¿Se paga por uso o por hora encendida? ¿Hay capa gratuita? |
| **Seguridad** | ¿Qué identidad usa? ¿Qué datos toca? ¿Qué queda expuesto a Internet? |
| **Ajuste al equipo** | ¿Reutiliza lo que ya sabemos y lo que ya existe? |

Estos criterios vienen del **Google Cloud Well-Architected Framework**, que organiza las buenas prácticas en seis pilares: excelencia operativa, seguridad, confiabilidad, optimización de costos, eficiencia del rendimiento y sostenibilidad.

### 3.1. Registrar las Decisiones (ADR)
Un **ADR** (*Architecture Decision Record*) es una nota corta que deja escrito **qué se decidió, por qué y qué se descartó**. Dentro de seis meses, alguien preguntará "¿por qué no usamos Vertex Vector Search?", y el ADR responde sin depender de la memoria de nadie:

```text
Decisión: Búsqueda vectorial con VECTOR_SEARCH de BigQuery.
Contexto: ~200 fragmentos, pocas consultas por minuto, los datos ya viven en BigQuery.
Alternativas: Vertex AI Vector Search (índice con nodos encendidos, cobra por hora),
              AlloyDB con pgvector (una base de datos más que operar).
Consecuencia: Cero infraestructura nueva y costo por consulta. Si llegamos a millones de
              vectores o se necesitan latencias de milisegundos, se revisa esta decisión.
```

---

## 4. Estimar los Costos Antes de Construir

Una estimación es un **modelo con supuestos explícitos**, no una adivinanza:
1. **Identificar la unidad de cobro** de cada servicio: tokens, bytes procesados, vCPU-segundo, nodo-hora, GB-mes.
2. **Fijar los supuestos de uso**: usuarios, peticiones por usuario, tamaño de cada petición.
3. **Multiplicar** y restar la **capa gratuita**.
4. **Comparar contra el presupuesto** y, si no cabe, volver a la arquitectura.
5. **Medir después** y comparar lo real con lo estimado.

> [!TIP]
> El caso típico de "el costo cambia la arquitectura" es el modelo de IA: entre dos modelos de la misma familia, el precio por millón de tokens puede ser **6 veces** distinto. Para respuestas cortas a partir de un contexto ya recuperado, un modelo pequeño y rápido suele bastar.

Herramientas: la **calculadora de precios** de Google Cloud, la **API del catálogo de facturación** (precios oficiales por SKU), `INFORMATION_SCHEMA.JOBS` para medir bytes reales en BigQuery, y **presupuestos con alertas** en Cloud Billing para que una sorpresa no llegue a fin de mes.

---

## 5. La Especificación: El Contrato con el Agente

Un agente de IA hace **exactamente** lo que entiende de tu pedido. Si el pedido es ambiguo, llena los huecos con suposiciones, y algunas serán caras o inseguras. Una buena especificación incluye:

| Sección | Por qué importa con un agente |
| :--- | :--- |
| **Problema** | Le da contexto para decidir los detalles pequeños |
| **Arquitectura decidida** | Evita que elija otros servicios "porque le parecen mejores" |
| **Alcance y fuera de alcance** | Evita que agregue funciones que nadie pidió (y que hay que mantener) |
| **Contratos** | Rutas, formatos de entrada y salida, nombres de recursos |
| **Requisitos no funcionales** | Seguridad, latencia y límites de costo **como reglas**, no como deseos |
| **Criterios de aceptación** | Pruebas verificables: así sabes cuándo terminó y si lo hizo bien |
| **Diseño de la interfaz (`DESIGN.md`)** | Sin él, el agente inventa una interfaz distinta cada vez. El formato abierto `DESIGN.md` de Google (tokens de color, tipografía y espaciado en YAML + secciones de componentes y estados) le da un diseño concreto y verificable |

Este enfoque se conoce como **desarrollo guiado por especificaciones** (*spec-driven development*): la especificación es el artefacto principal y el código se deriva de ella.

---

## 6. Construir con Agentes de IA

### 6.1. Las Piezas de Claude Code

| Pieza | Qué es | Ejemplo en este módulo |
| :--- | :--- | :--- |
| **Agente** | Un modelo que lee, ejecuta comandos, escribe archivos y verifica resultados en tu terminal | Claude Code en Cloud Shell |
| **`CLAUDE.md`** | Instrucciones permanentes del proyecto que el agente lee al empezar | Convenciones del repositorio |
| **Skills** | Paquetes de conocimiento experto (formato abierto de [agentskills.io](https://agentskills.io)) que se cargan cuando la tarea los necesita | `cloud-run-basics`, `bigquery-ai-ml`, `gemini-api` de `google/skills` |
| **Subagentes** | Especialistas a los que el agente principal delega una parte del trabajo | Analista de producto, implementador, QA, revisor |
| **Plugins** | Paquetes instalables con agentes, skills, *hooks* y servidores MCP | `senior-dev` del Senior AI Dev Kit |
| **MCP** | Protocolo para conectar el agente con herramientas y datos externos | Documentación oficial de Google Cloud, Cloud Run, Playwright |
| **Hooks** | Reglas que se ejecutan automáticamente en ciertos momentos | "No editar código sin un plan", "correr las pruebas antes de terminar" |
| **Permisos** | Qué puede ejecutar el agente sin preguntarte | Aprobar cada comando de `gcloud` |

### 6.2. Las Skills de Google y el Kit `senior-dev`
- **[`google/skills`](https://github.com/google/skills)**: skills oficiales de Google para sus productos, con la guía actualizada de cada servicio. Así el agente no depende de lo que recuerde de su entrenamiento, que puede estar desactualizado. Se instalan con `npx skills add google/skills`. También hay plugins como `google-cloud-developer`, que agrega un servidor MCP con la documentación oficial.
- **`senior-dev`** ([Senior AI Dev Kit](https://github.com/jggomez/expert-ai-developer-skills)): convierte al agente en un equipo de ingeniería. Un **orquestador** clasifica la tarea por riesgo, hace que se escriba un **plan** antes del código, implementa con **TDD**, prueba y revisa. Los *hooks* hacen cumplir esas reglas, así que no dependen de que el modelo las recuerde.

### 6.3. Lo que Sigue Siendo Tuyo
- **Revisar el plan antes de aprobarlo**: es el momento más barato para corregir.
- **Revisar los comandos que tocan la nube**: permisos de IAM, recursos públicos, tamaños de máquina.
- **No pegar secretos** en el chat ni dejar que el agente los escriba en el código.
- **Desconfiar de lo que "suena bien"**: el agente puede inventar una opción de `gcloud` o un nombre de modelo. La verificación con evidencia es la que manda.
- **El costo tiene dos facturas**: la de la nube y la de los **tokens del agente**.

---

## 7. Verificar: Evidencia, No Opiniones

"El agente dice que terminó" no es una verificación. Se verifica en tres dimensiones, **contra el servicio desplegado**:

| Dimensión | Cómo | Ejemplo |
| :--- | :--- | :--- |
| **Funcional** | Ejecutar cada criterio de aceptación | `curl` a la URL con una pregunta del curso y una fuera del tema |
| **Seguridad** | Auditar identidades y exposición | Roles reales de la cuenta de servicio; qué es público y qué no |
| **Costo** | Medir y comparar con la estimación | Bytes facturados en `INFORMATION_SCHEMA.JOBS`, tokens, reporte de facturación |

Si algo no cumple, vuelve a la especificación: ¿estaba claro el criterio? ¿Hay que corregir el código o el diseño?

---

## 8. Referencias Oficiales

- **Google Cloud Well-Architected Framework**: [https://cloud.google.com/architecture/framework](https://cloud.google.com/architecture/framework)
- **Calculadora de precios de Google Cloud**: [https://cloud.google.com/products/calculator](https://cloud.google.com/products/calculator)
- **Presupuestos y alertas de facturación**: [https://docs.cloud.google.com/billing/docs/how-to/budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets)
- **Desplegar en Cloud Run desde el código fuente**: [https://docs.cloud.google.com/run/docs/deploying-source-code](https://docs.cloud.google.com/run/docs/deploying-source-code)
- **Cuenta de servicio de compilación en Cloud Run**: [https://docs.cloud.google.com/run/docs/configuring/services/build-service-account](https://docs.cloud.google.com/run/docs/configuring/services/build-service-account)
- **Documentación de Claude Code**: [https://code.claude.com/docs](https://code.claude.com/docs)
- **Skills oficiales de Google (`google/skills`)**: [https://github.com/google/skills](https://github.com/google/skills)
- **Formato abierto de Agent Skills**: [https://agentskills.io](https://agentskills.io)
- **Senior AI Dev Kit**: [https://github.com/jggomez/expert-ai-developer-skills](https://github.com/jggomez/expert-ai-developer-skills)
