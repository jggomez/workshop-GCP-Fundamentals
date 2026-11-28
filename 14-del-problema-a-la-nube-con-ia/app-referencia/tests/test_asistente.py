"""Pruebas de la lógica de conversación y de la consulta a BigQuery, con dobles de prueba."""
from backend import asistente, bigquery_rag
from backend.esquemas import Mensaje

TITULOS = ["Módulo 05 > 2. Cloud Run", "Módulo 07 > 1. GKE", "Módulo 05 > 4. Costos"]


def ejecutor(texto, titulos=TITULOS, capturado=None):
    def ejecutar(**parametros):
        if capturado is not None:
            capturado.update(parametros)
        return texto, titulos
    return ejecutar


def test_pregunta_del_curso_muestra_solo_las_fuentes_de_los_modulos_citados():
    r = asistente.responder("¿Cloud Run o GKE?", [], ejecutor("- Cloud Run escala a cero\n[Módulo 05]"))
    assert r["tipo"] == "curso"
    assert r["fuentes"] == ["Módulo 05 > 2. Cloud Run", "Módulo 05 > 4. Costos"]


def test_saludo_es_conversacion_sin_fuentes():
    r = asistente.responder("hola", [], ejecutor("¡Hola! Soy el asistente del curso. ¿Qué quieres repasar?"))
    assert r == {"respuesta": "¡Hola! Soy el asistente del curso. ¿Qué quieres repasar?", "fuentes": [], "tipo": "conversacion"}


def test_sin_informacion_devuelve_el_texto_exacto_y_sin_fuentes():
    for texto in (asistente.SIN_INFORMACION, "", "Lo siento. " + asistente.SIN_INFORMACION):
        r = asistente.responder("¿Quién ganó el mundial?", [], ejecutor(texto))
        assert r == {"respuesta": asistente.SIN_INFORMACION, "fuentes": [], "tipo": "sin_informacion"}


def test_seguimiento_busca_con_la_pregunta_anterior_y_envia_la_conversacion():
    capturado = {}
    historial = [Mensaje(rol="usuario", texto="¿Qué es Cloud Run?"),
                 Mensaje(rol="asistente", texto="- Un servicio sin servidores [Módulo 05]")]
    asistente.responder("¿y cuánto cuesta?", historial, ejecutor("- Por uso [Módulo 05]", capturado=capturado))
    assert capturado["busqueda"] == "¿Qué es Cloud Run?\n¿y cuánto cuesta?"
    assert "Estudiante: ¿Qué es Cloud Run?" in capturado["conversacion"]
    assert capturado["mensaje"] == "¿y cuánto cuesta?"


def test_solo_se_envian_los_ultimos_seis_mensajes():
    capturado = {}
    historial = [Mensaje(rol="usuario", texto=f"pregunta {i}") for i in range(10)]
    asistente.responder("otra", historial, ejecutor("Hola", capturado=capturado))
    assert "pregunta 3" not in capturado["conversacion"] and "pregunta 9" in capturado["conversacion"]


def test_el_mensaje_viaja_como_parametro_y_nunca_dentro_del_sql():
    ataque = "'; DROP TABLE fragmentos_vectores; --"

    class Doble:
        project = "p"
        def query(self, sql, job_config):
            assert "DROP" not in sql
            valores = {p.name: p.value for p in job_config.query_parameters}
            assert valores["mensaje"] == ataque
            class Resultado:
                def result(self_interno):
                    return [{"respuesta": "ok", "titulos": ["Módulo 01 > 1"]}]
            return Resultado()

    assert bigquery_rag.consultar(ataque, "", ataque, "instrucciones", cliente=Doble()) == ("ok", ["Módulo 01 > 1"])
