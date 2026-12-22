"""Modelo de respaldo de Gemini: entra sólo cuando el principal está saturado o no responde, y queda a la vista cuál se
usó. Respuestas ficticias, sin internet."""

import json

import pytest
import requests

from radar import ai, db
from radar.config import load_config
from tests.helpers import oferta
from tests.test_ai_red import OK, Respuesta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}
COLGADO = requests.ReadTimeout("read timed out")
SATURADO = Respuesta(503)


def con_json(datos):
    return Respuesta(200, {"candidates": [{"content": {"parts": [{"text": json.dumps(datos)}]}}]})


@pytest.fixture
def gemini(monkeypatch):
    """`gemini(principal=[...], respaldo=[...])`: qué contesta cada modelo. Devuelve los modelos pedidos, en orden."""
    monkeypatch.setattr(ai, "gemini_key", lambda: "clave-de-prueba")
    monkeypatch.setattr(ai, "_resolved_model", "principal")
    monkeypatch.setattr(ai, "_modelo_respaldo", lambda: "respaldo")
    monkeypatch.setattr(ai, "_principal_en_pausa_hasta", 0.0)
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    reloj = {"ahora": 1000.0}
    monkeypatch.setattr(ai.time, "monotonic", lambda: reloj["ahora"])
    pedidos = []

    def preparar(principal=(), respaldo=()):
        colas = {"principal": list(principal), "respaldo": list(respaldo)}

        def falso_post(url, **kwargs):
            modelo = url.split("/models/")[1].split(":")[0]
            pedidos.append(modelo)
            r = colas[modelo].pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        monkeypatch.setattr(ai.requests, "post", falso_post)
        return pedidos

    preparar.reloj = reloj
    return preparar


@pytest.mark.parametrize("falla", [[COLGADO], [SATURADO, SATURADO]], ids=["no responde", "503 dos veces"])
def test_si_el_principal_no_contesta_responde_el_de_respaldo(gemini, falla):
    pedidos = gemini(principal=falla, respaldo=[OK])
    assert ai._generate("hola") == {"ok": True}
    assert pedidos == ["principal"] * len(falla) + ["respaldo"]
    assert ai.modelo_usado() == {"modelo": "respaldo", "respaldo": True}


def test_si_el_principal_contesta_no_se_usa_el_respaldo(gemini):
    pedidos = gemini(principal=[SATURADO, OK])
    ai._generate("hola")
    assert pedidos == ["principal", "principal"]
    assert ai.modelo_usado() == {"modelo": "principal"}


@pytest.mark.parametrize("falla, error", [
    (Respuesta(429), "límite gratuito"), (Respuesta(403), "Revisá la clave"),
    (requests.ConnectionError("sin red"), "conexión"),
], ids=["límite", "clave", "sin internet"])
def test_por_el_limite_la_clave_o_la_red_no_se_cambia_de_modelo(gemini, falla, error):
    pedidos = gemini(principal=[falla])
    with pytest.raises(ai.AIError, match=error):
        ai._generate("hola")
    assert pedidos == ["principal"]


def test_mientras_el_principal_esta_saturado_no_se_lo_espera_en_cada_pedido(gemini):
    pedidos = gemini(principal=[COLGADO, OK], respaldo=[OK, OK])
    ai._generate("uno")
    ai._generate("dos")
    assert pedidos == ["principal", "respaldo", "respaldo"]
    gemini.reloj["ahora"] += ai.PAUSA_PRINCIPAL + 1  # pasada la pausa se vuelve a probar el principal
    ai._generate("tres")
    assert pedidos[-1] == "principal" and ai.modelo_usado() == {"modelo": "principal"}


def test_si_tampoco_contesta_el_respaldo_avisa_y_pausa(gemini):
    gemini(principal=[COLGADO], respaldo=[SATURADO, SATURADO])
    with pytest.raises(ai.AISaturado, match="principal ni respaldo"):
        ai._generate("hola")


def test_un_respaldo_que_ya_no_existe_se_explica(gemini):
    gemini(principal=[COLGADO], respaldo=[Respuesta(404)])
    with pytest.raises(ai.AISaturado, match="ia.modelo_respaldo"):
        ai._generate("hola")


def test_la_configuracion_trae_un_respaldo_distinto_del_principal():
    ia = load_config()["ia"]
    assert ai._modelo_respaldo() == ia["modelo_respaldo"] != ia["modelo"]


def test_el_cv_del_respaldo_pasa_por_el_mismo_control_contra_tu_cv(gemini, monkeypatch):
    monkeypatch.setattr(ai, "load_cv", lambda: "# CV\nDesarrollador con Python y Flask.")
    cv = {"titulo": "Desarrollador", "resumen": "Trabajo con Python y Kubernetes.",
          "competencias": [{"grupo": "Backend", "items": ["Python", "Kubernetes"]}]}
    gemini(principal=[COLGADO], respaldo=[con_json(cv)])
    generado = ai.tailor_cv(oferta("cv", "Buscamos Python y Kubernetes."))
    assert generado["modelo"] == "respaldo" and generado["respaldo"] is True
    assert "Kubernetes" in json.dumps(generado["alertas"], ensure_ascii=False)


class TestSeVeQueModeloSeUso:
    @pytest.fixture
    def pagina(self, panel):
        cliente, *_ = panel
        job_id = db.insert_job(oferta("m"), PUNTAJE)

        def _pagina(ruta=""):
            return cliente.get(f"/oferta/{job_id}{ruta}").get_data(as_text=True)

        _pagina.id = job_id
        return _pagina

    def test_en_el_analisis(self, gemini, pagina):
        gemini(principal=[COLGADO], respaldo=[con_json({"puntaje": 70, "veredicto": "postular", "resumen": "Va."})])
        db.set_ai(pagina.id, ai.analyze(db.get_job(pagina.id)))
        assert "Analizado con respaldo (modelo de respaldo" in pagina()

    def test_en_la_carta(self, gemini, pagina):
        gemini(principal=[COLGADO], respaldo=[con_json({"carta": "Hola.", "entrevista": {"speech": "Soy yo."}})])
        out = ai.write_letter(db.get_job(pagina.id))
        db.set_letter(pagina.id, out["carta"], "", True, [], out["entrevista"])
        assert "IA, respaldo (modelo de respaldo" in pagina()

    def test_en_el_cv(self, gemini, pagina):
        gemini(principal=[COLGADO], respaldo=[con_json({"titulo": "Dev", "resumen": "Python."})])
        db.set_cv_adaptado(pagina.id, ai.tailor_cv(db.get_job(pagina.id)))
        assert "Generado con respaldo (modelo de respaldo" in pagina("/cv")

    def test_con_el_principal_no_dice_respaldo(self, gemini, pagina):
        gemini(principal=[con_json({"puntaje": 70, "veredicto": "postular", "resumen": "Va."})])
        db.set_ai(pagina.id, ai.analyze(db.get_job(pagina.id)))
        assert "Analizado con principal" in pagina() and "modelo de respaldo" not in pagina()
