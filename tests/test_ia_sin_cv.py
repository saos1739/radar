"""Un análisis de la IA hecho sin perfil/cv.md se guarda y se muestra, pero su puntaje no reemplaza al de las reglas."""

import json

import pytest

from radar import ai, db, web
from tests.helpers import guardar

OFERTA = {"title": "Desarrollador Full Stack Jr", "company": "ACME", "location": "CABA", "modality": "Híbrido",
          "source": "Prueba", "description": "JavaScript, React y Node.js. Sin experiencia previa."}


@pytest.fixture
def analizar(monkeypatch):
    """`ai.analyze` con un CV dado y Gemini simulado (puntaje 90)."""
    def correr(cv):
        monkeypatch.setattr(ai, "load_cv", lambda: cv)
        monkeypatch.setattr(ai, "_generate", lambda texto, temperature=0.4: {"puntaje": 90, "veredicto": "postular"})
        return ai.analyze(OFERTA)
    return correr


class TestMarca:
    def test_con_cv(self, analizar):
        assert analizar("Estudiante de programación. JavaScript y React.")["con_cv"] is True

    @pytest.mark.parametrize("cv", ["", "  \n "])
    def test_sin_cv(self, analizar, cv):
        assert analizar(cv)["con_cv"] is False


class TestPuntaje:
    def test_sin_cv_el_puntaje_de_la_ia_no_se_guarda(self, base):
        job_id = guardar("JavaScript y React.")
        db.set_ai(job_id, {"puntaje": 90, "veredicto": "postular", "con_cv": False})
        fila = db.get_job(job_id)
        assert fila["ai_score"] is None and json.loads(fila["ai_json"])["puntaje"] == 90
        assert web.score_of(fila) == fila["rule_score"]

    def test_con_cv_manda_el_de_la_ia(self, base):
        job_id = guardar("JavaScript y React.")
        db.set_ai(job_id, {"puntaje": 90, "con_cv": True})
        assert db.get_job(job_id)["ai_score"] == 90

    def test_los_analisis_viejos_sin_la_marca_cuentan_como_hechos_con_cv(self, base):
        job_id = guardar("JavaScript y React.")
        db.set_ai(job_id, {"puntaje": 90})
        assert db.get_job(job_id)["ai_score"] == 90


def test_el_panel_avisa_que_se_analizo_sin_tu_cv(panel):
    cliente, _, _ = panel
    job_id = guardar("JavaScript y React.")
    db.set_ai(job_id, {"puntaje": 90, "veredicto": "postular", "resumen": "Puesto junior.", "con_cv": False})
    html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
    assert "Analizada sin tu CV" in html and "no reemplaza al de las reglas" in html
