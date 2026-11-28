# Asistente del Curso: app de referencia

Lo que se obtiene al construir [`../spec.md`](../spec.md) con el diseño de [`../DESIGN.md`](../DESIGN.md). Es el **plan B** del Laboratorio 14 y el estándar contra el que se compara lo que construye el agente.

```text
app-referencia/
├── backend/            # API en FastAPI (Python 3.13)
│   ├── main.py         #   rutas HTTP: /api/chat, /api/salud y el frontend estático
│   ├── esquemas.py     #   contratos de entrada y salida (Pydantic)
│   ├── asistente.py    #   lógica de la conversación: búsqueda, memoria corta y fuentes
│   ├── bigquery_rag.py #   única pieza que habla con BigQuery
│   └── consulta_rag.sql#   el RAG completo en una consulta parametrizada
├── frontend/           # interfaz del chat (sin frameworks ni recursos externos)
│   ├── index.html
│   ├── estilos.css
│   └── app.js
├── ingesta/            # base de conocimiento (se ejecuta una vez o al cambiar el material)
│   ├── fragmentar.py
│   └── preparar_base.sh
├── infra/
│   └── desplegar.sh    # cuentas de servicio, roles y despliegue en Cloud Run
├── tests/              # pytest: API y lógica, con BigQuery reemplazado por dobles
├── requirements.txt    # dependencias de producción (las instala el buildpack)
├── requirements-dev.txt
├── Procfile            # arranque en Cloud Run: uvicorn backend.main:app
├── .python-version     # Python 3.13 para el buildpack
└── .gcloudignore       # al despliegue solo suben backend/, frontend/ y los archivos de arranque
```

```bash
source ~/workshop-gcp/lab14/env.sh
./ingesta/preparar_base.sh                           # 1. base de conocimiento (~3 min)
python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt
.venv/bin/python -m pytest -q                        # 2. pruebas
./infra/desplegar.sh                                 # 3. despliegue (~2 min)
```
