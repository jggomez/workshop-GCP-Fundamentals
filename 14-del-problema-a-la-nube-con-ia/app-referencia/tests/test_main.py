"""Pruebas de la API. BigQuery se reemplaza por un doble de prueba: aquí se prueba la lógica de la app,
no BigQuery (eso se verifica contra el servicio real en el Paso 6 del laboratorio)."""
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main  # noqa: E402
import rag  # noqa: E402

cliente = TestClient(main.app)


def test_salud():
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_pagina_de_chat():
    r = cliente.get("/")
    assert r.status_code == 200 and "Asistente del Curso" in r.text


def test_pregunta_valida_devuelve_respuesta_fuentes_y_latencia(monkeypatch):
    monkeypatch.setattr(rag, "preguntar", lambda p: {"respuesta": "Usa EVENTO_TARDIO [Módulo 10]", "fuentes": ["Módulo 10 > 3"]})
    r = cliente.post("/preguntar", json={"pregunta": "¿Qué pasa con un pago tardío?"})
    assert r.status_code == 200
    datos = r.json()
    assert datos["fuentes"] == ["Módulo 10 > 3"] and "ms" in datos


def test_pregunta_vacia_o_muy_larga_se_rechaza():
    assert cliente.post("/preguntar", json={"pregunta": ""}).status_code == 422
    assert cliente.post("/preguntar", json={"pregunta": "x" * 501}).status_code == 422


def test_error_interno_no_expone_detalles(monkeypatch):
    def falla(_):
        raise RuntimeError("detalle interno secreto")
    monkeypatch.setattr(rag, "preguntar", falla)
    r = cliente.post("/preguntar", json={"pregunta": "hola mundo"})
    assert r.status_code == 502 and "secreto" not in r.text


def test_la_pregunta_viaja_como_parametro_y_no_dentro_del_sql():
    class Doble:
        project = "p"
        def query(self, sql, job_config):
            assert "DROP" not in sql
            assert job_config.query_parameters[0].value == "'; DROP TABLE x; --"
            class Res:
                def result(self_inner):
                    return [{"respuesta": "ok", "fuentes": ["Módulo 01"]}]
            return Res()
    assert rag.preguntar("'; DROP TABLE x; --", cliente=Doble())["fuentes"] == ["Módulo 01"]


def test_sin_respuesta_no_muestra_fuentes():
    class Doble:
        project = "p"
        def query(self, sql, job_config):
            class Res:
                def result(self_inner):
                    return [{"respuesta": rag.SIN_RESPUESTA, "fuentes": ["Módulo 01 > 1"]}]
            return Res()
    assert rag.preguntar("¿Cuál es la capital de Francia?", cliente=Doble()) == {"respuesta": rag.SIN_RESPUESTA, "fuentes": []}
