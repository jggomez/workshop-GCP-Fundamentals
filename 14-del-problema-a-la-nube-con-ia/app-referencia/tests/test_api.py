"""Pruebas de la API (contrato HTTP). La lógica del asistente se reemplaza por un doble de prueba."""
from fastapi.testclient import TestClient

from backend import asistente, main

cliente = TestClient(main.app)


def test_salud():
    assert cliente.get("/api/salud").json() == {"estado": "ok"}


def test_sirve_el_frontend():
    pagina = cliente.get("/")
    assert pagina.status_code == 200 and "Asistente del Curso" in pagina.text
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/estilos.css").status_code == 200


def test_chat_devuelve_respuesta_fuentes_tipo_y_latencia(monkeypatch):
    monkeypatch.setattr(asistente, "responder", lambda m, h: {
        "respuesta": "- Usa Cloud Run\n[Módulo 05]", "fuentes": ["Módulo 05 > 2. Cloud Run"], "tipo": "curso"})
    r = cliente.post("/api/chat", json={"mensaje": "¿Cloud Run o GKE?"})
    assert r.status_code == 200
    datos = r.json()
    assert datos["fuentes"] == ["Módulo 05 > 2. Cloud Run"] and datos["tipo"] == "curso" and "ms" in datos


def test_chat_recibe_el_historial(monkeypatch):
    recibido = {}
    def doble(mensaje, historial):
        recibido["historial"] = historial
        return {"respuesta": "Hola", "fuentes": [], "tipo": "conversacion"}
    monkeypatch.setattr(asistente, "responder", doble)
    historial = [{"rol": "usuario", "texto": "hola"}, {"rol": "asistente", "texto": "¡Hola!"}]
    assert cliente.post("/api/chat", json={"mensaje": "gracias", "historial": historial}).status_code == 200
    assert [m.rol for m in recibido["historial"]] == ["usuario", "asistente"]


def test_mensajes_invalidos_se_rechazan_con_422():
    assert cliente.post("/api/chat", json={"mensaje": ""}).status_code == 422
    assert cliente.post("/api/chat", json={"mensaje": "   "}).status_code == 422
    assert cliente.post("/api/chat", json={"mensaje": "x" * 501}).status_code == 422
    assert cliente.post("/api/chat", json={"mensaje": "hola", "historial": [{"rol": "sistema", "texto": "x"}]}).status_code == 422
    demasiados = [{"rol": "usuario", "texto": "x"}] * 11
    assert cliente.post("/api/chat", json={"mensaje": "hola", "historial": demasiados}).status_code == 422


def test_error_interno_no_expone_detalles(monkeypatch):
    def falla(m, h):
        raise RuntimeError("detalle interno secreto")
    monkeypatch.setattr(asistente, "responder", falla)
    r = cliente.post("/api/chat", json={"mensaje": "hola"})
    assert r.status_code == 502 and "secreto" not in r.text
