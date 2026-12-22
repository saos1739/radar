"""Fallas de red y saturación de Gemini: el panel muestra un aviso en vez de quedarse cargando o dar un error 500."""

import pytest
import requests

from radar import ai


class Respuesta:
    def __init__(self, status, datos=None):
        self.status_code = status
        self._datos = datos or {}
        self.text = "{}"

    def json(self):
        return self._datos


OK = Respuesta(200, {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]})


@pytest.fixture
def gemini(monkeypatch):
    """Reemplaza requests.post por una cola de respuestas (o excepciones) y no espera entre reintentos."""
    monkeypatch.setattr(ai, "gemini_key", lambda: "clave-de-prueba")
    monkeypatch.setattr(ai, "_resolved_model", "modelo-de-prueba")
    monkeypatch.setattr(ai, "_modelo_respaldo", lambda: None)  # el respaldo se prueba en test_ai_respaldo.py
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    pedidos = []

    def preparar(*respuestas):
        cola = list(respuestas)

        def falso_post(url, **kwargs):
            pedidos.append(url)
            r = cola.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(ai.requests, "post", falso_post)
        return pedidos

    return preparar


def test_503_se_reintenta_una_vez_y_sigue(gemini):
    pedidos = gemini(Respuesta(503), OK)
    assert ai._generate("hola") == {"ok": True}
    assert len(pedidos) == 2


def test_503_dos_veces_avisa_que_esta_saturado(gemini):
    gemini(Respuesta(503), Respuesta(503))
    with pytest.raises(ai.AISaturado, match="saturado"):
        ai._generate("hola")


def test_saturado_pausa_como_el_limite(gemini):
    # El runner y la preparación automática pausan ante AIRateLimit: con Gemini saturado también conviene pausar.
    assert issubclass(ai.AISaturado, ai.AIRateLimit)


def test_timeout_es_error_de_ia_y_no_excepcion_de_requests(gemini):
    gemini(requests.ReadTimeout("read timed out"))
    with pytest.raises(ai.AISaturado, match="no respondió"):
        ai._generate("hola")


def test_sin_conexion_es_error_de_ia(gemini):
    gemini(requests.ConnectionError("sin red"))
    with pytest.raises(ai.AIError, match="conexión"):
        ai._generate("hola")


def test_el_cv_con_gemini_colgado_avisa_en_el_panel(gemini, monkeypatch, base):
    """El botón «Generar CV con IA» vuelve a la oferta con el aviso, sin error 500."""
    from radar import db, web
    from tests.helpers import oferta

    puntaje = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}
    job_id = db.insert_job(oferta("red", titulo="Soporte IT Jr."), puntaje)
    monkeypatch.setattr(ai, "available", lambda: True)
    monkeypatch.setattr(ai, "detectar_programa", lambda job: {"nombre": "el portal", "tipo": "portal"})
    gemini(requests.ReadTimeout("read timed out"))

    cliente = web.app.test_client()
    r = cliente.post(f"/oferta/{job_id}/cv")
    assert r.status_code == 302
    assert r.headers["Location"].endswith(f"/oferta/{job_id}#cv")
    with cliente.session_transaction() as sesion:
        mensajes = [m for _, m in sesion.get("_flashes", [])]
    assert any("no respondió" in m for m in mensajes)


class TestRespuestasIncompletas:
    """Gemini explica por qué no terminó: el aviso lo dice en vez de «no devolvió JSON válido»."""

    def test_cortada_por_largo(self, gemini):
        gemini(Respuesta(200, {"candidates": [{"finishReason": "MAX_TOKENS",
                                              "content": {"parts": [{"text": '{"carta": "Estimado equipo, me'}]}}]}))
        with pytest.raises(ai.AIError, match="se cortó por largo"):
            ai._generate("hola")

    def test_frenada_por_seguridad_sin_texto(self, gemini):
        gemini(Respuesta(200, {"candidates": [{"finishReason": "SAFETY", "finishMessage": "detalle"}]}))
        with pytest.raises(ai.AIError, match=r"por seguridad \(SAFETY: detalle\)"):
            ai._generate("hola")

    def test_pedido_bloqueado(self, gemini):
        gemini(Respuesta(200, {"promptFeedback": {"blockReason": "PROHIBITED_CONTENT"}}))
        with pytest.raises(ai.AIError, match="rechazó el pedido: Gemini la marcó como contenido prohibido"):
            ai._generate("hola")

    def test_json_roto_dentro_del_texto_es_error_de_ia(self, gemini):
        gemini(Respuesta(200, {"candidates": [{"finishReason": "STOP",
                                              "content": {"parts": [{"text": 'Acá va: {"a": 1,}'}]}}]}))
        with pytest.raises(ai.AIError, match="JSON válido"):
            ai._generate("hola")

    def test_un_codigo_nuevo_igual_se_nombra(self, gemini):
        gemini(Respuesta(200, {"candidates": [{"finishReason": "ALGO_NUEVO"}]}))
        with pytest.raises(ai.AIError, match="ALGO_NUEVO"):
            ai._generate("hola")


def test_elegir_modelo_recorre_todas_las_paginas(monkeypatch):
    paginas = {
        None: {"models": [{"name": "models/gemini-2.0-flash", "supportedGenerationMethods": ["generateContent"]}],
               "nextPageToken": "p2"},
        "p2": {"models": [{"name": "models/gemini-9.0-flash", "supportedGenerationMethods": ["generateContent"]}]},
    }
    pedidos = []

    def falso_get(url, params=None, **kwargs):
        pedidos.append(params)
        return Respuesta(200, paginas[params.get("pageToken")])

    monkeypatch.setattr(ai.requests, "get", falso_get)
    assert ai._pick_model("clave") == "gemini-9.0-flash"
    assert [p["pageSize"] for p in pedidos] == [1000, 1000]
